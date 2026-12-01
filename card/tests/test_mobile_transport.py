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
from card.tests.test_customer import _CustomerCardsBase
from card.tests.transport_parties import company_paid, company_paid_values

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


def _paid(company):
	"""The company pays and bears the cost: the case the transport price rule applies to."""
	return {"responsibility": "Company bears the cost", **company_paid_values(company)}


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
					payload = self._new_payload(amount=777, **_paid(self.company))
					app = self._result_of(lambda: md.save_doc(TRN, payload))

					def on_desk():
						doc = frappe.new_doc(TRN)
						doc.update(self._values(self.equipment, amount=777, **_paid(self.company)))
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
