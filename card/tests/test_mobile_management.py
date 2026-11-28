# Copyright (c) 2026, SDCE and contributors
# For license information, please see LICENSE
"""Issue #358: the CARD Mobile management view. Review roles see every machine, project and card of
their permitted companies whoever operates it; operators, Card User and Guest are refused; no role
receives any money, Card Manager and System Manager included (DEC-20261128-004). Counts are exact."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import flt

from card import mobile_management as mm
from card.tests.test_controllers import _days, _ensure_masters
from card.tests.test_mobile_home import money_keys_in

ENDED = "منتهية"

# exact key sets (the first net of the money tests; the money-key helper is the second)
CARD_KEYS = {
	"name",
	"equipment",
	"equipment_name",
	"project",
	"docstatus",
	"working_days",
	"total_working_hours",
	"company",
}
FLEET_KEYS = {"name", "equipment_name", "status", "operator_name", "plate_no", "current_project"}
PROJECT_KEYS = {"project", "equipment", "cards", "hours"}


class TestMobileManagement(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._m = _ensure_masters()

	def setUp(self):
		frappe.set_user("Administrator")
		self.token = frappe.generate_hash(length=6)
		self.company = self._m["company"]

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _user(self, prefix, roles, scope_company=True):
		email = f"mgmt-{prefix}-{self.token}@example.com"
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": prefix,
				"send_welcome_email": 0,
				"roles": [{"role": r} for r in roles],
			}
		).insert(ignore_permissions=True)
		if scope_company:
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

	def _as(self, user, fn, *args, **kwargs):
		frappe.set_user(user)
		try:
			return fn(*args, **kwargs)
		finally:
			frappe.set_user("Administrator")

	def _rows(self, user, fn, *args, **kwargs):
		return self._as(user, fn, *args, **kwargs)["rows"]

	def _supplier(self):
		sup = frappe.new_doc("Supplier")
		sup.supplier_name = f"MGMT-SUP-{self.token}-{frappe.generate_hash(length=4)}"
		sup.supplier_group = self._m["supplier_group"]
		sup.insert(ignore_permissions=True)
		return sup.name

	def _equipment(self, **values):
		d = frappe.new_doc("Card Equipment")
		d.company = self.company
		d.equipment_type = self._m["etype"]
		d.ownership = "إيجار"
		d.equipment_name = f"MGMT-EQ-{self.token}-{frappe.generate_hash(length=4)}"
		d.rate_type = "باليوم"
		d.rate = 750
		d.daily_hours = 10
		d.supplier = self._supplier()
		d.update(values)
		return d.insert(ignore_permissions=True)

	def _card(self, equipment, month="09"):
		doc = frappe.new_doc("Card Monthly Card")
		doc.equipment = equipment.name
		doc.project = self._m["project"]
		doc.shift = "نهاري"
		doc.month = month
		doc.year = 2026
		for row in _days([10] * 5):
			doc.append("days", row)
		doc.insert(ignore_permissions=True)
		return doc

	# ---------- role gate ----------
	def test_operator_card_user_and_guest_are_refused(self):
		for index, roles in enumerate((["Card Operator"], ["Card User"], [])):
			user = self._user(f"deny{index}", roles)
			for fn in (
				mm.get_management_context,
				mm.list_all_equipment,
				mm.list_monthly_cards,
				mm.list_projects,
			):
				with self.subTest(roles=roles, fn=fn.__name__), self.assertRaises(frappe.PermissionError):
					self._as(user, fn)
		for fn in (mm.get_management_context, mm.list_all_equipment, mm.list_monthly_cards, mm.list_projects):
			with self.subTest(guest=fn.__name__), self.assertRaises(frappe.PermissionError):
				self._as("Guest", fn)

	def test_endpoint_methods(self):
		for fn in (mm.get_management_context, mm.list_all_equipment, mm.list_monthly_cards, mm.list_projects):
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["GET"])

	# ---------- fleet ----------
	def test_supervisor_sees_every_machine_whoever_operates_it(self):
		before = frappe.db.count("Card Equipment", {"company": self.company, "status": ["!=", ENDED]})
		self._equipment()
		self._equipment(status=ENDED)  # ended machines are never listed
		user = self._user("sup", ["Card Supervisor"])
		rows = self._rows(user, mm.list_all_equipment)
		self.assertEqual(len(rows), before + 1)
		self.assertTrue(all(set(r) >= {"name", "equipment_name", "status"} for r in rows))
		# ownership is permlevel 1, which a Card Supervisor does not read
		self.assertFalse(any("ownership" in r for r in rows))
		self.assertFalse(any("rate" in r or "net_amount" in r for r in rows))

	def test_fleet_filters_for_a_user_who_reads_ownership(self):
		rented = self._equipment()
		user = self._user("filter", ["Card Manager"])
		options = self._as(user, mm.get_management_context)["ownership"]
		self.assertIn(rented.ownership, options)
		rows = self._rows(user, mm.list_all_equipment, ownership=rented.ownership)
		self.assertIn(rented.name, [r.name for r in rows])
		self.assertTrue(all("ownership" in r for r in rows))
		for other in (o for o in options if o != rented.ownership):
			rows = self._rows(user, mm.list_all_equipment, ownership=other)
			self.assertNotIn(rented.name, [r.name for r in rows])
		with self.assertRaises(frappe.ValidationError):
			self._rows(user, mm.list_all_equipment, ownership="x' or '1'='1")
		with self.assertRaises(frappe.ValidationError):
			self._rows(user, mm.list_all_equipment, status=ENDED)

	def test_supervisor_cannot_filter_by_or_be_offered_ownership(self):
		# F1: ownership is permlevel 1; Card Supervisor reads level 0 only
		rented = self._equipment()
		user = self._user("noterms", ["Card Supervisor"])
		self.assertEqual(self._as(user, mm.get_management_context)["ownership"], [])
		with self.assertRaises(frappe.PermissionError):
			self._rows(user, mm.list_all_equipment, ownership=rented.ownership)

	def test_a_shared_card_outside_the_project_scope_is_not_counted_for_a_supervisor(self):
		# DEC-20261128-003: the supervisor reads cards through the mobile grant, never through a share
		card = self._card(self._equipment())
		user = self._user("shared", ["Card Supervisor"])
		other = frappe.get_doc(
			{"doctype": "Project", "project_name": f"MGMT-PRJ-{self.token}", "company": self.company}
		).insert(ignore_permissions=True)
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": user,
				"allow": "Project",
				"for_value": other.name,
				"apply_to_all_doctypes": 1,
			}
		).insert(ignore_permissions=True)
		frappe.share.add("Card Monthly Card", card.name, user, read=1)
		frappe.clear_cache(user=user)
		self.assertNotIn(card.name, [r.name for r in self._rows(user, mm.list_monthly_cards, 2026, 9)])
		for row in self._as(user, mm.list_projects, 2026, 9):
			if row["project"] == self._m["project"]:
				self.assertEqual((row["cards"], row["hours"]), (0, 0.0))

	def test_supervisor_grant_is_read_only_and_mobile_only(self):
		# no DocPerm was added: Desk and the REST resource still refuse the supervisor
		card = self._card(self._equipment())
		user = self._user("nodesk", ["Card Supervisor"])
		frappe.set_user(user)
		try:
			self.assertFalse(frappe.has_permission("Card Monthly Card", "read", doc=card.name))
			self.assertFalse(frappe.has_permission("Card Monthly Card", "write", doc=card.name))
			self.assertFalse(frappe.has_permission("Card Monthly Card", "create"))
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(mm.list_monthly_cards.__name__, "list_monthly_cards")
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[mm.list_monthly_cards], ["GET"])

	def test_the_grant_allowlist_has_no_money_and_only_permlevel_0_fields(self):
		from card.field_privacy import CARD_MONEY_FIELDS
		from card.mobile_scope import MOBILE_ROLE_GRANTS

		allowed = MOBILE_ROLE_GRANTS["Card Monthly Card"]["fields"]
		self.assertFalse(allowed & set(CARD_MONEY_FIELDS))
		meta = frappe.get_meta("Card Monthly Card")
		for name in allowed - {"name", "docstatus"}:
			self.assertEqual(meta.get_field(name).permlevel or 0, 0, name)

	def test_a_site_property_setter_raising_a_permlevel_makes_the_grant_fail_closed(self):
		# A1: the allowlist is checked against the live meta on every call
		from card.mobile_scope import scoped_rows

		self._card(self._equipment())
		user = self._user("meta", ["Card Supervisor"])
		self.assertTrue(self._rows(user, mm.list_monthly_cards, 2026, 9))
		self.addCleanup(frappe.clear_cache, doctype="Card Monthly Card")  # runs after the tearDown rollback
		frappe.make_property_setter(
			{
				"doctype": "Card Monthly Card",
				"fieldname": "total_working_hours",
				"property": "permlevel",
				"value": "1",
				"property_type": "Int",
			}
		)
		frappe.clear_cache(doctype="Card Monthly Card")
		frappe.set_user(user)
		try:
			with self.assertRaises(frappe.PermissionError):
				scoped_rows("Card Monthly Card", ["name"], project_field="project")
		finally:
			frappe.set_user("Administrator")

	def test_supervisor_has_no_desk_read_and_no_list(self):
		# A2: no DocPerm was added; the document-less check and the standard list refuse him
		self._card(self._equipment())
		user = self._user("nolist", ["Card Supervisor"])
		frappe.set_user(user)
		try:
			self.assertFalse(frappe.has_permission("Card Monthly Card", "read"))
			with self.assertRaises(frappe.PermissionError):
				frappe.get_list("Card Monthly Card", fields=["name"])
		finally:
			frappe.set_user("Administrator")

	def test_supervisor_grant_fails_closed_on_another_user_permission(self):
		# A3: a Supplier User Permission is not applied by card.mobile_scope, so the grant returns nothing
		self._card(self._equipment())
		user = self._user("grantup", ["Card Supervisor"])
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": user,
				"allow": "Supplier",
				"for_value": self._supplier(),
				"apply_to_all_doctypes": 1,
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=user)
		self.assertEqual(self._rows(user, mm.list_monthly_cards, 2026, 9), [])
		for row in self._as(user, mm.list_projects, 2026, 9):
			self.assertEqual((row["cards"], row["hours"]), (0, 0.0))

	def test_the_home_has_no_money_for_a_supervisor(self):
		from card.mobile import get_home_context

		user = self._user("homemoney", ["Card Supervisor"])
		self.assertEqual(money_keys_in(self._as(user, get_home_context)), [])

	def test_supervisor_grant_refuses_any_field_outside_the_allowlist(self):
		from card.mobile_scope import scoped_rows

		self._card(self._equipment())
		user = self._user("fields", ["Card Supervisor"])
		for fields, filters, *order in (
			(["name", "net_amount"], None),
			(["name", "customer_net_amount"], None),
			(["name", "rate"], None),
			(["name"], {"net_amount": [">", 0]}),
			(["name"], [["net_amount", ">", 0]]),
			(["name"], None, "net_amount desc"),
			(["name"], None, "`customer_net_amount` asc, name"),
		):
			with self.subTest(fields=fields, filters=filters):
				frappe.set_user(user)
				try:
					with self.assertRaises(frappe.PermissionError):
						scoped_rows(
							"Card Monthly Card",
							fields,
							filters,
							project_field="project",
							order_by=order[0] if order else None,
						)
				finally:
					frappe.set_user("Administrator")

	def test_another_user_permission_fails_closed(self):
		# F3: a Supplier User Permission is not applied by card.mobile_scope, so nothing is returned
		card = self._card(self._equipment())
		card.submit()
		user = self._user("supplierperm", ["Card Manager"])
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": user,
				"allow": "Supplier",
				"for_value": self._supplier(),
				"apply_to_all_doctypes": 1,
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=user)
		self.assertEqual(self._rows(user, mm.list_all_equipment), [])
		self.assertEqual(self._rows(user, mm.list_monthly_cards, 2026, 9), [])
		self.assertEqual(self._as(user, mm.list_projects, 2026, 9), [])

	def test_company_restricted_reviewer_sees_no_other_company(self):
		self._card(self._equipment())
		other = frappe.get_doc(
			{
				"doctype": "Company",
				"company_name": f"Other {self.token}",
				"abbr": f"O{self.token[:3]}".upper(),
				"default_currency": "SAR",
				"country": "Saudi Arabia",
			}
		).insert(ignore_permissions=True)
		user = self._user("other", ["Card Supervisor"], scope_company=False)
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": user,
				"allow": "Company",
				"for_value": other.name,
				"apply_to_all_doctypes": 1,
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=user)
		self.assertEqual(self._rows(user, mm.list_all_equipment), [])
		self.assertEqual(self._rows(user, mm.list_monthly_cards, 2026, 9), [])

	def test_fleet_follows_the_project_user_permission(self):
		project = self._m["project"]
		expected = sum(
			1
			for row in frappe.get_all(
				"Card Equipment",
				filters={"company": self.company, "status": ["!=", ENDED]},
				fields=["current_project"],
			)
			if not row.current_project or row.current_project == project
		)
		self._equipment(current_project=project)
		user = self._user("projperm", ["Card Supervisor"])
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": user,
				"allow": "Project",
				"for_value": project,
				"apply_to_all_doctypes": 1,
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=user)
		self.assertEqual(len(self._rows(user, mm.list_all_equipment)), expected + 1)

	# ---------- cards ----------
	def test_cards_have_no_money_for_any_role(self):
		card = self._card(self._equipment())
		expected = frappe.db.count(
			"Card Monthly Card", {"company": self.company, "docstatus": ["<", 2], "year": 2026, "month": "09"}
		)
		for prefix, role in (
			("csup", "Card Supervisor"),
			("cmgr", "Card Manager"),
			("csys", "System Manager"),
		):
			user = self._user(prefix, [role])
			rows = self._rows(user, mm.list_monthly_cards, 2026, 9)
			self.assertEqual(len(rows), expected, role)
			self.assertIn(card.name, [r.name for r in rows], role)
			self.assertEqual(money_keys_in(rows), [], role)
			self.assertTrue(rows, role)
			for r in rows:
				self.assertEqual(set(r), CARD_KEYS, role)
		# DEC-20261128-003: the supervisor still reads only the allowlisted fields
		from card.mobile_scope import MOBILE_ROLE_GRANTS

		allowed = MOBILE_ROLE_GRANTS["Card Monthly Card"]["fields"]
		sup = self._user("csup2", ["Card Supervisor"])
		for r in self._rows(sup, mm.list_monthly_cards, 2026, 9):
			self.assertLessEqual(set(r), allowed)

	def test_a_missing_select_field_gives_no_options(self):
		self.assertEqual(mm._select_options("Card Equipment", "no_such_field_" + self.token), [])
		self.assertTrue(mm._select_options("Card Equipment", "status"))

	def test_lists_say_when_the_row_cap_cut_them(self):
		from unittest.mock import patch

		card = self._card(self._equipment())
		self._equipment()
		user = self._user("cap", ["Card Manager"])
		fleet = self._as(user, mm.list_all_equipment)
		cards = self._as(user, mm.list_monthly_cards, 2026, 9)
		for answer in (fleet, cards):
			self.assertEqual(set(answer), {"rows", "truncated"})
			self.assertIs(answer["truncated"], False)
		self.assertIn(card.name, [r.name for r in cards["rows"]])
		with patch.object(mm, "MAX_ROWS", 1):
			fleet = self._as(user, mm.list_all_equipment)
			self.assertEqual(len(fleet["rows"]), 1)
			self.assertIs(fleet["truncated"], True)
		with patch.object(mm, "MAX_ROWS", len(cards["rows"])):
			again = self._as(user, mm.list_monthly_cards, 2026, 9)
			self.assertEqual(len(again["rows"]), len(cards["rows"]))
			self.assertIs(again["truncated"], False)
		with patch.object(mm, "MAX_ROWS", len(cards["rows"]) - 1):
			again = self._as(user, mm.list_monthly_cards, 2026, 9)
			self.assertEqual(len(again["rows"]), len(cards["rows"]) - 1)
			self.assertIs(again["truncated"], True)

	def test_period_is_validated(self):
		manager = self._user("period", ["Card Manager"])
		for year, month in ((2026, 13), (2026, -1), (1999, 5), (2026, 0)):
			with self.subTest(year=year, month=month), self.assertRaises(frappe.ValidationError):
				self._rows(manager, mm.list_monthly_cards, year, month)

	# ---------- projects ----------
	def test_every_management_endpoint_returns_no_money_for_any_role(self):
		card = self._card(self._equipment())
		card.submit()
		for prefix, role in (
			("nmgr", "Card Manager"),
			("nsys", "System Manager"),
			("nsup", "Card Supervisor"),
		):
			user = self._user(prefix, [role])
			self._equipment()
			payloads = {
				"context": self._as(user, mm.get_management_context),
				"fleet": self._rows(user, mm.list_all_equipment),
				"cards": self._rows(user, mm.list_monthly_cards, 2026, 9),
				"projects": self._as(user, mm.list_projects, 2026, 9),
			}
			for name, payload in payloads.items():
				self.assertTrue(payload, f"{role} {name} is empty: the check would prove nothing")
				self.assertEqual(money_keys_in(payload), [], f"{role} {name}")
			terms = {"ownership"} if role != "Card Supervisor" else set()
			for row in payloads["fleet"]:
				self.assertEqual(set(row), FLEET_KEYS | terms, role)
			for row in payloads["cards"]:
				self.assertEqual(set(row), CARD_KEYS, role)
			self.assertNotIn("money", payloads["context"], role)
			self.assertTrue(payloads["context"]["cards"], role)
			for row in payloads["projects"]:
				self.assertEqual(set(row), PROJECT_KEYS, role)
				self.assertEqual(row["hours"], flt(row["hours"], 2), role)
		self.assertFalse(hasattr(mm, "sees_money"))

	def test_project_counts_follow_the_scope(self):
		sup = self._user("psup", ["Card Supervisor"])
		self._card(self._equipment())
		supervisor_rows = {r["project"]: r for r in self._as(sup, mm.list_projects, 2026, 9)}
		self.assertEqual(
			supervisor_rows[self._m["project"]]["cards"],
			frappe.db.count(
				"Card Monthly Card",
				{
					"company": self.company,
					"project": self._m["project"],
					"docstatus": ["<", 2],
					"year": 2026,
					"month": "09",
				},
			),
		)
