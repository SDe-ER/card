# Copyright (c) 2026, SDCE and contributors
# For license information, please see LICENSE
"""Issue #359 (Owner decision DEC-20261129-003 item 2a): the operator's own monthly cards on CARD Mobile. Hours only,
read only, no amount for any role. The operator has no DocPerm on Card Monthly Card; the two GET methods read with a
fixed field allowlist and an ownership filter. Every payload is checked against an exact key set and a money-word net.

Dates come from today: a card is validated against the current fiscal year, so a fixed year would break one day."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_months, getdate, nowdate

from card import mobile_my_cards as mc
from card.mobile_scope import STANDARD_FIELDS
from card.tests.http_methods import declared_methods
from card.tests.test_controllers import _days, _ensure_masters
from card.tests.test_mobile_home import money_keys_in

# the exact allowlist (the first net); a money key anywhere is the second
CARD_KEYS = {
	"name",
	"equipment",
	"equipment_name",
	"project",
	"year",
	"month",
	"from_date",
	"to_date",
	"shift",
	"docstatus",
	"working_days",
	"total_working_hours",
}
DAY_KEYS = {"operation_date", "day_status", "working_hours", "stopped_hours"}
LIST_KEYS = {"rows", "start", "page_length", "has_more"}


class TestMobileMyCards(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._m = _ensure_masters()

	def setUp(self):
		frappe.set_user("Administrator")
		self.token = frappe.generate_hash(length=6)
		self.company = self._m["company"]
		today = getdate(nowdate())
		self.year, self.month = today.year, today.month
		# the cards record days 1-5 of the current month: the clock stays on the 15th of it, so those days are never
		# in the future (on the 1st-4th, or when the site date is ahead of the runner's, they would be)
		self.enterContext(self.freeze_time(f"{today.year:04d}-{today.month:02d}-15 10:00:00.123456"))
		self.other_month = add_months(today, 1).month  # a month no test card uses
		self.op_user = self._user("op", ["Card Operator"])
		self.op = self._employee(self.op_user, "Own")
		self.other_user = self._user("other", ["Card Operator"])
		self.other = self._employee(self.other_user, "Other")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	# ---------- fixtures ----------
	def _user(self, prefix, roles, company=True):
		email = f"mycards-{prefix}-{self.token}@example.com"
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": prefix,
				"send_welcome_email": 0,
				"roles": [{"role": r} for r in roles],
			}
		).insert(ignore_permissions=True)
		if company:
			self._permit(email, "Company", self.company)
		frappe.clear_cache(user=email)
		return email

	def _permit(self, user, allow, value, **extra):
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": user,
				"allow": allow,
				"for_value": value,
				"apply_to_all_doctypes": 1,
				**extra,
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=user)

	def _employee(self, user, label):
		if not frappe.db.exists("Gender", "Male"):
			frappe.get_doc({"doctype": "Gender", "gender": "Male"}).insert(ignore_permissions=True)
		return frappe.get_doc(
			{
				"doctype": "Employee",
				"first_name": f"{label} {self.token}",
				"gender": "Male",
				"date_of_birth": "1990-01-01",
				"date_of_joining": "2020-01-01",
				"company": self.company,
				"status": "Active",
				"user_id": user,
			}
		).insert(ignore_permissions=True)

	def _equipment(self):
		sup = frappe.new_doc("Supplier")
		sup.supplier_name = f"MYC-SUP-{self.token}-{frappe.generate_hash(length=4)}"
		sup.supplier_group = self._m["supplier_group"]
		sup.insert(ignore_permissions=True)
		d = frappe.new_doc("Card Equipment")
		d.company = self.company
		d.equipment_type = self._m["etype"]
		d.ownership = "إيجار"
		d.equipment_name = f"MYC-EQ-{self.token}-{frappe.generate_hash(length=4)}"
		d.rate_type = "باليوم"
		d.rate = 750
		d.daily_hours = 10
		d.supplier = sup.name
		return d.insert(ignore_permissions=True)

	def _card(self, operator, project=None):
		"""A draft card of the current month and year for ``operator`` (None: no operator)."""
		doc = frappe.new_doc("Card Monthly Card")
		doc.equipment = self._equipment().name
		doc.project = self._m["project"]
		doc.shift = "نهاري"
		doc.month = f"{self.month:02d}"
		doc.year = self.year
		for row in _days([10] * 5, year=self.year, month=self.month):
			doc.append("days", row)
		doc.insert(ignore_permissions=True)
		# the card names its operator (and, for the Project User Permission tests, another project); written directly so
		# the fixture does not depend on the equipment's operator or on project assignments
		values = {"operator": operator, **({"project": project} if project else {})}
		frappe.db.set_value("Card Monthly Card", doc.name, values)
		return doc

	def _project(self, suffix):
		return frappe.get_doc(
			{"doctype": "Project", "project_name": f"MYC-PRJ-{suffix}-{self.token}", "company": self.company}
		).insert(ignore_permissions=True)

	def _as(self, user, fn, *args, **kwargs):
		frappe.set_user(user)
		try:
			return fn(*args, **kwargs)
		finally:
			frappe.set_user("Administrator")

	def _names(self, user, **kwargs):
		return [r["name"] for r in self._as(user, mc.list_my_cards, **kwargs)["rows"]]

	# ---------- own cards ----------
	def test_operator_lists_only_his_own_cards_with_the_exact_keys(self):
		mine = self._card(self.op.name)
		theirs = self._card(self.other.name)
		result = self._as(self.op_user, mc.list_my_cards)
		self.assertEqual(set(result), LIST_KEYS)
		self.assertIn(mine.name, [r["name"] for r in result["rows"]])
		self.assertNotIn(theirs.name, [r["name"] for r in result["rows"]])
		for row in result["rows"]:
			self.assertEqual(set(row), CARD_KEYS)
		self.assertEqual(money_keys_in(result), [])

	def test_card_without_an_operator_is_never_listed(self):
		blank = self._card(None)
		self.assertNotIn(blank.name, self._names(self.op_user))
		self.assertNotIn(blank.name, self._names(self.other_user))

	def test_detail_has_the_exact_keys_and_hours_only(self):
		mine = self._card(self.op.name)
		result = self._as(self.op_user, mc.get_my_card, mine.name)
		self.assertEqual(set(result), {"card", "days"})
		self.assertEqual(set(result["card"]), CARD_KEYS)
		self.assertEqual(len(result["days"]), 5)
		for day in result["days"]:
			self.assertEqual(set(day), DAY_KEYS)
		self.assertEqual(result["card"]["total_working_hours"], 50)
		self.assertEqual(money_keys_in(result), [])

	def test_month_year_and_paging(self):
		first = self._card(self.op.name)
		second = self._card(self.op.name)
		# a card of the previous year: inserted inside the current fiscal year, then moved (the fiscal year window
		# of the card validation refuses a past-year card on a site that has a fiscal year)
		old = self._card(self.op.name)
		frappe.db.set_value("Card Monthly Card", old.name, "year", self.year - 1)
		this_year = self._names(self.op_user)
		self.assertEqual({first.name, second.name} - set(this_year), set())
		self.assertNotIn(old.name, this_year)
		self.assertIn(old.name, self._names(self.op_user, year=self.year - 1))
		# the month filter: this month holds both cards, another month none
		in_month = self._names(self.op_user, month=self.month)
		self.assertEqual({first.name, second.name} - set(in_month), set())
		self.assertEqual(self._names(self.op_user, month=self.other_month), [])
		# paging: two pages of one row each cover both cards once
		page_one = self._as(self.op_user, mc.list_my_cards, month=self.month, page_length=1)
		self.assertEqual((len(page_one["rows"]), page_one["has_more"]), (1, True))
		page_two = self._as(self.op_user, mc.list_my_cards, month=self.month, start=1, page_length=1)
		self.assertEqual(len(page_two["rows"]), 1)
		self.assertNotEqual(page_one["rows"][0]["name"], page_two["rows"][0]["name"])
		for bad in ({"month": 13}, {"page_length": 0}, {"page_length": 51}, {"start": -1}):
			with self.subTest(bad=bad), self.assertRaises(frappe.ValidationError):
				self._as(self.op_user, mc.list_my_cards, **bad)

	# ---------- BOLA, company, roles ----------
	def test_another_operators_card_and_an_unknown_name_are_refused_alike(self):
		theirs = self._card(self.other.name)
		for name in (theirs.name, "EOMC-NOPE-0001", "", "x' or '1'='1"):
			with self.subTest(name=name), self.assertRaises(frappe.PermissionError):
				self._as(self.op_user, mc.get_my_card, name)

	def test_a_card_of_another_company_is_hidden_from_a_user_limited_to_his_company(self):
		mine = self._card(self.op.name)
		other_company = frappe.get_doc(
			{
				"doctype": "Company",
				"company_name": f"MYC Other {self.token}",
				"abbr": f"M{self.token[:4]}".upper(),
				"default_currency": "SAR",
				"country": "Saudi Arabia",
			}
		).insert(ignore_permissions=True)
		frappe.db.set_value("Card Monthly Card", mine.name, "company", other_company.name)
		self.assertNotIn(mine.name, self._names(self.op_user))
		with self.assertRaises(frappe.PermissionError):
			self._as(self.op_user, mc.get_my_card, mine.name)

	def test_no_employee_guest_and_catalog_user_are_refused(self):
		blank = self._card(None)
		no_employee = self._user("noemp", ["Card Operator"])
		catalog = self._user("cat", ["Card User"])
		for user in (no_employee, catalog, "Guest"):
			with self.subTest(user=user):
				with self.assertRaises(frappe.PermissionError):
					self._as(user, mc.list_my_cards)
				with self.assertRaises(frappe.PermissionError):
					self._as(user, mc.get_my_card, blank.name)

	def test_an_employee_who_is_not_active_is_refused(self):
		mine = self._card(self.op.name)
		frappe.db.set_value("Employee", self.op.name, "status", "Left")
		with self.assertRaises(frappe.PermissionError):
			self._as(self.op_user, mc.list_my_cards)
		with self.assertRaises(frappe.PermissionError):
			self._as(self.op_user, mc.get_my_card, mine.name)

	# ---------- Project User Permissions and unhandled User Permissions ----------
	def test_a_project_user_permission_narrows_the_cards(self):
		allowed, hidden = self._project("ok"), self._project("no")
		in_scope = self._card(self.op.name, project=allowed.name)
		out_of_scope = self._card(self.op.name, project=hidden.name)
		no_project = self._card(self.op.name)
		frappe.db.set_value("Card Monthly Card", no_project.name, "project", None)
		self._permit(self.op_user, "Project", allowed.name)
		with patch.object(mc, "strict_user_permissions", return_value=0):
			names = self._names(self.op_user)
			self.assertIn(in_scope.name, names)
			self.assertNotIn(out_of_scope.name, names)
			# not strict: a card without a project passes, as in Frappe's own list filter
			self.assertIn(no_project.name, names)
			with self.assertRaises(frappe.PermissionError):
				self._as(self.op_user, mc.get_my_card, out_of_scope.name)
			self.assertEqual(
				self._as(self.op_user, mc.get_my_card, in_scope.name)["card"]["name"], in_scope.name
			)
		with patch.object(mc, "strict_user_permissions", return_value=1):
			names = self._names(self.op_user)
			self.assertIn(in_scope.name, names)
			self.assertNotIn(no_project.name, names)
			with self.assertRaises(frappe.PermissionError):
				self._as(self.op_user, mc.get_my_card, no_project.name)

	def test_a_user_permission_this_read_does_not_apply_fails_closed(self):
		mine = self._card(self.op.name)
		supplier = frappe.db.get_value("Card Monthly Card", mine.name, "supplier")
		if not supplier:
			supplier = frappe.get_all("Supplier", pluck="name", limit=1)[0]
		self._permit(self.op_user, "Supplier", supplier)
		self.assertEqual(self._as(self.op_user, mc.list_my_cards)["rows"], [])
		with self.assertRaises(frappe.PermissionError):
			self._as(self.op_user, mc.get_my_card, mine.name)

	def test_the_live_meta_guard_fails_closed(self):
		mine = self._card(self.op.name)
		# "amount" is a Currency field at permlevel 1: never allowed into the list
		with patch.object(mc, "CARD_FIELDS", (*mc.CARD_FIELDS, "amount")):
			with self.assertRaises(frappe.PermissionError):
				self._as(self.op_user, mc.list_my_cards)
			with self.assertRaises(frappe.PermissionError):
				self._as(self.op_user, mc.get_my_card, mine.name)
		# a day field that does not exist on the live meta
		with patch.object(mc, "DAY_FIELDS", (*mc.DAY_FIELDS, "no_such_field")):
			with self.assertRaises(frappe.PermissionError):
				self._as(self.op_user, mc.get_my_card, mine.name)

	def test_no_docperm_was_added_for_the_operator(self):
		mine = self._card(self.op.name)
		frappe.set_user(self.op_user)
		try:
			self.assertFalse(frappe.has_permission("Card Monthly Card", "read", doc=mine.name))
			# the DocType stays closed to the operator: no list, no read
			with self.assertRaises(frappe.PermissionError):
				frappe.get_list("Card Monthly Card", fields=["name"])
		finally:
			frappe.set_user("Administrator")

	def test_the_endpoints_allow_get_only_and_never_write(self):
		for fn in (mc.list_my_cards, mc.get_my_card):
			self.assertEqual(declared_methods(fn), ["GET"])
		mine = self._card(self.op.name)
		before = frappe.db.get_value("Card Monthly Card", mine.name, "modified")
		self._as(self.op_user, mc.list_my_cards)
		self._as(self.op_user, mc.get_my_card, mine.name)
		self.assertEqual(frappe.db.get_value("Card Monthly Card", mine.name, "modified"), before)

	def test_allowlist_has_no_money_and_sits_at_level_zero(self):
		for doctype, fields in (
			("Card Monthly Card", mc.CARD_FIELDS),
			("Card Monthly Card Day", mc.DAY_FIELDS),
		):
			meta = frappe.get_meta(doctype)
			for name in fields:
				if name in STANDARD_FIELDS:
					continue
				df = meta.get_field(name)
				self.assertIsNotNone(df, name)
				self.assertEqual(df.permlevel or 0, 0, name)
				self.assertNotEqual(df.fieldtype, "Currency", name)
		self.assertEqual(set(mc.CARD_FIELDS), CARD_KEYS)
		self.assertEqual(set(mc.DAY_FIELDS), DAY_KEYS)
