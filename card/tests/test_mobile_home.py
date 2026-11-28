# Copyright (c) 2026, SDCE and contributors
# For license information, please see LICENSE
"""Issue #357: the CARD Mobile profile and the role-based home. Operators get no KPI values,
review roles get operational counts, and nobody gets money: no revenue, cost or amount reaches the
mobile home for any role (Owner decision DEC-20261128-004). The server decides, never the client."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

import card
from card import mobile
from card.tests.test_controllers import _days, _ensure_masters

ENDED = "منتهية"
MONEY_KEYS = (
	"financial",
	"revenue",
	"cost",
	"amount",
	"net_amount",
	"customer_net_amount",
	"result",
	"profit",
	"rate",
	"total",
	"price",
	"outstanding",
	"grand",
	"paid",
)
# the second net of the money tests (the first is an exact key allowlist per payload): hours are not money
EXEMPT_KEYS = ("total_working_hours",)


def money_keys_in(value, path=""):
	"""Every key anywhere in a nested payload that names money (substring match, case-insensitive)."""
	found = []
	if isinstance(value, dict):
		for key, item in value.items():
			here = f"{path}.{key}" if path else str(key)
			if str(key) not in EXEMPT_KEYS and any(word in str(key).lower() for word in MONEY_KEYS):
				found.append(here)
			found += money_keys_in(item, here)
	elif isinstance(value, list | tuple):
		for index, item in enumerate(value):
			found += money_keys_in(item, f"{path}[{index}]")
	return found


class TestMobileHome(IntegrationTestCase):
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

	def _user(self, prefix, roles, language=None):
		email = f"home-{prefix}-{self.token}@example.com"
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": prefix,
				"send_welcome_email": 0,
				"language": language,
				"roles": [{"role": r} for r in roles],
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
				"first_name": f"Home {self.token}",
				"gender": "Male",
				"date_of_birth": "1990-01-01",
				"date_of_joining": "2020-01-01",
				"company": self.company,
				"status": "Active",
				"user_id": user,
				"cell_number": "0500000000",
			}
		).insert(ignore_permissions=True)

	def _as(self, user, fn, *args, **kwargs):
		frappe.set_user(user)
		try:
			return fn(*args, **kwargs)
		finally:
			frappe.set_user("Administrator")

	def _supplier(self):
		sup = frappe.new_doc("Supplier")
		sup.supplier_name = f"HOME-SUP-{self.token}-{frappe.generate_hash(length=4)}"
		sup.supplier_group = self._m["supplier_group"]
		sup.insert(ignore_permissions=True)
		return sup.name

	def _equipment(self):
		d = frappe.new_doc("Card Equipment")
		d.company = self.company
		d.equipment_type = self._m["etype"]
		d.ownership = "إيجار"
		d.equipment_name = f"HOME-EQ-{self.token}-{frappe.generate_hash(length=4)}"
		d.rate_type = "باليوم"
		d.rate = 750
		d.daily_hours = 10
		d.supplier = self._supplier()
		d.insert(ignore_permissions=True)
		return d

	def _submitted_card(self, equipment):
		doc = frappe.new_doc("Card Monthly Card")
		doc.equipment = equipment.name
		doc.project = self._m["project"]
		doc.shift = "نهاري"
		doc.month = "09"
		doc.year = 2026
		for row in _days([10] * 5):
			doc.append("days", row)
		doc.insert(ignore_permissions=True)
		doc.submit()
		return doc

	def _home(self, user):
		return self._as(user, mobile.get_home_context)

	# ---------- endpoints are GET for reads and POST for the one write ----------
	def test_endpoint_methods(self):
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[mobile.get_profile], ["GET"])
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[mobile.get_home_context], ["GET"])
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[mobile.set_language], ["POST"])

	# ---------- operator ----------
	def test_operator_gets_no_kpis_and_no_money(self):
		user = self._user("op", ["Card Operator"])
		self._employee(user)
		home = self._home(user)
		self.assertFalse(home["reviewer"])
		self.assertFalse(home["manager"])
		self.assertIsNone(home["kpis"])
		self.assertEqual(money_keys_in(home), [])

	# ---------- supervisor ----------
	def test_supervisor_gets_operational_kpis_only(self):
		self._equipment()
		user = self._user("sup", ["Card Supervisor"])
		self._employee(user)
		home = self._home(user)
		self.assertTrue(home["reviewer"])
		self.assertFalse(home["manager"])
		self.assertEqual(money_keys_in(home), [])
		kpis = home["kpis"]
		self.assertEqual(set(kpis["equipment"]), {"active", "stopped", "maintenance"})
		self.assertGreaterEqual(kpis["equipment"]["active"], 1)
		self.assertIn("documents_expiring", kpis["alerts"])

	# ---------- manager ----------
	def test_manager_and_system_manager_get_no_money_anywhere_in_the_home(self):
		# DEC-20261128-004: the money is not computed, so not even a Card Manager or System Manager
		# receives it, and a submitted card with amounts changes nothing in the payload.
		self._submitted_card(self._equipment())
		for prefix, role in (("mgr", "Card Manager"), ("sys", "System Manager")):
			user = self._user(prefix, [role])
			self._employee(user)
			with patch("card.mobile.nowdate", return_value="2026-09-15"):
				home = self._home(user)
			self.assertTrue(home["manager"], role)
			self.assertIsNotNone(home["kpis"], role)
			self.assertEqual(set(home), {"reviewer", "manager", "kpis"}, role)
			self.assertEqual(money_keys_in(home), [], role)

	def test_the_money_helper_is_gone(self):
		self.assertFalse(hasattr(mobile, "financial_kpis"))

	def test_money_key_helper_finds_nested_money(self):
		self.assertEqual(money_keys_in({"a": [{"b": {"net_amount": 1}}]}), ["a[0].b.net_amount"])
		for key in ("rate", "grand_total", "price_list_rate", "outstanding", "paid_amount"):
			self.assertEqual(money_keys_in({key: 1}), [key])
		self.assertEqual(money_keys_in({"total_working_hours": 5, "working_days": 3}), [])

	def test_kpis_follow_the_company_scope_of_the_user(self):
		self._submitted_card(self._equipment())
		user = self._user("scoped", ["Card Manager"])
		other = frappe.get_doc(
			{
				"doctype": "Company",
				"company_name": f"Other {self.token}",
				"abbr": f"O{self.token[:3]}".upper(),
				"default_currency": "SAR",
				"country": "Saudi Arabia",
			}
		).insert(ignore_permissions=True)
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
		with patch("card.mobile.nowdate", return_value="2026-09-15"):
			home = self._home(user)
		self.assertEqual(home["kpis"]["equipment"]["active"], 0)
		self.assertEqual(home["kpis"]["fleet_by_project"], [])

	def _permission(self, user, allow, value, applicable_for=None):
		# ERPNext already creates the Employee permission with the Employee
		if frappe.db.exists("User Permission", {"user": user, "allow": allow, "for_value": value}):
			return
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": user,
				"allow": allow,
				"for_value": value,
				"apply_to_all_doctypes": 0 if applicable_for else 1,
				"applicable_for": applicable_for,
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=user)

	def test_fleet_counts_ignore_the_employee_user_permission(self):
		# N2: ERPNext gives a user a User Permission on his own Employee; through the `operator` link
		# a plain list would hide every machine operated by someone else and undercount the fleet.
		before = frappe.db.count("Card Equipment", {"company": self.company, "status": ["!=", ENDED]})
		user = self._user("emp-perm", ["Card Supervisor"])
		mine = self._employee(user)
		other = frappe.get_doc(
			{
				"doctype": "Employee",
				"first_name": f"Other {self.token}",
				"gender": "Male",
				"date_of_birth": "1990-01-01",
				"date_of_joining": "2020-01-01",
				"company": self.company,
				"status": "Active",
			}
		).insert(ignore_permissions=True)
		for operator in (other.name, other.name, mine.name, None):
			doc = self._equipment()
			doc.operator = operator
			doc.save(ignore_permissions=True)
		self._permission(user, "Employee", mine.name)
		self._permission(user, "Company", self.company)
		kpis = self._home(user)["kpis"]
		self.assertEqual(kpis["equipment"]["active"], before + 4)

	def test_fleet_counts_follow_the_project_user_permission(self):
		project = self._m["project"]
		in_scope = sum(
			1
			for row in frappe.get_all(
				"Card Equipment",
				filters={"company": self.company, "status": ["!=", ENDED]},
				fields=["current_project"],
			)
			if not row.current_project or row.current_project == project
		)
		doc = self._equipment()
		doc.current_project = project
		doc.save(ignore_permissions=True)
		user = self._user("proj-perm", ["Card Supervisor"])
		self._permission(user, "Company", self.company)
		self._permission(user, "Project", project)
		kpis = self._home(user)["kpis"]
		self.assertEqual(kpis["equipment"]["active"], in_scope + 1)

	def test_strict_user_permissions_hide_rows_without_a_project(self):
		# code review of #378: an empty project passes only when strict user permissions are off (as get_list)
		project = self._m["project"]
		doc = self._equipment()
		doc.current_project = project
		doc.save(ignore_permissions=True)
		self._equipment()  # no current_project
		user = self._user("proj-strict", ["Card Supervisor"])
		self._permission(user, "Company", self.company)
		self._permission(user, "Project", project)
		with patch("card.mobile_scope.strict_user_permissions", return_value=1):
			strict = self._home(user)["kpis"]["equipment"]["active"]
		with patch("card.mobile_scope.strict_user_permissions", return_value=0):
			lenient = self._home(user)["kpis"]["equipment"]["active"]
		in_project = frappe.db.count(
			"Card Equipment",
			{"company": self.company, "status": ["!=", ENDED], "current_project": project},
		)
		self.assertEqual(strict, in_project)
		self.assertGreater(lenient, strict)

	def test_a_user_permission_this_scope_does_not_apply_empties_the_kpis(self):
		# F3: a Supplier User Permission is not applied by card.mobile_scope, so the reads fail closed
		self._submitted_card(self._equipment())
		user = self._user("supplier-perm", ["Card Manager"])
		self._permission(user, "Company", self.company)
		self._permission(user, "Supplier", self._supplier())
		with patch("card.mobile.nowdate", return_value="2026-09-15"):
			home = self._home(user)
		self.assertEqual(home["kpis"]["equipment"], {"active": 0, "stopped": 0, "maintenance": 0})
		self.assertEqual(home["kpis"]["fleet_by_project"], [])

	def _manager_with(self, prefix, allow, value, applicable_for=None):
		self._submitted_card(self._equipment())
		user = self._user(prefix, ["Card Manager"])
		self._permission(user, "Company", self.company)
		self._permission(user, allow, value, applicable_for)
		with patch("card.mobile.nowdate", return_value="2026-09-15"):
			return self._home(user)

	def test_user_permission_applicable_for_the_doctype_empties_the_read(self):
		home = self._manager_with("af-eq", "Supplier", self._supplier(), "Card Equipment")
		self.assertEqual(home["kpis"]["equipment"], {"active": 0, "stopped": 0, "maintenance": 0})

	def test_user_permission_applicable_for_another_doctype_does_not_empty_the_read(self):
		home = self._manager_with("af-other", "Supplier", self._supplier(), "Sales Invoice")
		self.assertGreaterEqual(home["kpis"]["equipment"]["active"], 1)

	# ---------- review queue counts (code-review fixes on #373) ----------
	def test_requests_to_review_counts_submitted_requests_only(self):
		with patch("card.mobile.scoped_count", return_value=0) as count:
			mobile.operational_kpis()
		calls = [c for c in count.call_args_list if c.args[0] == "Equipment Needs Request"]
		self.assertEqual(len(calls), 1)
		self.assertEqual(calls[0].args[1]["docstatus"], 1)
		self.assertEqual(calls[0].args[1]["review_status"], ["in", ["Pending", "In review"]])

	def _log_counts(self, roles, verifying):
		user = self._user("logq-" + "-".join(r.lower().replace(" ", "-") for r in roles), roles)
		seen = []

		def fake_count(doctype, filters=None, **kw):
			if doctype == "Card Daily Log":
				seen.append(
					(filters["approval_status"], kw.get("only_companies"), kw.get("except_companies"))
				)
			return 1

		with (
			patch("card.mobile.scoped_count", side_effect=fake_count),
			patch("card.mobile.verifying_companies", return_value=verifying),
		):
			total = self._as(user, mobile.daily_logs_to_act_on)
		return total, seen

	def test_supervisor_counts_pending_logs_of_verifying_companies_only(self):
		total, seen = self._log_counts(["Card Supervisor"], ["C1"])
		self.assertEqual(seen, [("Pending", ["C1"], None)])
		self.assertEqual(total, 1)

	def test_manager_counts_verified_in_verifying_and_pending_elsewhere(self):
		for role in ("Card Manager", "System Manager"):
			total, seen = self._log_counts([role], ["C1"])
			self.assertEqual(
				seen, [("Verified by supervisor", ["C1"], None), ("Pending", None, ["C1"])], role
			)
			self.assertEqual(total, 2, role)

	def test_user_with_both_roles_gets_the_union(self):
		total, seen = self._log_counts(["Card Supervisor", "Card Manager"], ["C1"])
		self.assertEqual(len(seen), 3)
		self.assertEqual(total, 3)

	def test_scoped_count_equals_scoped_rows(self):
		from card.mobile_scope import scoped_count, scoped_rows

		self._equipment()
		user = self._user("cnt", ["Card Supervisor"])
		self._permission(user, "Company", self.company)
		filters = {"status": ["!=", ENDED]}

		def both():
			return (
				len(scoped_rows("Card Equipment", ["name"], filters, project_field="current_project")),
				scoped_count("Card Equipment", filters, project_field="current_project"),
			)

		rows, counted = self._as(user, both)
		self.assertGreaterEqual(counted, 1)
		self.assertEqual(rows, counted)

	def test_user_permission_on_the_doctype_itself_empties_the_read(self):
		equipment = self._equipment()
		home = self._manager_with("af-self", "Card Equipment", equipment.name)
		self.assertEqual(home["kpis"]["equipment"], {"active": 0, "stopped": 0, "maintenance": 0})

	def test_scoped_rows_needs_a_project_field(self):
		import inspect

		from card.mobile_scope import scoped_rows

		parameter = inspect.signature(scoped_rows).parameters["project_field"]
		self.assertIs(parameter.default, inspect.Parameter.empty)

	def test_a_role_that_reads_only_its_own_documents_does_not_pass(self):
		from unittest.mock import patch as mock_patch

		from card import mobile_scope

		with mock_patch.object(mobile_scope, "role_reads", return_value=False) as reads:
			self.assertFalse(mobile_scope.can_read("Card Equipment"))
			self.assertEqual(
				mobile_scope.scoped_rows("Card Equipment", ["name"], project_field="current_project"), []
			)
		reads.assert_called_with("Card Equipment")

	# ---------- access ----------
	def test_users_without_a_card_role_are_refused(self):
		outsider = self._user("out", [])
		self._employee(outsider)
		for fn in (mobile.get_home_context, mobile.get_profile):
			with self.assertRaises(frappe.PermissionError):
				self._as(outsider, fn)

	def test_catalog_only_user_gets_no_kpis(self):
		user = self._user("viewer", ["Card User"])
		home = self._home(user)
		self.assertFalse(home["reviewer"])
		self.assertIsNone(home["kpis"])
		self.assertEqual(money_keys_in(home), [])

	# ---------- profile ----------
	def test_profile_shows_live_data_and_only_held_roles(self):
		user = self._user("prof", ["Card Operator", "Card Supervisor"])
		employee = self._employee(user)
		profile = self._as(user, mobile.get_profile)
		self.assertEqual(profile["employee"]["name"], employee.name)
		self.assertEqual(profile["company"], self.company)
		self.assertEqual(profile["phone"], "0500000000")
		self.assertEqual(profile["roles"], ["Card Operator", "Card Supervisor"])
		self.assertEqual(profile["card_version"], card.__version__)
		self.assertNotIn("currency", profile)  # Owner 2026-11-29: no currency on the mobile profile

	def test_profile_belongs_to_the_caller_only(self):
		a = self._user("pa", ["Card Operator"])
		b = self._user("pb", ["Card Operator"])
		self._employee(a)
		profile = self._as(b, mobile.get_profile)
		self.assertIsNone(profile["employee"])

	# ---------- language ----------
	def test_set_language_changes_the_callers_own_language_only(self):
		user = self._user("lang", ["Card Operator"], language="en")
		other = self._user("lang2", ["Card Operator"], language="en")
		self._employee(user)
		self.assertEqual(self._as(user, mobile.set_language, "ar"), "ar")
		self.assertEqual(frappe.db.get_value("User", user, "language"), "ar")
		self.assertEqual(frappe.db.get_value("User", other, "language"), "en")

	def test_set_language_refuses_other_values_and_administrator(self):
		user = self._user("lang3", ["Card Operator"], language="en")
		self._employee(user)
		with self.assertRaises(frappe.ValidationError):
			self._as(user, mobile.set_language, "fr")
		with patch("card.mobile.language_enabled", return_value=False):
			with self.assertRaises(frappe.ValidationError):
				self._as(user, mobile.set_language, "ar")
		self.assertEqual(frappe.db.get_value("User", user, "language"), "en")
		before = frappe.db.get_value("User", "Administrator", "language")
		with self.assertRaises(frappe.PermissionError):
			mobile.set_language("ar")
		self.assertEqual(frappe.db.get_value("User", "Administrator", "language"), before)
