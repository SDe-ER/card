# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""FR-205 (Owner decision DEC-20261130-002, phase a): Card Mobile monthly cards with Desk parity.

The oracle is Desk: for each role the app must return exactly what Desk's own paths return and allow exactly what
Desk's permission checks allow. ``frappe.get_list`` is the oracle of the list, ``frappe.client.get`` (the form's
load, field levels applied) the oracle of one card, ``frappe.has_permission`` the oracle of every action flag. The
writes are proven through the controller rules they must not bypass: the month-end approval, creator-never-approves
and the open-month edit rule. All data is per-test and rolled back."""

import json

import frappe
import frappe.client
import frappe.model.workflow
from frappe.tests import IntegrationTestCase

from card import governance
from card import mobile_monthly_cards as mc
from card.cancel_reason import cancel_with_reason
from card.field_privacy import CARD_MONEY_FIELDS
from card.tests.test_card_sod import SETTINGS
from card.tests.test_controllers import _days
from card.tests.test_customer import _CustomerCardsBase

CARD = mc.DOCTYPE
FULL_ROLES = ("Card User", "Card Manager", "System Manager", "Accounts Manager")
EVERY_ROLE = (
	"Card Operator",
	"Card User",
	"Card Supervisor",
	"Card Manager",
	"Accounts User",
	"Accounts Manager",
	"System Manager",
)
# Desk reads the amounts of these roles (permlevel 1 read); no other role sees them
MONEY_ROLES = {"Card User", "Card Manager", "System Manager", "Accounts Manager"}


def _as(user, fn, *args, **kwargs):
	frappe.set_user(user)
	try:
		return fn(*args, **kwargs)
	finally:
		frappe.set_user("Administrator")


class TestMobileMonthlyCards(_CustomerCardsBase):
	def setUp(self):
		super().setUp()
		self.users = {role: self._user(role) for role in EVERY_ROLE}
		self.equipment = self._equipment()
		self.type_add, self.type_deduct = mc._select_options(mc.ADJUSTMENT_DOCTYPE, "adjustment_type")
		self.draft = self._card(
			adjustments=[{"adjustment_type": self.type_deduct, "description": "fine", "amount": 50}]
		)
		self.submitted = self._card(submit=True)

	def tearDown(self):
		frappe.set_user("Administrator")
		super().tearDown()

	# ---------- builders ----------
	def _stamp(self, name):
		"""The version of a card as the app returns it (``modified``)."""
		return str(frappe.db.get_value(CARD, name, "modified"))

	def _user(self, role, restrict=None):
		email = f"mmc-{role.lower().replace(' ', '')}-{frappe.generate_hash(length=6)}@example.com"
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": "FR-205 " + role,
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

	def _card(self, adjustments=None, submit=False, month="09", equipment=None):
		doc = frappe.new_doc(CARD)
		doc.update(
			{
				"equipment": (equipment or self._equipment()).name,
				"project": self.project,
				"shift": "نهاري",
				"month": month,
				"year": 2026,
			}
		)
		for row in _days([8, 8, 8]):
			doc.append("days", row)
		for adjustment in adjustments or ():
			doc.append("adjustments", {"adjustment_date": "2026-09-02", **adjustment})
		doc.insert(ignore_permissions=True)
		if submit:
			doc.submit()
		doc.reload()
		return doc

	def _payload(self, **extra):
		"""A new card as the app sends it."""
		eq = self._equipment()
		return json.dumps(
			{
				"header": {
					"equipment": eq.name,
					"project": self.project,
					"shift": "نهاري",
					"month": "09",
					"year": 2026,
				},
				"days": [
					{"operation_date": "2026-09-01", "day_status": "عمل", "working_hours": 8},
					{"operation_date": "2026-09-02", "day_status": "عمل", "working_hours": 6},
				],
				**extra,
			}
		)

	# ---------- who gets which screen ----------
	def test_access_mode_per_role(self):
		expected = {
			"Card Operator": "operator",
			"Card User": "full",
			"Card Supervisor": "review",
			"Card Manager": "full",
			"Accounts Manager": "full",
			"System Manager": "full",
		}
		for role, mode in expected.items():
			with self.subTest(role=role):
				self.assertEqual(_as(self.users[role], mc.get_card_access)["mode"], mode)

	def test_accounts_user_has_no_access(self):
		with self.assertRaises(frappe.PermissionError):
			_as(self.users["Accounts User"], mc.get_card_access)

	def test_capabilities_equal_the_role_permissions_of_desk(self):
		for role in FULL_ROLES:
			with self.subTest(role=role):
				frappe.set_user(self.users[role])
				try:
					caps = mc.get_card_access()
					for ptype in ("create", "write", "submit", "cancel", "amend", "delete", "print"):
						self.assertEqual(caps[ptype], bool(frappe.has_permission(CARD, ptype)), ptype)
					self.assertEqual(caps["view_money"], role in MONEY_ROLES)
				finally:
					frappe.set_user("Administrator")

	# ---------- list: the same rows as Desk's list ----------
	def test_list_returns_what_desk_lists_and_the_amounts_only_to_money_roles(self):
		for role in FULL_ROLES:
			with self.subTest(role=role):
				frappe.set_user(self.users[role])
				try:
					desk = {
						r.name
						for r in frappe.get_list(
							CARD, filters={"year": 2026, "month": "09"}, limit_page_length=0
						)
					}
					app = mc.list_cards(year=2026, month="09", page_length=100)
					names = {r["name"] for r in app["rows"]}
					self.assertEqual(
						names & {self.draft.name, self.submitted.name}, {self.draft.name, self.submitted.name}
					)
					self.assertTrue(names <= desk, "the app lists a card Desk does not")
					self.assertEqual(any("net_amount" in r for r in app["rows"]), role in MONEY_ROLES)
				finally:
					frappe.set_user("Administrator")

	def test_roles_without_a_card_right_list_nothing(self):
		for role in ("Card Operator", "Card Supervisor", "Accounts User"):
			with self.subTest(role=role), self.assertRaises(frappe.PermissionError):
				_as(self.users[role], mc.list_cards)

	def test_list_filter_values_are_checked(self):
		with self.assertRaises(frappe.ValidationError):
			_as(self.users["Card Manager"], mc.list_cards, docstatus=7)

	# ---------- one card: the same fields as Desk's form ----------
	def test_get_card_returns_exactly_the_fields_desk_loads(self):
		for role in FULL_ROLES:
			with self.subTest(role=role):
				frappe.set_user(self.users[role])
				try:
					desk = frappe.client.get(CARD, self.draft.name)
					doc = mc.get_card(self.draft.name)["doc"]
					parent_keys = {k for k in doc if k not in ("days", "adjustments")}
					# nothing Desk hides is returned; the money fields are there only for the roles Desk shows them to
					for field in CARD_MONEY_FIELDS:
						self.assertEqual(field in doc, role in MONEY_ROLES, field)
						if field not in doc:
							self.assertIsNone(desk.get(field), field)
					self.assertTrue(
						parent_keys - {"name", "owner", "creation", "modified", "docstatus"} <= set(desk)
					)
					self.assertEqual(len(doc["days"]), len(desk.days))
					for row, desk_row in zip(doc["adjustments"], desk.adjustments, strict=True):
						self.assertEqual("amount" in row, role in MONEY_ROLES)
						if "amount" in row:
							self.assertEqual(row["amount"], desk_row.amount)
						else:
							self.assertIsNone(desk_row.get("amount"))
				finally:
					frappe.set_user("Administrator")

	def test_get_card_refuses_the_roles_without_the_full_screen(self):
		for role in ("Card Operator", "Card Supervisor", "Accounts User"):
			with self.subTest(role=role), self.assertRaises(frappe.PermissionError):
				_as(self.users[role], mc.get_card, self.draft.name)

	def test_action_flags_equal_the_permission_checks_of_desk(self):
		for role in FULL_ROLES:
			with self.subTest(role=role):
				frappe.set_user(self.users[role])
				try:
					draft = mc.get_card(self.draft.name)["actions"]
					shown = mc.get_card(self.submitted.name)["actions"]
					doc = frappe.get_doc(CARD, self.draft.name)
					self.assertEqual(draft["edit"], bool(frappe.has_permission(CARD, "write", doc=doc)))
					self.assertEqual(draft["delete"], bool(frappe.has_permission(CARD, "delete", doc=doc)))
					self.assertEqual(draft["submit"], bool(frappe.has_permission(CARD, "submit", doc=doc)))
					sub = frappe.get_doc(CARD, self.submitted.name)
					self.assertEqual(shown["cancel"], bool(frappe.has_permission(CARD, "cancel", doc=sub)))
					self.assertFalse(shown["edit"], "an approved card is not editable")
					self.assertFalse(shown["amend"])
				finally:
					frappe.set_user("Administrator")

	# ---------- cross company and BOLA ----------
	def test_a_user_of_another_company_cannot_read_the_card(self):
		other = f"MMC-B-{self.token}"
		company = frappe.new_doc("Company")
		company.update(
			{
				"company_name": other,
				"abbr": "MB" + self.token[:5].upper(),
				"default_currency": frappe.db.get_value("Company", self.company, "default_currency"),
				"country": frappe.db.get_value("Company", self.company, "country"),
			}
		)
		company.name = other
		company.db_insert()
		user = self._user("Card Manager", restrict=other)
		for fn, args in ((mc.get_card, (self.draft.name,)), (mc.delete_card, (self.draft.name,))):
			with self.subTest(fn=fn.__name__), self.assertRaises(frappe.PermissionError):
				_as(user, fn, *args)
		with self.assertRaises(frappe.PermissionError):
			_as(user, mc.save_card, json.dumps({"name": self.draft.name, "header": {"site_location": "x"}}))
		self.assertNotIn(self.draft.name, {r["name"] for r in _as(user, mc.list_cards)["rows"]})

	def test_an_unknown_or_malformed_name_is_refused(self):
		for name in ("EOMC-NOPE-0001", ""):
			with (
				self.subTest(name=name),
				self.assertRaises((frappe.PermissionError, frappe.DoesNotExistError)),
			):
				_as(self.users["Card Manager"], mc.get_card, name)

	# ---------- create and edit a draft ----------
	def test_card_user_creates_and_edits_a_draft_like_desk(self):
		user = self.users["Card User"]
		result = _as(user, mc.save_card, self._payload())
		stored = frappe.get_doc(CARD, result["name"])
		self.assertEqual(stored.docstatus, 0)
		self.assertEqual(stored.owner, user)
		self.assertEqual(len(stored.days), 2)
		self.assertEqual(stored.total_working_hours, 14, "the controller computes the totals")
		self.assertEqual(
			stored.days[0].day_name, mc.DAY_NAMES[(stored.days[0].operation_date.weekday() + 1) % 7]
		)
		edit = {
			"name": stored.name,
			"modified": result["modified"],
			"days": [{"name": r.name, "working_hours": 5} for r in stored.days],
		}
		_as(user, mc.save_card, json.dumps(edit))
		self.assertEqual(frappe.db.get_value(CARD, stored.name, "total_working_hours"), 10)

	def test_a_stale_save_is_refused(self):
		user = self.users["Card Manager"]
		result = _as(user, mc.save_card, self._payload())
		frappe.db.set_value(CARD, result["name"], "modified", "2000-01-01 00:00:00", update_modified=False)
		with self.assertRaises(frappe.TimestampMismatchError):
			_as(
				user,
				mc.save_card,
				json.dumps({"name": result["name"], "modified": result["modified"], "header": {}}),
			)

	def test_accounts_manager_reads_but_cannot_write(self):
		user = self.users["Accounts Manager"]
		with self.assertRaises(frappe.PermissionError):
			_as(user, mc.save_card, self._payload())
		with self.assertRaises(frappe.PermissionError):
			_as(user, mc.save_card, json.dumps({"name": self.draft.name, "days": []}))
		with self.assertRaises(frappe.PermissionError):
			_as(user, mc.submit_card, self.draft.name)

	def test_card_user_cannot_write_an_amount_as_on_desk(self):
		"""Level 1 is read only for a Card User: a new adjustment has no amount (required), as on the Desk form."""
		row = {
			"adjustment_date": "2026-09-02",
			"adjustment_type": self.type_deduct,
			"description": "x",
			"amount": 10,
		}
		with self.assertRaises(frappe.ValidationError):
			_as(self.users["Card User"], mc.save_card, self._payload(adjustments=[row]))
		manager = _as(self.users["Card Manager"], mc.save_card, self._payload(adjustments=[row]))
		self.assertEqual(frappe.db.get_value(CARD, manager["name"], "total_deductions"), 10)

	def test_the_header_takes_only_the_fields_the_form_types(self):
		user = self.users["Card Manager"]
		forged = {
			"header": {
				"equipment": self._equipment().name,
				"month": "09",
				"year": 2026,
				"shift": "نهاري",
				"project": self.project,
				"net_amount": 999999,
				"approved_by": "Guest",
				"docstatus": 1,
				"company": "X",
			}
		}
		result = _as(user, mc.save_card, json.dumps({**json.loads(self._payload()), **forged}))
		stored = frappe.get_doc(CARD, result["name"])
		self.assertEqual(stored.docstatus, 0)
		self.assertNotEqual(stored.net_amount, 999999)
		self.assertFalse(stored.approved_by)

	def test_a_submitted_card_is_not_saved_by_the_app(self):
		with self.assertRaises(frappe.ValidationError):
			_as(
				self.users["Card Manager"],
				mc.save_card,
				json.dumps({"name": self.submitted.name, "days": []}),
			)

	# ---------- approval rules are the controller's ----------
	def test_submit_needs_the_submit_right(self):
		with self.assertRaises(frappe.PermissionError):
			_as(self.users["Card User"], mc.submit_card, self.draft.name)

	def test_submit_before_the_month_ends_is_refused(self):
		"""FR-191: the current month cannot be approved; the app gets Desk's refusal."""
		today = frappe.utils.getdate()
		doc = frappe.new_doc(CARD)
		doc.update(
			{
				"equipment": self._equipment().name,
				"project": self.project,
				"shift": "نهاري",
				"month": "%02d" % today.month,
				"year": today.year,
			}
		)
		doc.append(
			"days",
			{"operation_date": today.replace(day=1).isoformat(), "day_status": "عمل", "working_hours": 0},
		)
		doc.insert(ignore_permissions=True)
		with self.assertRaises(frappe.ValidationError):
			_as(self.users["Card Manager"], mc.submit_card, doc.name, self._stamp(doc.name))

	def test_creator_never_approves_when_the_company_refuses(self):
		"""FR-143 / DEC-20261129-003 2e: the company rule Refuse stops the preparer's own approval."""
		name = frappe.db.get_value("Card Company Settings", {**SETTINGS, "company": self.company}, "name")
		if not name:
			row = frappe.get_doc(
				{"doctype": "Card Company Settings", **SETTINGS, "idx": 100, "company": self.company}
			)
			row.db_insert()
			name = row.name
		frappe.db.set_value("Card Company Settings", name, governance.RULE_FIELD, governance.RULE_REFUSE)
		frappe.clear_document_cache("Card Settings", "Card Settings")
		manager = self.users["Card Manager"]
		created = _as(manager, mc.save_card, self._payload())
		with self.assertRaises(frappe.PermissionError):
			_as(manager, mc.submit_card, created["name"], self._stamp(created["name"]))
		self.assertEqual(frappe.db.get_value(CARD, created["name"], "docstatus"), 0)
		# another Card Manager approves
		_as(self._user("Card Manager"), mc.submit_card, created["name"], self._stamp(created["name"]))
		self.assertEqual(frappe.db.get_value(CARD, created["name"], "docstatus"), 1)

	def test_cancel_and_amend(self):
		manager = self.users["Card Manager"]
		_as(manager, cancel_with_reason, CARD, self.submitted.name, "mobile test")
		self.assertTrue(_as(manager, mc.get_card, self.submitted.name)["actions"]["amend"])
		with self.assertRaises(frappe.PermissionError):
			_as(self.users["Accounts Manager"], mc.amend_card, self.submitted.name)
		amended = _as(manager, mc.amend_card, self.submitted.name)
		self.assertEqual(frappe.db.get_value(CARD, amended["name"], "amended_from"), self.submitted.name)
		self.assertEqual(frappe.db.get_value(CARD, amended["name"], "docstatus"), 0)
		with self.assertRaises(frappe.ValidationError):
			_as(manager, mc.amend_card, self.submitted.name)

	def test_delete_is_the_system_managers(self):
		with self.assertRaises(frappe.PermissionError):
			_as(self.users["Card Manager"], mc.delete_card, self.draft.name)
		_as(self.users["System Manager"], mc.delete_card, self.draft.name)
		self.assertFalse(frappe.db.exists(CARD, self.draft.name))

	def test_a_cash_row_is_kept_as_stored(self):
		"""Cash payments are a later phase: a cash row sent back with other values is not changed by the app."""
		rows = [
			{
				"adjustment_date": "2026-09-02",
				"adjustment_type": self.type_deduct,
				"description": "cash",
				"amount": 40,
				"is_cash_disbursement": 1,
			},
		]
		merged = mc._merged_rows(self.draft, "adjustments", rows, mc.ADJUSTMENT_FIELDS, True)
		self.assertNotIn(mc.CASH_FLAG, merged[0], "a new row never carries the cash flag from the app")

	def test_workflow_action_without_a_workflow_is_refused(self):
		if frappe.model.workflow.get_workflow_name(CARD):
			self.skipTest("a workflow is active on this site")
		with self.assertRaises(frappe.ValidationError):
			_as(
				self.users["Card Manager"],
				mc.run_workflow_action,
				self.draft.name,
				"Approve",
				None,
				self._stamp(self.draft.name),
			)

	# ---------- the app gate and the link search ----------
	def test_the_app_gate_admits_the_roles_that_read_cards_in_desk(self):
		from card import mobile

		for role in FULL_ROLES:
			with self.subTest(role=role):
				self.assertTrue(_as(self.users[role], mobile.has_app_permission, require_employee=False))
				self.assertTrue(_as(self.users[role], mobile.get_session_context)["monthly_cards"])
		self.assertFalse(_as(self.users["Card Operator"], mobile.get_session_context)["monthly_cards"])
		self.assertFalse(_as(self.users["Card Supervisor"], mobile.get_session_context)["monthly_cards"])
		with self.assertRaises(frappe.PermissionError):
			_as(self.users["Accounts User"], mobile.get_session_context)

	def test_search_options_lists_only_the_two_link_doctypes_the_form_types_into(self):
		found = _as(
			self.users["Card Manager"], mc.search_options, "Card Equipment", self.equipment.equipment_name
		)
		self.assertIn(self.equipment.name, {o["value"] for o in found})
		for doctype in ("User", "Company", "Card Monthly Card"):
			with self.subTest(doctype=doctype), self.assertRaises(frappe.PermissionError):
				_as(self.users["Card Manager"], mc.search_options, doctype, "")
		with self.assertRaises(frappe.PermissionError):
			_as(self.users["Card Operator"], mc.search_options, "Card Equipment", "")

	# ---------- review fixes (Fable review of PR #394) ----------
	def test_the_version_is_required_to_save_submit_or_act(self):
		"""F1: a request without ``modified``, or with an old one, never overwrites or approves a newer card."""
		manager = self.users["Card Manager"]
		stamp = self._stamp(self.draft.name)
		for modified in (None, "", "2000-01-01 00:00:00"):
			with self.subTest(modified=modified):
				with self.assertRaises(frappe.TimestampMismatchError):
					_as(
						manager,
						mc.save_card,
						json.dumps({"name": self.draft.name, "modified": modified, "days": []}),
					)
				with self.assertRaises(frappe.TimestampMismatchError):
					_as(manager, mc.submit_card, self.draft.name, modified)
				if not frappe.model.workflow.get_workflow_name(CARD):
					# the version is checked before the workflow is looked at
					with self.assertRaises(frappe.TimestampMismatchError):
						_as(manager, mc.run_workflow_action, self.draft.name, "Approve", None, modified)
		self.assertEqual(self._stamp(self.draft.name), stamp)
		self.assertEqual(len(frappe.get_doc(CARD, self.draft.name).days), 3, "nothing was replaced")

	def test_a_repeated_row_name_is_refused(self):
		"""F3: the same stored row sent twice would be counted twice in the totals."""
		row = self.draft.adjustments[0]
		payload = {
			"name": self.draft.name,
			"modified": self._stamp(self.draft.name),
			"adjustments": [{"name": row.name}, {"name": row.name}],
		}
		with self.assertRaises(frappe.ValidationError):
			_as(self.users["Card Manager"], mc.save_card, json.dumps(payload))
		self.assertEqual(frappe.db.get_value(CARD, self.draft.name, "total_deductions"), 50)

	def test_a_level_zero_reader_gets_no_amount(self):
		"""F4: a role that reads the card at level 0 only (a Custom DocPerm) gets no amount on the card, on its
		adjustment rows or in the list: the strip code, not the shipped DocPerm, is what holds here."""
		role = "FR205 Level Zero Reader"
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role}).insert(ignore_permissions=True)
		frappe.get_doc(
			{
				"doctype": "Custom DocPerm",
				"parent": CARD,
				"parenttype": "DocType",
				"parentfield": "permissions",
				"role": role,
				"permlevel": 0,
				"read": 1,
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(doctype=CARD)
		frappe.local.role_permissions = {}
		user = self._user(role)
		self.addCleanup(frappe.clear_cache, doctype=CARD)
		access = _as(user, mc.get_card_access)
		self.assertEqual(access["mode"], "full")
		self.assertFalse(access["view_money"])
		self.assertFalse(access["write_money"])
		shown = _as(user, mc.get_card, self.draft.name)
		for field in CARD_MONEY_FIELDS:
			self.assertNotIn(field, shown["doc"], field)
		self.assertTrue(shown["doc"]["adjustments"])
		for row in shown["doc"]["adjustments"]:
			self.assertNotIn("amount", row)
		rows = _as(user, mc.list_cards, year=2026, month="09")["rows"]
		self.assertIn(self.draft.name, {r["name"] for r in rows})
		for row in rows:
			self.assertNotIn("net_amount", row)
			self.assertNotIn("customer_net_amount", row)

	def test_the_edit_flag_of_an_open_month_card_needs_the_submit_right(self):
		"""The edit button is shown only when Frappe will accept the save: an update after submit needs submit."""
		from card.open_month import STATE_OPEN_MONTH

		frappe.db.set_value(CARD, self.submitted.name, "workflow_state", STATE_OPEN_MONTH)
		manager = _as(self.users["Card Manager"], mc.get_card, self.submitted.name)["actions"]
		user = _as(self.users["Card User"], mc.get_card, self.submitted.name)["actions"]
		self.assertEqual(manager["edit_state"], "open_month")
		self.assertTrue(manager["edit"])
		self.assertFalse(user["edit"], "a Card User cannot save an open-month card")
