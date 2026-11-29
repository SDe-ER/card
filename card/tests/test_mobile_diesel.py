# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Issue #361: the CARD Mobile per-equipment diesel screen (``card.mobile_diesel``).

Card Manager and System Manager see the standard rate, the deviation and the warning and record a draft fill; a
Card Supervisor and a Card Operator (own machine only) see the fill log and the measured figures without them; no
role receives a price, an amount or a supplier (DEC-20261128-004). Exact key sets are asserted, then a key walk."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from card import diesel_burn
from card import mobile_diesel as md
from card.tests.diesel_price import set_diesel_price
from card.tests.test_controllers import _ensure_masters
from card.tests.test_mobile_home import money_keys_in

BASE_KEYS = set(md.BASE_KEYS)
MANAGER_KEYS = BASE_KEYS | set(md.MANAGER_KEYS)
FILL_KEYS = {"name", "date", "litres", "docstatus", "project"}
FORBIDDEN = {"unit_price", "amount", "supplier", "company_price", "supplier_invoice_no", "purchase_invoice"}


class TestMobileDiesel(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._m = _ensure_masters()

	def setUp(self):
		frappe.set_user("Administrator")
		self.token = frappe.generate_hash(length=6)
		self.company = self._m["company"]
		self.today = frappe.utils.getdate(nowdate())

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	# ---------- builders ----------
	def _user(self, prefix, roles, scope_company=True):
		email = f"dsl-{prefix}-{self.token}@example.com"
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

	def _employee(self, user):
		if not frappe.db.exists("Gender", "Male"):
			frappe.get_doc({"doctype": "Gender", "gender": "Male"}).insert(ignore_permissions=True)
		return frappe.get_doc(
			{
				"doctype": "Employee",
				"first_name": f"Dsl {frappe.generate_hash(length=4)}",
				"gender": "Male",
				"date_of_birth": "1990-01-01",
				"date_of_joining": "2020-01-01",
				"company": self.company,
				"status": "Active",
				"user_id": user,
				"cell_number": "0500000000",
			}
		).insert(ignore_permissions=True)

	def _supplier(self):
		sup = frappe.new_doc("Supplier")
		sup.supplier_name = f"DSL-SUP-{self.token}-{frappe.generate_hash(length=4)}"
		sup.supplier_group = self._m["supplier_group"]
		sup.insert(ignore_permissions=True)
		return sup.name

	def _equipment(self, **values):
		d = frappe.new_doc("Card Equipment")
		d.company = self.company
		d.equipment_type = self._m["etype"]
		d.ownership = "إيجار"
		d.equipment_name = f"DSL-EQ-{self.token}-{frappe.generate_hash(length=4)}"
		d.rate_type = "باليوم"
		d.rate = 750
		d.daily_hours = 10
		d.tank_capacity = 900
		d.expected_consumption = 5
		d.supplier = self._supplier()
		d.update(values)
		d.insert(ignore_permissions=True)
		# the machine is on the demo project (``equipment_project`` reads the stored project without an assignment)
		frappe.db.set_value("Card Equipment", d.name, "current_project", self._m["project"])
		return d

	def _fill(self, equipment, litres, docstatus=1, days_ago=1):
		doc = frappe.new_doc("Project Diesel Fill")
		doc.update(
			{
				"company": self.company,
				"date": add_days(self.today, -days_ago),
				"card_equipment": equipment.name,
				"project": self._m["project"],
				"litres": litres,
				"unit_price": 2,
				"amount": litres * 2,
				"supplier": self._supplier(),
				"docstatus": docstatus,
			}
		)
		doc.name = "TEST-DSL-" + frappe.generate_hash(length=10)
		doc.db_insert()
		return doc.name

	def _hours(self, equipment, hours):
		"""A submitted card day of ``hours`` operating hours on each of the last days (raw rows)."""
		card = frappe.new_doc("Card Monthly Card")
		card.update(
			{
				"equipment": equipment.name,
				"company": self.company,
				"project": self._m["project"],
				"month": f"{self.today.month:02d}",
				"year": self.today.year,
				"docstatus": 1,
			}
		)
		card.name = "TEST-DSL-" + frappe.generate_hash(length=10)
		card.db_insert()
		for idx, days_ago in enumerate(range(1, 4), 1):
			row = frappe.new_doc("Card Monthly Card Day")
			row.update(
				{
					"parent": card.name,
					"parenttype": "Card Monthly Card",
					"parentfield": "days",
					"idx": idx,
					"operation_date": add_days(self.today, -days_ago),
					"day_status": "عمل",
					"working_hours": hours,
					"docstatus": 1,
				}
			)
			row.name = frappe.generate_hash(length=12)
			row.db_insert()

	def _as(self, user, fn, *args, **kwargs):
		frappe.set_user(user)
		try:
			return fn(*args, **kwargs)
		finally:
			frappe.set_user("Administrator")

	def _machine_with_burn(self, litres=33):
		"""A machine at 5 L/h standard with 30 card hours in the window and ``litres`` filled (+10 % at 33)."""
		eq = self._equipment()
		self._hours(eq, 10)
		self._fill(eq, litres)
		return eq

	# ---------- endpoints ----------
	def test_endpoint_methods(self):
		for fn in (md.get_equipment_diesel, md.list_equipment_fills):
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["GET"])
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[md.register_diesel_fill], ["POST"])

	def test_card_user_and_guest_are_refused(self):
		eq = self._equipment()
		for roles in (["Card User"], []):
			user = self._user("deny" + str(len(roles)), roles)
			for fn in (md.get_equipment_diesel, md.list_equipment_fills):
				with self.subTest(roles=roles, fn=fn.__name__), self.assertRaises(frappe.PermissionError):
					self._as(user, fn, eq.name)
		for fn in (md.get_equipment_diesel, md.list_equipment_fills):
			with self.subTest(guest=fn.__name__), self.assertRaises(frappe.PermissionError):
				self._as("Guest", fn, eq.name)

	# ---------- the figures by role ----------
	def test_manager_sees_the_standard_the_deviation_and_the_warning(self):
		eq = self._machine_with_burn(33)
		for roles in (["Card Manager"], ["System Manager"]):
			user = self._user("mgr" + roles[0][:3], roles)
			out = self._as(user, md.get_equipment_diesel, eq.name)
			with self.subTest(roles=roles):
				self.assertEqual(set(out), MANAGER_KEYS)
				self.assertEqual(out["tank_capacity"], 900)
				self.assertEqual(out["measured_litres"], 33)
				self.assertEqual(out["hours"], 30)
				self.assertEqual(out["actual_lph"], 1.1)
				self.assertEqual(out["standard_lph"], 5)
				self.assertTrue(out["can_register"])

	def test_manager_warning_state_follows_the_threshold(self):
		frappe.db.delete("Card Diesel Variance Threshold", {"parent": "Card Settings"})
		frappe.clear_document_cache("Card Settings", "Card Settings")
		user = self._user("mgrwarn", ["Card Manager"])
		high = self._equipment()
		self._hours(high, 10)
		self._fill(high, 165)  # +10 % against 150 expected: the default threshold
		out = self._as(user, md.get_equipment_diesel, high.name)
		self.assertEqual((out["state"], out["deviation_pct"], out["threshold_pct"]), ("warning", 10, 10))
		low = self._equipment()
		self._hours(low, 10)
		self._fill(low, 160)
		self.assertEqual(self._as(user, md.get_equipment_diesel, low.name)["state"], "ok")

	def test_supervisor_gets_no_standard_deviation_or_warning(self):
		eq = self._equipment()
		self._hours(eq, 10)
		self._fill(eq, 300)  # far beyond any threshold
		out = self._as(self._user("sup", ["Card Supervisor"]), md.get_equipment_diesel, eq.name)
		self.assertEqual(set(out), BASE_KEYS)
		self.assertEqual(out["state"], "measured")
		self.assertFalse(out["can_register"])
		self.assertEqual(out["measured_litres"], 300)
		self.assertEqual(out["tank_capacity"], 900)

	def test_not_enough_data_is_shown_to_everyone(self):
		eq = self._equipment()
		for roles, keys in ((["Card Supervisor"], BASE_KEYS), (["Card Manager"], MANAGER_KEYS)):
			out = self._as(self._user("few" + roles[0][5:8], roles), md.get_equipment_diesel, eq.name)
			self.assertEqual((set(out), out["state"]), (keys, "not_enough_data"))

	def test_operator_sees_only_his_own_machine(self):
		mine, other = self._equipment(), self._equipment()
		user = self._user("op", ["Card Operator"])
		employee = self._employee(user)
		frappe.db.set_value("Card Equipment", mine.name, "operator", employee.name)
		self._hours(mine, 10)
		self._fill(mine, 300)
		self._fill(other, 70)
		out = self._as(user, md.get_equipment_diesel, mine.name)
		self.assertEqual(set(out), BASE_KEYS)
		self.assertEqual((out["state"], out["can_register"]), ("measured", False))
		rows = self._as(user, md.list_equipment_fills, mine.name)["rows"]
		self.assertEqual([r["litres"] for r in rows], [300])
		# BOLA: another operator's machine, and a name that does not exist, are refused alike
		for name in (other.name, "NO-SUCH-EQUIPMENT"):
			for fn in (md.get_equipment_diesel, md.list_equipment_fills):
				with self.subTest(name=name, fn=fn.__name__), self.assertRaises(frappe.PermissionError):
					self._as(user, fn, name)

	def test_other_company_machine_is_refused_to_a_company_scoped_reviewer(self):
		eq = self._equipment()
		other = frappe.new_doc("Company")
		other.update(
			{
				"company_name": f"DSL-CO-{self.token}",
				"abbr": "D" + self.token.upper(),
				"default_currency": frappe.db.get_value("Company", self.company, "default_currency"),
				"country": frappe.db.get_value("Company", self.company, "country"),
			}
		)
		other.name = other.company_name
		other.db_insert()
		frappe.db.set_value("Card Equipment", eq.name, "company", other.name)
		for roles in (["Card Supervisor"], ["Card Manager"]):
			user = self._user("co" + roles[0][5:8], roles)
			for fn in (md.get_equipment_diesel, md.list_equipment_fills):
				with self.subTest(roles=roles, fn=fn.__name__), self.assertRaises(frappe.PermissionError):
					self._as(user, fn, eq.name)

	def test_window_and_page_are_checked(self):
		eq = self._equipment()
		user = self._user("win", ["Card Manager"])
		for days in (0, 6, 91):
			with self.subTest(days=days), self.assertRaises(frappe.ValidationError):
				self._as(user, md.get_equipment_diesel, eq.name, days)
		for start, page in ((-1, 20), (0, 0), (0, 51)):
			with self.subTest(start=start, page=page), self.assertRaises(frappe.ValidationError):
				self._as(user, md.list_equipment_fills, eq.name, start, page)

	# ---------- the fill log ----------
	def test_fill_log_by_role_has_the_same_keys_and_no_money(self):
		eq = self._equipment()
		submitted = self._fill(eq, 100, days_ago=3)
		draft = self._fill(eq, 40, docstatus=0, days_ago=1)
		self._fill(eq, 999, docstatus=2, days_ago=2)  # cancelled: left out
		operator = self._user("opl", ["Card Operator"])
		frappe.db.set_value("Card Equipment", eq.name, "operator", self._employee(operator).name)
		for label, user in (
			("manager", self._user("lm", ["Card Manager"])),
			("supervisor", self._user("ls", ["Card Supervisor"])),
			("operator", operator),
		):
			result = self._as(user, md.list_equipment_fills, eq.name)
			with self.subTest(role=label):
				self.assertEqual(set(result), {"rows", "has_more"})
				self.assertEqual([r["name"] for r in result["rows"]], [draft, submitted])
				self.assertEqual([r["docstatus"] for r in result["rows"]], [0, 1])
				self.assertTrue(all(set(r) == FILL_KEYS for r in result["rows"]))
				self.assertFalse(money_keys_in(result))
				self.assertFalse(FORBIDDEN & {k for r in result["rows"] for k in r})

	def test_fill_log_is_paged(self):
		eq = self._equipment()
		for i in range(3):
			self._fill(eq, 10 + i, days_ago=i + 1)
		user = self._user("page", ["Card Supervisor"])
		first = self._as(user, md.list_equipment_fills, eq.name, 0, 2)
		self.assertEqual((len(first["rows"]), first["has_more"]), (2, True))
		second = self._as(user, md.list_equipment_fills, eq.name, 2, 2)
		self.assertEqual((len(second["rows"]), second["has_more"]), (1, False))

	def test_supervisor_has_no_docperm_on_the_fill(self):
		"""The fill log is a mobile-only read: no DocPerm on Project Diesel Fill is added for the role."""
		roles = {p.role for p in frappe.get_meta("Project Diesel Fill").permissions}
		self.assertNotIn("Card Supervisor", roles)
		self.assertNotIn("Card Operator", roles)
		eq = self._equipment()
		self._fill(eq, 10)
		frappe.set_user(self._user("nodoc", ["Card Supervisor"]))
		self.assertFalse(frappe.has_permission("Project Diesel Fill", "read"))

	def test_no_role_gets_a_money_key(self):
		eq = self._machine_with_burn(33)
		for roles in (["Card Manager"], ["Card Supervisor"]):
			out = self._as(self._user("mk" + roles[0][5:8], roles), md.get_equipment_diesel, eq.name)
			with self.subTest(roles=roles):
				self.assertFalse(money_keys_in(out))
				self.assertFalse(FORBIDDEN & set(out))

	# ---------- recording a fill ----------
	def _register_setup(self):
		frappe.db.set_single_value("Card Settings", "diesel_supplier", self._supplier())
		frappe.clear_document_cache("Card Settings", "Card Settings")
		set_diesel_price(self.company, 2)  # a fill takes the company price, and is refused without one
		return self._equipment()

	def test_manager_registers_a_draft_without_money_in_the_answer(self):
		eq = self._register_setup()
		for roles in (["Card Manager"], ["System Manager"]):
			user = self._user("reg" + roles[0][:3], roles)
			out = self._as(user, md.register_diesel_fill, eq.name, 55 if roles[0] == "Card Manager" else 56)
			with self.subTest(roles=roles):
				self.assertEqual(set(out), {"name", "status"})
				self.assertEqual(out["status"], "draft")
				doc = frappe.get_doc("Project Diesel Fill", out["name"])
				self.assertEqual((doc.docstatus, doc.card_equipment, doc.company), (0, eq.name, self.company))
				self.assertEqual(doc.project, self._m["project"])
				self.assertFalse(money_keys_in(out))

	def test_register_creates_no_ledger_or_stock_document(self):
		eq = self._register_setup()
		before = [frappe.db.count(d) for d in ("GL Entry", "Stock Entry", "Purchase Invoice")]
		self._as(self._user("nogl", ["Card Manager"]), md.register_diesel_fill, eq.name, 20)
		self.assertEqual(
			[frappe.db.count(d) for d in ("GL Entry", "Stock Entry", "Purchase Invoice")], before
		)

	def test_register_is_refused_to_supervisor_operator_card_user_and_guest(self):
		eq = self._register_setup()
		count = frappe.db.count("Project Diesel Fill")
		operator = self._user("regop", ["Card Operator"])
		frappe.db.set_value("Card Equipment", eq.name, "operator", self._employee(operator).name)
		users = [
			self._user("regsup", ["Card Supervisor"]),
			operator,
			self._user("reguser", ["Card User"]),
			"Guest",
		]
		for user in users:
			with self.subTest(user=user), self.assertRaises(frappe.PermissionError):
				self._as(user, md.register_diesel_fill, eq.name, 10)
		self.assertEqual(frappe.db.count("Project Diesel Fill"), count)

	def test_register_checks_its_inputs(self):
		eq = self._register_setup()
		user = self._user("regchk", ["Card Manager"])
		tomorrow = str(add_days(self.today, 1))
		for litres, date in ((0, None), (-5, None), (10, tomorrow)):
			with self.subTest(litres=litres, date=date), self.assertRaises(frappe.ValidationError):
				self._as(user, md.register_diesel_fill, eq.name, litres, date)

	def test_register_refuses_without_the_settings_supplier(self):
		eq = self._equipment()
		frappe.db.set_single_value("Card Settings", "diesel_supplier", "")
		frappe.clear_document_cache("Card Settings", "Card Settings")
		with self.assertRaises(frappe.ValidationError):
			self._as(self._user("regsup0", ["Card Manager"]), md.register_diesel_fill, eq.name, 10)

	def test_register_refuses_a_machine_outside_the_scope(self):
		self._register_setup()
		count = frappe.db.count("Project Diesel Fill")
		with self.assertRaises(frappe.PermissionError):
			self._as(
				self._user("regscope", ["Card Manager"]), md.register_diesel_fill, "NO-SUCH-EQUIPMENT", 10
			)
		self.assertEqual(frappe.db.count("Project Diesel Fill"), count)

	def test_a_retry_returns_the_same_draft(self):
		eq = self._register_setup()
		user = self._user("retry", ["Card Manager"])
		first = self._as(user, md.register_diesel_fill, eq.name, 42)
		again = self._as(user, md.register_diesel_fill, eq.name, 42)
		self.assertEqual(first, again)
		other = self._as(user, md.register_diesel_fill, eq.name, 43)
		self.assertNotEqual(first["name"], other["name"])

	def test_a_registered_draft_does_not_count_until_submitted(self):
		eq = self._register_setup()
		self._hours(eq, 10)
		user = self._user("draftcount", ["Card Manager"])
		self._as(user, md.register_diesel_fill, eq.name, 500)
		out = self._as(user, md.get_equipment_diesel, eq.name)
		self.assertEqual(out["measured_litres"], 0)
		self.assertEqual(out["state"], diesel_burn.STATE_NOT_ENOUGH)
