# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Issues #365 and #369 (FR-211): customer and supplier statements in Card Mobile.

The phone must show what Desk shows: the rows of the endpoint equal the rows of the standard report run for the same
filters, the access of every role equals the Desk report access, a company outside the user's permissions is refused,
and the PDF endpoint calls the Desk ``download_pdf`` of the report (never its own page). Fake data only; every
record is rolled back."""

import json
from unittest.mock import patch

import frappe
from frappe.desk.query_report import get_report_doc, run
from frappe.tests import IntegrationTestCase

from card import mobile
from card import mobile_statements as ms
from card.card.report.equipment_customer_statement import statement_pdf as customer_pdf
from card.card.report.equipment_supplier_statement import statement_pdf as supplier_pdf
from card.constants import DIR_RENTED_OUT, OWNED
from card.tests.test_controllers import _days, _ensure_masters
from card.tests.test_customer_reports import _leaf

OWNED_TYPE = "معدات ملك"
# who runs the reports on Desk (the report roles) and who does not
ALLOWED = ("System Manager", "Card Manager", "Card User", "Accounts Manager")
REFUSED = ("Card Operator", "Card Supervisor", "Accounts User")
# frappe refuses a Link filter value the user may not read with a ValidationError, a company with a PermissionError
REFUSALS = ("PermissionError", "ValidationError")


def _plain(value):
	return json.loads(json.dumps(value, default=str))


def _desk_access():
	"""What Desk's report run decides for each statement, asked the way ``frappe.desk.query_report.run`` asks."""
	out = {}
	for kind in ms.KINDS:
		try:
			get_report_doc(ms._module(kind).REPORT)
			out[kind] = True
		except frappe.PermissionError:
			out[kind] = False
	frappe.clear_messages()
	return out


class TestMobileStatements(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._m = _ensure_masters()

	def setUp(self):
		frappe.set_user("Administrator")
		self.token = frappe.generate_hash(length=8)
		self.company = self._m["company"]
		frappe.db.set_single_value("Card Settings", "period_lock_date", None)
		self.project = (
			frappe.get_doc(
				{
					"doctype": "Project",
					"project_name": "TEST-MST-PRJ-" + self.token,
					"status": "Open",
					"company": self.company,
				}
			)
			.insert(ignore_permissions=True)
			.name
		)
		cust = frappe.new_doc("Customer")
		cust.customer_name = "TEST-MST-CUST-" + self.token
		cust.customer_group = _leaf("Customer Group", "customer_group_name", "All Customer Groups")
		cust.territory = _leaf("Territory", "territory_name", "All Territories")
		cust.insert(ignore_permissions=True)
		self.customer = cust.name
		self.customer_card = self._card(self._equipment("-C", DIR_RENTED_OUT, customer=self.customer))
		self.owned_card = self._card(self._equipment("-O"))

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.response.pop("filecontent", None)
		frappe.db.rollback()

	# ---------- fixtures ----------
	def _equipment(self, suffix, direction=None, customer=None):
		doc = frappe.new_doc("Card Equipment")
		doc.company = self.company
		doc.equipment_type = self._m["etype"]
		doc.ownership = OWNED
		doc.equipment_name = "TEST-MST-EQ-" + self.token + suffix
		doc.rate_type = "باليوم"
		doc.rate = 750
		doc.daily_hours = 10
		if direction:
			doc.rental_direction = direction
			doc.default_customer = customer
			doc.customer_rate_type = "باليوم"
			doc.customer_rate = 1000
		doc.insert(ignore_permissions=True)
		return doc

	def _card(self, equipment):
		card = frappe.new_doc("Card Monthly Card")
		card.equipment = equipment.name
		card.project = self.project
		card.shift = "نهاري"
		card.month = "09"
		card.year = 2026
		for row in _days([10, 10]):
			card.append("days", row)
		card.insert(ignore_permissions=True)
		card.submit()
		return card

	def _user(self, roles, restrict_to=None):
		email = f"mst-{frappe.generate_hash(length=6)}@example.com"
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": "Statement Mobile",
				"send_welcome_email": 0,
				"roles": [{"role": r} for r in roles],
			}
		).insert(ignore_permissions=True)
		if restrict_to:
			frappe.get_doc(
				{
					"doctype": "User Permission",
					"user": email,
					"allow": "Company",
					"for_value": restrict_to,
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
			frappe.clear_messages()

	def _filters(self, kind, **extra):
		base = {"company": self.company, "from_month": "09", "from_year": 2026}
		if kind == ms.CUSTOMER:
			base["customer"] = self.customer
		else:
			base["statement_type"] = OWNED_TYPE
		base.update(extra)
		return base

	def _desk_rows(self, kind, filters):
		module = ms._module(kind)
		return run(
			module.REPORT,
			filters=frappe.as_json(filters),
			ignore_prepared_report=True,
			js_filters=module.LINK_FILTERS,
		)["result"]

	# ---------- methods ----------
	def test_methods_are_explicit(self):
		for fn in (ms.get_statement_access, ms.search_parties, ms.get_statement):
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["GET"], fn.__name__)
		self.assertEqual(
			frappe.allowed_http_methods_for_whitelisted_func[ms.download_statement_pdf], ["POST"]
		)

	# ---------- parity with Desk ----------
	def test_rows_equal_the_desk_report_rows(self):
		manager = self._user(["Card Manager"])
		for kind, card in ((ms.CUSTOMER, self.customer_card), (ms.SUPPLIER, self.owned_card)):
			filters = self._filters(kind)
			with self.subTest(kind=kind):
				desk = _plain(self._as(manager, self._desk_rows, kind, filters))
				phone = self._as(manager, ms.get_statement, kind, json.dumps(filters))
				self.assertEqual(_plain(phone["rows"]), desk)
				self.assertIn(card.name, [r.get("card") for r in phone["rows"]])
				self.assertEqual(phone["report"], ms._module(kind).REPORT)

	def test_rows_equal_the_report_execute_output(self):
		from card.card.report.equipment_customer_statement.equipment_customer_statement import execute

		filters = self._filters(ms.CUSTOMER)
		_columns, rows, *_rest = execute(dict(filters))
		phone = ms.get_statement(ms.CUSTOMER, json.dumps(filters))
		self.assertEqual(_plain(phone["rows"]), _plain(rows))

	def test_include_draft_and_date_range_reach_the_report(self):
		filters = self._filters(ms.SUPPLIER, from_date="2026-09-01", to_date="2026-09-01", include_draft=1)
		self.assertEqual(
			_plain(ms.get_statement(ms.SUPPLIER, json.dumps(filters))["rows"]),
			_plain(self._desk_rows(ms.SUPPLIER, filters)),
		)

	# ---------- access equals Desk ----------
	def test_every_role_gets_the_desk_answer(self):
		for role in ALLOWED + REFUSED:
			user = self._user([role])
			desk = self._as(user, _desk_access)
			with self.subTest(role=role):
				self.assertEqual(self._as(user, ms.statement_access), desk)
				self.assertEqual(role in ALLOWED, all(desk.values()))
				if role in ALLOWED:
					result = self._as(
						user, ms.get_statement, ms.CUSTOMER, json.dumps(self._filters(ms.CUSTOMER))
					)
					self.assertTrue(result["rows"])
					self.assertTrue(self._as(user, ms.get_statement_access)[ms.CUSTOMER])
				else:
					for call in (
						(ms.get_statement_access,),
						(ms.get_statement, ms.CUSTOMER, "{}"),
						(ms.search_parties, ms.SUPPLIER),
						(ms.download_statement_pdf, ms.CUSTOMER, "{}"),
					):
						with self.assertRaises(frappe.PermissionError):
							self._as(user, *call)

	def test_guest_and_unknown_kind_are_refused(self):
		self.assertEqual(self._as("Guest", ms.statement_access), {"customer": False, "supplier": False})
		with self.assertRaises(frappe.PermissionError):
			self._as("Guest", ms.get_statement, ms.CUSTOMER, "{}")
		with self.assertRaises(frappe.PermissionError):
			ms.get_statement("payable", "{}")

	def test_session_context_carries_the_statement_access(self):
		user = self._user(["Card Manager"])
		context = self._as(user, mobile.get_session_context)
		self.assertEqual(context["statements"], {"customer": True, "supplier": True})

	# ---------- company ----------
	def test_company_outside_the_users_permission_is_refused(self):
		other = frappe.new_doc("Company")
		other.update(
			{
				"company_name": "TEST-MST-CO-" + self.token,
				"abbr": "M" + self.token[:6].upper(),
				"default_currency": frappe.db.get_value("Company", self.company, "default_currency"),
				"country": frappe.db.get_value("Company", self.company, "country"),
			}
		)
		other.name = other.company_name
		other.db_insert()
		user = self._user(["Card Manager"], restrict_to=other.name)
		for kind in ms.KINDS:
			with self.subTest(kind=kind), self.assertRaises(frappe.PermissionError):
				self._as(user, ms.get_statement, kind, json.dumps(self._filters(kind)))
		# the picker answers nothing for a company the user may not see, and the access list names only his own
		self.assertEqual(self._as(user, ms.search_parties, ms.CUSTOMER, "", self.company)["rows"], [])
		self.assertEqual(self._as(user, ms.get_statement_access)["companies"], [other.name])

	# ---------- party picker ----------
	def test_party_search_pages_and_filters(self):
		found = ms.search_parties(ms.CUSTOMER, self.customer[-8:], self.company)
		self.assertIn(self.customer, [r["value"] for r in found["rows"]])
		self.assertFalse(found["more"])
		self.assertEqual(ms.search_parties(ms.CUSTOMER, "ZZZ-NONE-" + self.token)["rows"], [])
		full = [(f"P{i}", f"P{i}") for i in range(ms.PAGE_MAX + 1)]
		with patch.object(ms, "card_customers_query", return_value=full):
			page = ms.search_parties(ms.CUSTOMER, "", self.company, 0)
		self.assertEqual(len(page["rows"]), ms.PAGE_MAX)
		self.assertTrue(page["more"])

	# ---------- filters ----------
	def test_unknown_or_non_scalar_filters_are_refused(self):
		for bad in ({"project": "X"}, {"customer": ["a"]}, {"customer": {"n": 1}}, [1], "5"):
			with self.subTest(bad=bad), self.assertRaises(frappe.ValidationError):
				ms.get_statement(ms.CUSTOMER, json.dumps(bad))

	# ---------- PDF ----------
	def test_pdf_calls_the_desk_function(self):
		for kind, module in ((ms.CUSTOMER, customer_pdf), (ms.SUPPLIER, supplier_pdf)):
			with self.subTest(kind=kind), patch.object(module, "download_pdf") as desk:
				ms.download_statement_pdf(kind, json.dumps(self._filters(kind)))
			desk.assert_called_once()
			self.assertEqual(json.loads(desk.call_args.args[0]), self._filters(kind))

	def test_pdf_response_is_the_desk_response(self):
		with patch("frappe.utils.pdf.get_chrome_pdf", return_value=b"%PDF-1.4 test"):
			ms.download_statement_pdf(ms.CUSTOMER, json.dumps(self._filters(ms.CUSTOMER)))
		self.assertEqual(frappe.local.response.type, "pdf")
		self.assertEqual(frappe.local.response.filecontent, b"%PDF-1.4 test")

	# ---------- party scope (security review S1) ----------
	def test_a_party_the_user_may_not_read_is_refused(self):
		from card.api import recompute_customer

		other = frappe.new_doc("Customer")
		other.customer_name = "TEST-MST-CUST2-" + self.token
		other.customer_group = _leaf("Customer Group", "customer_group_name", "All Customer Groups")
		other.territory = _leaf("Territory", "territory_name", "All Territories")
		other.insert(ignore_permissions=True)
		recompute_customer(other.name)
		user = self._user(["Card Manager"])
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": user,
				"allow": "Card Equipment Customer",
				"for_value": other.name,
				"apply_to_all_doctypes": 1,
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=user)

		def outcome(fn, *args):
			try:
				return "answered", self._as(user, fn, *args)
			except Exception as exc:
				return type(exc).__name__, str(exc)

		blocked = json.dumps(self._filters(ms.CUSTOMER))
		rows = outcome(ms.get_statement, ms.CUSTOMER, blocked)
		self.assertIn(rows[0], REFUSALS, rows)
		with patch("frappe.utils.pdf.get_chrome_pdf") as chrome:
			pdf = outcome(ms.download_statement_pdf, ms.CUSTOMER, blocked)
		self.assertIn(pdf[0], REFUSALS, pdf)
		chrome.assert_not_called()
		allowed = json.dumps(self._filters(ms.CUSTOMER, customer=other.name))
		permitted = outcome(ms.get_statement, ms.CUSTOMER, allowed)
		self.assertEqual(permitted[0], "answered", permitted)

	# ---------- filter types (security review N2) ----------
	def test_record_and_date_filters_must_be_text(self):
		for key, bad in (("company", 1), ("customer", 0), ("supplier", True), ("from_date", 20260901)):
			with self.subTest(key=key), self.assertRaises(frappe.ValidationError):
				ms.get_statement(ms.CUSTOMER, json.dumps({key: bad}))
		self.assertEqual(
			ms._filters({"from_year": 2026, "include_draft": 1}), {"from_year": 2026, "include_draft": 1}
		)

	# ---------- messages (security review N3) ----------
	def test_the_access_probe_keeps_earlier_messages(self):
		frappe.local.message_log = [{"message": "queued earlier"}]
		user = self._user(["Card Operator"])
		frappe.set_user(user)
		try:
			self.assertEqual(ms.statement_access(), {"customer": False, "supplier": False})
			self.assertEqual([m["message"] for m in frappe.local.message_log], ["queued earlier"])
		finally:
			frappe.set_user("Administrator")
			frappe.local.message_log = []

	# ---------- read only ----------
	def test_reads_write_nothing(self):
		before = frappe.db.count("Card Monthly Card"), frappe.db.count("Version")
		ms.get_statement(ms.CUSTOMER, json.dumps(self._filters(ms.CUSTOMER)))
		ms.search_parties(ms.CUSTOMER)
		ms.get_statement_access()
		self.assertEqual((frappe.db.count("Card Monthly Card"), frappe.db.count("Version")), before)
