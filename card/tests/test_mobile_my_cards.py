# Copyright (c) 2026, SDCE and contributors
# For license information, please see LICENSE
"""Issue #359 (Owner decision DEC-20261129-003 item 2a): the operator's own monthly cards on CARD Mobile. Hours only,
read only, no amount for any role. The operator has no DocPerm on Card Monthly Card; the two GET methods read with a
fixed field allowlist and an ownership filter. Every payload is checked against an exact key set and a money-word net."""

import frappe
from frappe.tests import IntegrationTestCase

from card import mobile_my_cards as mc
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
			frappe.get_doc(
				{
					"doctype": "User Permission",
					"user": email,
					"allow": "Company",
					"for_value": self.company,
					"apply_to_all_doctypes": 1,
				}
			).insert(ignore_permissions=True)
		frappe.clear_cache(user=email)
		return email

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

	def _card(self, operator, month="09", year=2026):
		doc = frappe.new_doc("Card Monthly Card")
		doc.equipment = self._equipment().name
		doc.project = self._m["project"]
		doc.shift = "نهاري"
		doc.month = month
		doc.year = year
		for row in _days([10] * 5, year=year, month=int(month)):
			doc.append("days", row)
		doc.insert(ignore_permissions=True)
		# the card names its operator; written directly so the fixture does not depend on the equipment's operator
		frappe.db.set_value("Card Monthly Card", doc.name, "operator", operator)
		return doc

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
		result = self._as(self.op_user, mc.list_my_cards, year=2026)
		self.assertEqual(set(result), LIST_KEYS)
		self.assertIn(mine.name, [r["name"] for r in result["rows"]])
		self.assertNotIn(theirs.name, [r["name"] for r in result["rows"]])
		for row in result["rows"]:
			self.assertEqual(set(row), CARD_KEYS)
		self.assertEqual(money_keys_in(result), [])

	def test_card_without_an_operator_is_never_listed(self):
		blank = self._card(None)
		self.assertNotIn(blank.name, self._names(self.op_user, year=2026))
		self.assertNotIn(blank.name, self._names(self.other_user, year=2026))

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
		sep = self._card(self.op.name, "09")
		nov = self._card(self.op.name, "11")
		# a card of the previous year: inserted inside the current fiscal year, then moved (the fiscal year window
		# of the card validation refuses a past-year card on a site that has a fiscal year)
		old = self._card(self.op.name, "08")
		frappe.db.set_value("Card Monthly Card", old.name, "year", 2025)
		self.assertEqual(self._names(self.op_user, year=2026, month=9).count(sep.name), 1)
		self.assertNotIn(nov.name, self._names(self.op_user, year=2026, month=9))
		self.assertNotIn(old.name, self._names(self.op_user, year=2026))
		self.assertIn(old.name, self._names(self.op_user, year=2025))
		first = self._as(self.op_user, mc.list_my_cards, year=2026, page_length=1)
		self.assertEqual((len(first["rows"]), first["has_more"]), (1, True))
		self.assertEqual(first["rows"][0]["name"], nov.name)  # newest month first
		second = self._as(self.op_user, mc.list_my_cards, year=2026, start=1, page_length=1)
		self.assertEqual(second["rows"][0]["name"], sep.name)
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
		self.assertNotIn(mine.name, self._names(self.op_user, year=2026))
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
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["GET"])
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
				if name in mc.STANDARD_FIELDS:
					continue
				df = meta.get_field(name)
				self.assertIsNotNone(df, name)
				self.assertEqual(df.permlevel or 0, 0, name)
				self.assertNotEqual(df.fieldtype, "Currency", name)
		self.assertEqual(set(mc.CARD_FIELDS), CARD_KEYS)
		self.assertEqual(set(mc.DAY_FIELDS), DAY_KEYS)
