# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""FR-207 (Owner decision DEC-20261130-002, phase c): Card Mobile equipment transport with Desk parity.

Desk is the oracle: ``frappe.get_list`` for the list, ``frappe.client.get`` for one record, ``frappe.has_permission``
for the rights, and the document's own ``submit`` / ``cancel`` for the transitions. Every role of the decision is run:
Card Operator, Card User, Card Supervisor, Card Manager, Accounts User, Accounts Manager, System Manager. All data is
per-test and rolled back. Nothing posts anything: the accounting of a transport stays on hold."""

import json

import frappe
import frappe.client
import frappe.model.workflow
from frappe.utils import add_days, cint, nowdate

from card import mobile_docs as md
from card import mobile_transport as mt
from card.cancel_reason import cancel_with_reason
from card.card.doctype.equipment_transport.equipment_transport import FINANCIAL_FIELDS
from card.governance_workflows import ACTION_APPROVE, ACTION_RETURN, ACTION_SEND, WORKFLOWS
from card.intake import DuplicateIntakeError
from card.tests.sample_files import png
from card.tests.test_customer import _CustomerCardsBase
from card.tests.transport_parties import company_paid

TRN = "Equipment Transport"
EVERY_ROLE = (
	"Card Operator",
	"Card User",
	"Card Supervisor",
	"Card Manager",
	"Accounts User",
	"Accounts Manager",
	"System Manager",
)
# the roles with a read right on Equipment Transport in Desk (its DocPerm table)
READERS = ("Card User", "Card Manager", "Accounts Manager", "System Manager")
NON_READERS = ("Card Operator", "Card Supervisor", "Accounts User")
LEVEL1 = {"Card Manager", "Accounts Manager", "System Manager"}


def _paid(project):
	"""The company pays and bears the cost on a chosen cost project: the case the transport price rule applies to.
	Only what the app form offers (the controller derives the payer, the basis and the cost center)."""
	return {"responsibility": "Company bears the cost", "cost_project": project}


def _as(user, fn, *args, **kwargs):
	frappe.set_user(user)
	try:
		return fn(*args, **kwargs)
	finally:
		frappe.set_user("Administrator")


class TestMobileTransport(_CustomerCardsBase):
	def setUp(self):
		super().setUp()
		self.users = {role: self._user(role) for role in EVERY_ROLE}
		self.equipment = self._equipment()
		self.draft = self._transport(self.equipment)
		self.second = self._equipment()
		self.submitted = self._transport(self.second, submit=True)

	def tearDown(self):
		frappe.set_user("Administrator")
		super().tearDown()

	# ---------- builders ----------
	def _user(self, role, restrict=None):
		email = f"mtrn-{role.lower().replace(' ', '')}-{frappe.generate_hash(length=6)}@example.com"
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": "FR-207 " + role,
				"send_welcome_email": 0,
				"roles": [{"role": role}],
			}
		).insert(ignore_permissions=True)
		if restrict:
			frappe.get_doc(
				{
					"doctype": "User Permission",
					"user": email,
					"allow": "Company",
					"for_value": restrict,
					"apply_to_all_doctypes": 1,
				}
			).insert(ignore_permissions=True)
		frappe.clear_cache(user=email)
		return email

	def _transport(self, equipment, day=None, submit=False, project=None):
		doc = frappe.new_doc(TRN)
		doc.update(
			{
				"equipment": equipment.name,
				"project": project or self.project,
				"date": day or add_days(nowdate(), -5),
				"transport_supplier": self.supplier,
				"company": self.company,
				"amount": 100,
			}
		)
		company_paid(doc).insert(ignore_permissions=True)
		if submit:
			doc.submit()
		doc.reload()
		return doc

	def _stamp(self, name):
		return str(frappe.db.get_value(TRN, name, "modified"))

	def _values(self, equipment, **extra):
		return {
			"company": self.company,
			"date": add_days(nowdate(), -4),
			"project": self.project,
			"transport_supplier": self.supplier,
			"destination_type": "Project",
			"responsibility": "No transport charge",
			**extra,
		}

	def _new_payload(self, equipment=None, **extra):
		machine = equipment or self._equipment()
		return json.dumps(
			{
				"values": self._values(machine, **extra),
				"tables": {"items": [{"card_equipment": machine.name}]},
			}
		)

	def _result_of(self, fn):
		"""'ok' or the name of the exception, with the database as it was."""
		frappe.db.savepoint("mt_outcome")
		try:
			fn()
			return "ok"
		except Exception as e:
			return type(e).__name__
		finally:
			frappe.db.rollback(save_point="mt_outcome")
			frappe.clear_messages()

	def _every_name(self, **kwargs):
		names, start = [], 0
		while True:
			page = md.list_docs(TRN, start=start, page_length=100, **kwargs)
			names += [r["name"] for r in page["rows"]]
			if not page["has_more"]:
				return names
			start += 100

	@staticmethod
	def _norm(value):
		if isinstance(value, int | float) and not isinstance(value, bool):
			return float(value)
		return None if value in (None, "") else str(value)

	# ---------- who gets the screens ----------
	def test_the_form_is_refused_to_roles_without_a_read_right(self):
		for role in NON_READERS:
			with self.subTest(role=role), self.assertRaises(frappe.PermissionError):
				_as(self.users[role], md.get_doc_form, TRN)
			with self.subTest(role=role, call="list"), self.assertRaises(frappe.PermissionError):
				_as(self.users[role], md.list_docs, TRN)
			with self.subTest(role=role, call="actions"), self.assertRaises(frappe.PermissionError):
				_as(self.users[role], mt.get_transport_actions, self.draft.name)

	def test_rights_equal_the_role_permissions_of_desk(self):
		for role in READERS:
			with self.subTest(role=role):
				frappe.set_user(self.users[role])
				try:
					form = md.get_doc_form(TRN)
					for ptype in ("create", "write", "delete", "print"):
						self.assertEqual(form[ptype], bool(frappe.has_permission(TRN, ptype)), ptype)
					levels = {f["permlevel"] for s in form["sections"] for f in s["fields"]}
					self.assertEqual(1 in levels, role in LEVEL1)
				finally:
					frappe.set_user("Administrator")

	# ---------- list and record: exactly what Desk shows ----------
	def test_list_returns_exactly_what_desk_lists_with_and_without_a_state_filter(self):
		for role in READERS:
			with self.subTest(role=role):
				frappe.set_user(self.users[role])
				try:
					desk = sorted(frappe.get_list(TRN, pluck="name", limit_page_length=0))
					self.assertEqual(sorted(self._every_name()), desk)
					self.assertIn(self.draft.name, desk)
					drafts = sorted(
						frappe.get_list(TRN, filters={"docstatus": 0}, pluck="name", limit_page_length=0)
					)
					self.assertEqual(sorted(self._every_name(filters=json.dumps({"docstatus": 0}))), drafts)
					self.assertNotIn(self.submitted.name, drafts)
				finally:
					frappe.set_user("Administrator")

	def test_list_filters_are_checked(self):
		for bad in ({"docstatus": 7}, {"amount": 100}, {"owner": "x"}):
			with self.subTest(bad=bad), self.assertRaises(frappe.ValidationError):
				_as(self.users["Card Manager"], md.list_docs, TRN, json.dumps(bad))

	def test_get_doc_returns_exactly_the_fields_desk_loads(self):
		meta = frappe.get_meta(TRN)
		for role in READERS:
			with self.subTest(role=role):
				frappe.set_user(self.users[role])
				try:
					desk = frappe.client.get(TRN, self.submitted.name)
					doc = md.get_doc(TRN, self.submitted.name)["doc"]
					for key, value in doc.items():
						if key in ("name", "modified", "docstatus") or isinstance(value, list):
							continue
						self.assertEqual(self._norm(value), self._norm(desk.get(key)), key)
					for df in meta.fields:
						if df.fieldtype not in md.TYPED or df.hidden:
							continue
						level = cint(df.permlevel)
						allowed = level == 0 or (level == 1 and role in LEVEL1)
						self.assertEqual(df.fieldname in doc, allowed, df.fieldname)
					# the price is permlevel 0 on this DocType: every reader sees it, as on Desk
					self.assertEqual(doc["amount"], desk.amount)
					self.assertEqual("billing_amount" in doc, role in LEVEL1)
				finally:
					frappe.set_user("Administrator")

	def test_action_flags_equal_the_permission_checks_of_desk(self):
		for role in READERS:
			with self.subTest(role=role):
				frappe.set_user(self.users[role])
				try:
					draft = mt.get_transport_actions(self.draft.name)
					shown = mt.get_transport_actions(self.submitted.name)
					d = frappe.get_doc(TRN, self.draft.name)
					s = frappe.get_doc(TRN, self.submitted.name)
					self.assertEqual(draft["edit"], bool(frappe.has_permission(TRN, "write", doc=d)))
					self.assertEqual(draft["submit"], bool(frappe.has_permission(TRN, "submit", doc=d)))
					self.assertEqual(draft["delete"], bool(frappe.has_permission(TRN, "delete", doc=d)))
					self.assertEqual(shown["cancel"], bool(frappe.has_permission(TRN, "cancel", doc=s)))
					self.assertFalse(shown["edit"], "a submitted transport is not edited")
					self.assertFalse(shown["submit"])
				finally:
					frappe.set_user("Administrator")

	# ---------- cross company ----------
	def _other_company(self):
		name = f"MT-B-{self.token}"
		if not frappe.db.exists("Company", name):
			company = frappe.new_doc("Company")
			company.update(
				{
					"company_name": name,
					"abbr": "MT" + self.token[:5].upper(),
					"default_currency": frappe.db.get_value("Company", self.company, "default_currency"),
					"country": frappe.db.get_value("Company", self.company, "country"),
				}
			)
			company.name = name
			company.db_insert()
		return name

	def test_a_user_of_another_company_cannot_read_or_change_a_transport(self):
		user = self._user("Card Manager", restrict=self._other_company())
		frappe.set_user(user)
		try:
			self.assertNotIn(self.draft.name, self._every_name())
			for fn in (
				lambda: md.get_doc(TRN, self.draft.name),
				lambda: mt.get_transport_actions(self.draft.name),
				lambda: mt.submit_transport(self.draft.name, self._stamp(self.draft.name)),
				lambda: md.delete_doc(TRN, self.draft.name),
				lambda: md.save_doc(
					TRN,
					json.dumps(
						{"name": self.draft.name, "modified": self._stamp(self.draft.name), "values": {}}
					),
				),
				lambda: cancel_with_reason(TRN, self.submitted.name, "x"),
			):
				with self.assertRaises(frappe.PermissionError):
					fn()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(TRN, self.draft.name, "docstatus"), 0)
		self.assertEqual(frappe.db.get_value(TRN, self.submitted.name, "docstatus"), 1)

	def test_a_new_transport_in_another_company_is_refused_as_on_desk(self):
		other = self._other_company()
		user = self._user("Card Manager", restrict=self.company)
		frappe.set_user(user)
		try:
			payload = self._new_payload(company=other)
			app = self._result_of(lambda: md.save_doc(TRN, payload))

			def on_desk():
				doc = frappe.new_doc(TRN)
				doc.update(self._values(self.equipment, company=other))
				doc.append("items", {"card_equipment": self.equipment.name})
				doc.insert()

			self.assertEqual(app, self._result_of(on_desk))
			self.assertNotEqual(app, "ok")
		finally:
			frappe.set_user("Administrator")

	# ---------- create, edit ----------
	def test_card_user_creates_and_edits_a_draft_but_cannot_submit(self):
		user = self.users["Card User"]
		made = _as(user, md.save_doc, TRN, self._new_payload())
		stored = frappe.get_doc(TRN, made["name"])
		self.assertEqual((stored.docstatus, stored.owner, len(stored.items)), (0, user, 1))
		self.assertTrue(stored.equipment, "the controller fills the machine from the rows")
		_as(
			user,
			md.save_doc,
			TRN,
			json.dumps(
				{"name": stored.name, "modified": made["modified"], "values": {"remarks": "moved at night"}}
			),
		)
		self.assertEqual(frappe.db.get_value(TRN, stored.name, "remarks"), "moved at night")
		with self.assertRaises(frappe.PermissionError):
			_as(user, mt.submit_transport, stored.name, self._stamp(stored.name))

	def test_read_only_roles_cannot_create_or_edit(self):
		with self.assertRaises(frappe.PermissionError):
			_as(self.users["Accounts Manager"], md.save_doc, TRN, self._new_payload())
		with self.assertRaises(frappe.PermissionError):
			_as(
				self.users["Accounts Manager"],
				md.save_doc,
				TRN,
				json.dumps({"name": self.draft.name, "modified": self._stamp(self.draft.name), "values": {}}),
			)

	def test_the_version_is_required_to_save_or_submit(self):
		manager = self.users["Card Manager"]
		for modified in (None, "", "2000-01-01 00:00:00"):
			with self.subTest(modified=modified):
				with self.assertRaises(frappe.TimestampMismatchError):
					_as(
						manager,
						md.save_doc,
						TRN,
						json.dumps(
							{"name": self.draft.name, "modified": modified, "values": {"remarks": "x"}}
						),
					)
				with self.assertRaises(frappe.TimestampMismatchError):
					_as(manager, mt.submit_transport, self.draft.name, modified)
		self.assertEqual(frappe.db.get_value(TRN, self.draft.name, "docstatus"), 0)

	def test_a_submitted_transport_is_not_edited_through_the_form(self):
		with self.assertRaises(frappe.ValidationError):
			_as(
				self.users["Card Manager"],
				md.save_doc,
				TRN,
				json.dumps(
					{
						"name": self.submitted.name,
						"modified": self._stamp(self.submitted.name),
						"values": {"remarks": "x"},
					}
				),
			)

	def test_the_transport_price_editor_role_gates_a_configured_price_as_on_desk(self):
		row = frappe.get_doc(
			{
				"doctype": "Card Project Transport Price",
				"parent": "Card Settings",
				"parenttype": "Card Settings",
				"parentfield": "project_transport_prices",
				"idx": 90,
				"project": self.project,
				"amount": 500,
			}
		)
		row.db_insert()
		frappe.clear_document_cache("Card Settings", "Card Settings")
		for role in ("Card User", "Card Manager"):
			with self.subTest(role=role):
				frappe.set_user(self.users[role])
				try:
					payload = self._new_payload(amount=777, **_paid(self.project))
					app = self._result_of(lambda: md.save_doc(TRN, payload))

					def on_desk():
						doc = frappe.new_doc(TRN)
						doc.update(self._values(self.equipment, amount=777, **_paid(self.project)))
						doc.append("items", {"card_equipment": self.equipment.name})
						doc.insert()

					self.assertEqual(app, self._result_of(on_desk))
					self.assertEqual(app == "ok", role == "Card Manager")
				finally:
					frappe.set_user("Administrator")

	# ---------- submit, workflow, cancel, amend ----------
	def test_card_manager_submits_and_the_machine_moves_as_on_desk(self):
		done = _as(
			self.users["Card Manager"], mt.submit_transport, self.draft.name, self._stamp(self.draft.name)
		)
		self.assertEqual(done["docstatus"], 1)
		self.assertTrue(frappe.db.exists("Card Equipment Assignment", {"equipment": self.equipment.name}))
		self.assertEqual(
			frappe.db.get_value("Card Equipment", self.equipment.name, "current_project"), self.project
		)

	def test_workflow_action_without_a_workflow_is_refused(self):
		if frappe.model.workflow.get_workflow_name(TRN):
			self.skipTest("a workflow is active on this site")
		with self.assertRaises(frappe.ValidationError):
			_as(
				self.users["Card Manager"],
				mt.run_transport_workflow_action,
				self.draft.name,
				"Approve",
				None,
				self._stamp(self.draft.name),
			)

	def test_cancel_with_a_reason_then_amend_once(self):
		manager = self.users["Card Manager"]
		_as(manager, cancel_with_reason, TRN, self.submitted.name, "wrong date")
		self.assertTrue(_as(manager, mt.get_transport_actions, self.submitted.name)["amend"])
		# a Card User holds no amend right
		with self.assertRaises(frappe.PermissionError):
			_as(self.users["Card User"], mt.amend_transport, self.submitted.name)
		amended = _as(manager, mt.amend_transport, self.submitted.name)
		stored = frappe.get_doc(TRN, amended["name"])
		self.assertEqual((stored.amended_from, stored.docstatus), (self.submitted.name, 0))
		with self.assertRaises(frappe.ValidationError):
			_as(manager, mt.amend_transport, self.submitted.name)
		self.assertFalse(_as(manager, mt.get_transport_actions, self.submitted.name)["amend"])

	def test_amend_of_a_transport_that_is_not_cancelled_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			_as(self.users["Card Manager"], mt.amend_transport, self.submitted.name)

	def test_a_later_transfer_blocks_the_cancel_as_on_desk(self):
		other = frappe.new_doc("Project")
		other.project_name = f"MT-PRJ-{self.token}"
		other.company = self.company
		other.cost_center = frappe.db.get_value(
			"Cost Center", {"company": self.company, "is_group": 0}, "name"
		)
		other.insert(ignore_permissions=True)
		later = self._transport(self.second, day=add_days(nowdate(), -2), submit=True, project=other.name)

		def on_desk():
			doc = frappe.get_doc(TRN, self.submitted.name)
			doc.cancel_reason = "x"
			doc.flags.card_cancel_with_reason = True
			doc.cancel()

		desk = self._result_of(on_desk)
		app = self._result_of(
			lambda: _as(self.users["Card Manager"], cancel_with_reason, TRN, self.submitted.name, "x")
		)
		self.assertNotEqual(desk, "ok")
		self.assertEqual(app, desk)
		self.assertEqual(frappe.db.get_value(TRN, later.name, "docstatus"), 1)

	def test_delete_is_the_system_managers(self):
		with self.assertRaises(frappe.PermissionError):
			_as(self.users["Card Manager"], md.delete_doc, TRN, self.draft.name)
		_as(self.users["System Manager"], md.delete_doc, TRN, self.draft.name)
		self.assertFalse(frappe.db.exists(TRN, self.draft.name))

	# ---------- the Accounts Manager's financial decision ----------
	def test_the_financial_decision_is_offered_as_desk_offers_it(self):
		frappe.db.set_value(
			TRN,
			self.submitted.name,
			{"financial_status": "Pending", "cost_bearer": "Customer"},
			update_modified=False,
		)
		for role in READERS:
			with self.subTest(role=role):
				frappe.set_user(self.users[role])
				try:
					financial = mt.get_transport_actions(self.submitted.name)["financial"]
					self.assertEqual(financial["available"], role == "Accounts Manager")
					self.assertEqual(bool(financial["decisions"]), role == "Accounts Manager")
				finally:
					frappe.set_user("Administrator")
		# the author never decides: the submitter is told so instead of being offered the button
		frappe.db.set_value(
			TRN, self.submitted.name, "submitted_by", self.users["Accounts Manager"], update_modified=False
		)
		blocked = _as(self.users["Accounts Manager"], mt.get_transport_actions, self.submitted.name)[
			"financial"
		]
		self.assertFalse(blocked["available"])
		self.assertTrue(blocked["author_blocked"])

	# ---------- the app gate ----------
	def test_the_session_flag_and_the_gate_follow_the_transport_read_right(self):
		from card import mobile

		for role in READERS:
			with self.subTest(role=role):
				self.assertTrue(_as(self.users[role], mobile.has_app_permission, require_employee=False))
				self.assertTrue(_as(self.users[role], mobile.get_session_context)["transports"])
		for role in ("Card Operator", "Card Supervisor"):
			with self.subTest(role=role):
				self.assertFalse(_as(self.users[role], mobile.get_session_context)["transports"])

	# ---------- /code-review and security review of #400 ----------
	def _activate_workflow(self):
		wf = frappe.get_doc("Workflow", WORKFLOWS[TRN])
		wf.is_active = 1
		wf.save()
		self._clear_workflow_cache()
		self.addCleanup(self._clear_workflow_cache)
		self.assertEqual(frappe.model.workflow.get_workflow_name(TRN), WORKFLOWS[TRN])

	@staticmethod
	def _clear_workflow_cache():
		frappe.cache.delete_key("workflow")
		frappe.clear_document_cache("Workflow", WORKFLOWS[TRN])
		frappe.clear_cache(doctype=TRN)

	def _draft_by(self, role):
		"""A draft that a user of `role` creates through the app (so the user is its creator)."""
		user = self.users[role]
		made = _as(user, md.save_doc, TRN, self._new_payload(amount=100, **_paid(self.project)))
		frappe.db.set_value(TRN, made["name"], "workflow_state", "Draft", update_modified=False)
		return made["name"], user

	def _state(self, name):
		return frappe.db.get_value(TRN, name, "workflow_state")

	def _desk_action(self, user, name, action):
		"""The same action through Frappe's own call, as the same user, with the database as it was."""
		return self._result_of(
			lambda: _as(user, lambda: frappe.model.workflow.apply_workflow(frappe.get_doc(TRN, name), action))
		)

	def _app_action(self, user, name, action, reason=None):
		return self._result_of(
			lambda: _as(user, mt.run_transport_workflow_action, name, action, reason, self._stamp(name))
		)

	def test_submit_is_refused_under_an_active_workflow(self):
		self._activate_workflow()
		name, manager = self._draft_by("Card Manager")
		with self.assertRaises(frappe.ValidationError):
			_as(manager, mt.submit_transport, name, self._stamp(name))
		self.assertEqual(frappe.db.get_value(TRN, name, "docstatus"), 0)
		self.assertFalse(_as(manager, mt.get_transport_actions, name)["submit"])

	def test_workflow_actions_equal_desk_for_every_reader_role(self):
		self._activate_workflow()
		for role in READERS:
			for action in (ACTION_SEND, ACTION_APPROVE, "Not An Action"):
				with self.subTest(role=role, action=action):
					name, _creator = self._draft_by("Card Manager")
					user = self.users[role]
					app = self._app_action(user, name, action)
					desk = self._desk_action(user, name, action)
					self.assertEqual(app, desk)
					if action == "Not An Action":
						self.assertNotEqual(app, "ok")

	def test_workflow_actions_are_refused_to_roles_without_a_read_right(self):
		self._activate_workflow()
		name, _creator = self._draft_by("Card Manager")
		for role in NON_READERS:
			with self.subTest(role=role), self.assertRaises(frappe.PermissionError):
				_as(
					self.users[role],
					mt.run_transport_workflow_action,
					name,
					ACTION_SEND,
					None,
					self._stamp(name),
				)

	def test_the_creator_cannot_approve_and_is_not_offered_approve(self):
		self._activate_workflow()
		name, creator = self._draft_by("Card Manager")
		_as(creator, mt.run_transport_workflow_action, name, ACTION_SEND, None, self._stamp(name))
		self.assertEqual(self._state(name), "Pending Review")
		offered = {a["action"] for a in _as(creator, mt.get_transport_actions, name)["workflow"]["actions"]}
		self.assertNotIn(ACTION_APPROVE, offered, "Desk hides Approve from the creator (no self approval)")
		app = self._app_action(creator, name, ACTION_APPROVE)
		self.assertEqual(app, self._desk_action(creator, name, ACTION_APPROVE))
		self.assertNotEqual(app, "ok")
		self.assertEqual(frappe.db.get_value(TRN, name, "docstatus"), 0)

	def test_another_manager_approves_and_the_machine_moves(self):
		self._activate_workflow()
		name, creator = self._draft_by("Card Manager")
		_as(creator, mt.run_transport_workflow_action, name, ACTION_SEND, None, self._stamp(name))
		other = self._user("Card Manager")
		offered = {a["action"] for a in _as(other, mt.get_transport_actions, name)["workflow"]["actions"]}
		self.assertIn(ACTION_APPROVE, offered)
		done = _as(other, mt.run_transport_workflow_action, name, ACTION_APPROVE, None, self._stamp(name))
		self.assertEqual(done["docstatus"], 1)
		self.assertEqual(self._state(name), "Approved")

	def test_return_for_correction_needs_a_reason_and_stores_it(self):
		self._activate_workflow()
		name, creator = self._draft_by("Card Manager")
		_as(creator, mt.run_transport_workflow_action, name, ACTION_SEND, None, self._stamp(name))
		other = self._user("Card Manager")
		for reason in (None, "", "   "):
			with self.subTest(reason=reason), self.assertRaises(frappe.ValidationError):
				_as(other, mt.run_transport_workflow_action, name, ACTION_RETURN, reason, self._stamp(name))
		self.assertEqual(self._state(name), "Pending Review")
		_as(other, mt.run_transport_workflow_action, name, ACTION_RETURN, "wrong machine", self._stamp(name))
		self.assertEqual(self._state(name), "Draft")
		self.assertEqual(frappe.db.get_value(TRN, name, "return_reason"), "wrong machine")

	def test_a_stale_version_is_refused_for_a_workflow_action(self):
		self._activate_workflow()
		name, creator = self._draft_by("Card Manager")
		with self.assertRaises(frappe.TimestampMismatchError):
			_as(creator, mt.run_transport_workflow_action, name, ACTION_SEND, None, "2000-01-01 00:00:00")

	def test_approve_from_draft_is_refused_where_the_company_requires_the_review(self):
		from unittest.mock import patch

		self._activate_workflow()
		name, _creator = self._draft_by("Card Manager")
		other = self._user("Card Manager")
		with patch("card.governance_workflows.review_required", return_value=True):
			app = self._app_action(other, name, ACTION_APPROVE)
			desk = self._desk_action(other, name, ACTION_APPROVE)
		self.assertEqual(app, desk)
		self.assertNotEqual(app, "ok")
		self.assertEqual(frappe.db.get_value(TRN, name, "docstatus"), 0)

	def test_editing_a_draft_needs_a_role_that_may_edit_in_its_workflow_state(self):
		self._activate_workflow()
		name, creator = self._draft_by("Card Manager")
		_as(creator, mt.run_transport_workflow_action, name, ACTION_SEND, None, self._stamp(name))
		self.assertEqual(self._state(name), "Pending Review")
		card_user = self.users["Card User"]
		edit = json.dumps({"name": name, "modified": self._stamp(name), "values": {"remarks": "x"}})
		with self.assertRaises(frappe.PermissionError):
			_as(card_user, md.save_doc, TRN, edit)
		self.assertFalse(_as(card_user, mt.get_transport_actions, name)["edit"])
		self.assertFalse(_as(card_user, md.get_doc, TRN, name)["actions"]["edit"])
		manager_edit = json.dumps({"name": name, "modified": self._stamp(name), "values": {"remarks": "y"}})
		_as(creator, md.save_doc, TRN, manager_edit)
		self.assertEqual(frappe.db.get_value(TRN, name, "remarks"), "y")

	def _set_second_person_rule(self, value=1):
		settings = {
			"parent": "Card Settings",
			"parenttype": "Card Settings",
			"parentfield": "company_settings",
		}
		name = frappe.db.get_value("Card Company Settings", {**settings, "company": self.company}, "name")
		if not name:
			row = frappe.get_doc(
				{
					"doctype": "Card Company Settings",
					**settings,
					"idx": 100 + frappe.db.count("Card Company Settings", settings),
					"company": self.company,
				}
			)
			row.db_insert()
			name = row.name
		frappe.db.set_value("Card Company Settings", name, "require_intake_second_person", value)
		frappe.clear_document_cache("Card Settings", "Card Settings")

	def test_the_second_person_rule_runs_through_the_app(self):
		self._set_second_person_rule(1)
		user = self.users["Card Manager"]
		made = _as(
			user,
			md.save_doc,
			TRN,
			self._new_payload(intake_source_key="MT-2P-" + self.token, intake_channel="Paper"),
		)
		name = made["name"]
		desk = self._result_of(lambda: _as(user, lambda: frappe.get_doc(TRN, name).submit()))
		app = self._result_of(lambda: _as(user, mt.submit_transport, name, self._stamp(name)))
		self.assertEqual(app, desk)
		self.assertEqual(app, "IntakeSecondPersonError")  # a PermissionError subclass
		self.assertEqual(frappe.db.get_value(TRN, name, "docstatus"), 0)
		other = self._user("Card Manager")
		done = _as(other, mt.submit_transport, name, self._stamp(name))
		self.assertEqual(done["docstatus"], 1)

	def test_the_second_person_rule_runs_through_the_workflow_approve(self):
		self._set_second_person_rule(1)
		self._activate_workflow()
		enterer, editor, third = (
			self.users["Card Manager"],
			self._user("Card Manager"),
			self._user("Card Manager"),
		)
		payload = self._new_payload(
			amount=100, intake_source_key="MT-WF-" + self.token, intake_channel="Paper", **_paid(self.project)
		)
		name = _as(enterer, md.save_doc, TRN, payload)["name"]
		frappe.db.set_value(TRN, name, "workflow_state", "Draft", update_modified=False)
		# the editor saved the draft, so the editor may not approve it where the company asks for a second person
		edit = json.dumps({"name": name, "modified": self._stamp(name), "values": {"remarks": "checked"}})
		_as(editor, md.save_doc, TRN, edit)
		_as(enterer, mt.run_transport_workflow_action, name, ACTION_SEND, None, self._stamp(name))
		app = self._app_action(editor, name, ACTION_APPROVE)
		desk = self._desk_action(editor, name, ACTION_APPROVE)
		self.assertEqual(app, desk)
		self.assertEqual(app, "IntakeSecondPersonError")
		self.assertEqual(frappe.db.get_value(TRN, name, "docstatus"), 0)
		done = _as(third, mt.run_transport_workflow_action, name, ACTION_APPROVE, None, self._stamp(name))
		self.assertEqual(done["docstatus"], 1)

	def test_return_for_correction_by_a_card_user_equals_desk(self):
		self._activate_workflow()
		name, creator = self._draft_by("Card Manager")
		_as(creator, mt.run_transport_workflow_action, name, ACTION_SEND, None, self._stamp(name))
		user = self.users["Card User"]
		app = self._app_action(user, name, ACTION_RETURN, "wrong machine")
		desk = self._result_of(
			lambda: _as(
				user,
				lambda: frappe.model.workflow.apply_workflow(frappe.get_doc(TRN, name), ACTION_RETURN),
			)
		)
		self.assertEqual(self._state(name), "Pending Review", "neither path moved the state")
		self.assertEqual(app == "ok", desk == "ok")

	def test_submit_outcomes_equal_desk_for_all_seven_roles(self):
		for role in EVERY_ROLE:
			with self.subTest(role=role):
				user = self.users[role]
				fresh = self._transport(self._equipment())
				if role in READERS:
					desk = self._result_of(
						lambda: _as(user, lambda: frappe.get_doc(TRN, fresh.name).submit())
					)
					app = self._result_of(
						lambda: _as(user, mt.submit_transport, fresh.name, self._stamp(fresh.name))
					)
					self.assertEqual(app, desk, "submit")
				else:
					with self.assertRaises(frappe.PermissionError):
						_as(user, mt.submit_transport, fresh.name, self._stamp(fresh.name))

	def test_cancel_outcomes_equal_the_cancel_right_for_all_seven_roles(self):
		for role in EVERY_ROLE:
			with self.subTest(role=role):
				user = self.users[role]
				done = self._transport(self._equipment(), submit=True)
				outcome = self._result_of(lambda: _as(user, cancel_with_reason, TRN, done.name, "reason"))
				doc = frappe.get_doc(TRN, done.name)
				allowed = bool(frappe.has_permission(TRN, "cancel", doc=doc, user=user))
				self.assertEqual(outcome == "ok", allowed)

	def test_amend_outcomes_equal_the_amend_right_for_all_seven_roles(self):
		cancelled = self._transport(self._equipment(), submit=True)
		cancel_with_reason(TRN, cancelled.name, "wrong")
		for role in EVERY_ROLE:
			with self.subTest(role=role):
				user = self.users[role]
				outcome = self._result_of(lambda: _as(user, mt.amend_transport, cancelled.name))
				if role in NON_READERS:
					self.assertEqual(outcome, "PermissionError")
				else:
					doc = frappe.get_doc(TRN, cancelled.name)
					may = bool(frappe.has_permission(TRN, "amend", doc=doc, user=user)) and bool(
						frappe.has_permission(TRN, "create", user=user)
					)
					self.assertEqual(outcome == "ok", may)

	def test_amend_and_print_flags_and_row_amounts_equal_desk(self):
		cancelled = self._transport(self._equipment(), submit=True)
		cancel_with_reason(TRN, cancelled.name, "wrong")
		for role in READERS:
			with self.subTest(role=role):
				user = self.users[role]
				flags = _as(user, mt.get_transport_actions, cancelled.name)
				doc = frappe.get_doc(TRN, cancelled.name)
				self.assertEqual(
					flags["amend"], bool(frappe.has_permission(TRN, "amend", doc=doc, user=user))
				)
				self.assertEqual(
					flags["print"], bool(frappe.has_permission(TRN, "print", doc=doc, user=user))
				)
				self.assertFalse(flags["cancel"], "a cancelled transport is not cancelled again")
				desk = _as(user, frappe.client.get, TRN, cancelled.name)
				rows = _as(user, md.get_doc, TRN, cancelled.name)["doc"]["items"]
				self.assertEqual(len(rows), len(desk["items"]))
				for app_row, desk_row in zip(rows, desk["items"], strict=True):
					self.assertEqual(self._norm(app_row["amount"]), self._norm(desk_row.amount))
					self.assertEqual(app_row["card_equipment"], desk_row.card_equipment)

	def test_amend_clears_the_assignment_links_and_the_amended_draft_submits(self):
		manager = self.users["Card Manager"]
		equipment = self._equipment()
		first = self._transport(equipment, submit=True)
		self.assertTrue(frappe.db.get_value(TRN, first.name, "created_assignment"))
		_as(manager, cancel_with_reason, TRN, first.name, "wrong date")
		amended = _as(manager, mt.amend_transport, first.name)
		stored = frappe.get_doc(TRN, amended["name"])
		for holder in (stored, *stored.items):
			self.assertFalse(holder.created_assignment)
			self.assertFalse(holder.previous_assignment)
		# the status is derived on save for the new draft; a carried decision would show here as Approved or Rejected
		self.assertNotIn(stored.financial_status, ("Pending", "Approved", "Rejected"))
		for fieldname in (
			"financial_decision",
			"cancel_reason",
			"return_reason",
			"submitted_by",
		):
			self.assertFalse(stored.get(fieldname), fieldname)
		done = _as(manager, mt.submit_transport, stored.name, self._stamp(stored.name))
		self.assertEqual(done["docstatus"], 1)
		self.assertEqual(
			frappe.db.get_value("Card Equipment", equipment.name, "current_project"), self.project
		)

	def test_amend_carries_no_recorded_financial_decision_and_no_posting_state(self):
		manager = self.users["Card Manager"]
		first = self._transport(self._equipment())
		frappe.db.set_value(TRN, first.name, "responsibility", "Company pays, bills the customer")
		frappe.get_doc(TRN, first.name).submit()
		_as(manager, cancel_with_reason, TRN, first.name, "wrong date")
		# what an Accounts Manager's recorded decision and a posting leave on the cancelled transport
		frappe.db.set_value(
			TRN,
			first.name,
			{
				"financial_status": "Approved",
				"financial_decision": "Bill customer",
				"customer": self.customer,
				"billing_amount": 650,
				"billing_reference": "R-1",
				"decision_note": "agreed",
				"financial_approver": self.users["Accounts Manager"],
				"financial_decided_on": frappe.utils.now_datetime(),
				"posted": 1,
			},
		)
		amended = _as(manager, mt.amend_transport, first.name)
		stored = frappe.get_doc(TRN, amended["name"])
		for fieldname in FINANCIAL_FIELDS:
			if fieldname != "financial_status":
				self.assertFalse(stored.get(fieldname), fieldname)
		self.assertEqual(stored.financial_status, "Pending", "derived again for the new draft, not carried")
		self.assertFalse(stored.posted)
		self.assertFalse(stored.purchase_invoice)
		self.assertFalse(stored.gl_posting)
		self.assertNotEqual(stored.workflow_state, "Cancelled")

	def test_amend_checks_for_an_earlier_amendment_with_a_locking_read(self):
		"""A plain read would use this transaction's older snapshot and miss an amendment the other request just
		committed (InnoDB REPEATABLE READ): the check is a locking read, taken after the row lock."""
		from unittest.mock import patch

		manager = self.users["Card Manager"]
		first = self._transport(self._equipment(), submit=True)
		_as(manager, cancel_with_reason, TRN, first.name, "wrong date")
		real, calls = frappe.db.get_value, []

		def spy(*args, **kwargs):
			calls.append((args, kwargs))
			return real(*args, **kwargs)

		with patch.object(frappe.db, "get_value", side_effect=spy):
			_as(manager, mt.amend_transport, first.name)
		locking = [
			a
			for a, k in calls
			if k.get("for_update") and len(a) > 1 and isinstance(a[1], dict) and a[1].get("amended_from")
		]
		self.assertTrue(locking, "the already-amended check must be a locking read")
		with self.assertRaises(frappe.ValidationError):
			_as(manager, mt.amend_transport, first.name)

	def test_amend_keeps_the_intake_source_key_so_the_same_sheet_is_not_entered_again(self):
		manager = self.users["Card Manager"]
		key = "MT-AM-" + self.token
		first = self._transport(self._equipment())
		evidence = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"{frappe.generate_hash(length=6)}-sheet.png",
				"content": png("mt-am-" + self.token),
				"is_private": 1,
			}
		).insert(ignore_permissions=True)
		doc = frappe.get_doc(TRN, first.name)
		doc.update(
			{"intake_source_key": key, "intake_channel": "Paper", "intake_evidence": evidence.file_url}
		)
		doc.save(ignore_permissions=True)
		frappe.get_doc(TRN, first.name).submit()
		_as(manager, cancel_with_reason, TRN, first.name, "wrong date")
		origin = frappe.db.get_value(TRN, first.name, ["intake_evidence", "intake_evidence_hash"])
		self.assertTrue(origin[1], "the origin holds the hash of its evidence file")
		amended = _as(manager, mt.amend_transport, first.name)
		kept = frappe.db.get_value(
			TRN,
			amended["name"],
			[
				"intake_source_key",
				"intake_channel",
				"intake_declared",
				"intake_evidence",
				"intake_evidence_hash",
			],
		)
		self.assertEqual(tuple(kept[:2]), (key, "Paper"))
		self.assertEqual(cint(kept[2]), 1)
		self.assertEqual(
			tuple(kept[3:]), tuple(origin), "the evidence file and its hash travel with the amendment"
		)
		again = frappe.new_doc(TRN)
		again.update(self._values(self.equipment, intake_source_key=key, intake_channel="Paper"))
		again.append("items", {"card_equipment": self.equipment.name})
		with self.assertRaises(DuplicateIntakeError):
			company_paid(again).insert(ignore_permissions=True)
