# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""The PDF action of the Equipment Supplier Statement: the server runs the report
with the user's permissions, builds the page itself (never from browser HTML) and
renders it with the Frappe Chrome PDF generator. Chrome is not started in tests:
``get_chrome_pdf`` is replaced and the HTML it receives is checked."""

import json
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from card import statement_print
from card.card.report.equipment_supplier_statement import statement_pdf
from card.tests.test_controllers import _days, _ensure_masters

RENTED = "إيجار"
CHROME = "frappe.utils.pdf.get_chrome_pdf"


class TestSupplierStatementPdf(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._m = _ensure_masters()

	def setUp(self):
		self.token = frappe.generate_hash(length=8)
		self.company = self._m["company"]
		frappe.db.set_single_value("Card Settings", "period_lock_date", None)
		frappe.clear_document_cache("Card Settings", "Card Settings")
		self.project = (
			frappe.get_doc(
				{
					"doctype": "Project",
					"project_name": "TEST-SPDF-PRJ-" + self.token,
					"status": "Open",
					"company": self.company,
				}
			)
			.insert(ignore_permissions=True)
			.name
		)
		sup = frappe.new_doc("Supplier")
		sup.supplier_name = "TEST-SPDF-SUP-" + self.token
		sup.supplier_group = self._m["supplier_group"]
		sup.insert(ignore_permissions=True)
		self.supplier = sup.name
		self.response = frappe.local.response
		frappe.local.response = frappe._dict()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.response = self.response
		frappe.db.rollback()

	def _card(self, suffix, hours, shift, submit=True):
		eq = frappe.new_doc("Card Equipment")
		eq.company = self.company
		eq.equipment_type = self._m["etype"]
		eq.equipment_name = "TEST-SPDF-EQ-" + self.token + suffix
		eq.rate_type = "باليوم"
		eq.rate = 750
		eq.daily_hours = 10
		eq.ownership = RENTED
		eq.supplier = self.supplier
		eq.insert(ignore_permissions=True)
		card = frappe.new_doc("Card Monthly Card")
		card.equipment = eq.name
		card.project = self.project
		card.shift = shift
		card.month = "09"
		card.year = 2026
		for row in _days(hours):
			card.append("days", row)
		card.insert(ignore_permissions=True)
		if submit:
			card.submit()
		return card

	def _filters(self, **kw):
		f = {
			"company": self.company,
			"statement_type": "مورد",
			"supplier": self.supplier,
			"from_month": "09",
			"from_year": 2026,
			"project": self.project,
		}
		f.update(kw)
		return json.dumps(f)

	def _user(self, roles, restrict_to=None):
		email = f"spdf-{frappe.generate_hash(length=6)}@example.com"
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": "Statement PDF",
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

	def test_endpoint_is_post_only(self):
		self.assertEqual(
			frappe.allowed_http_methods_for_whitelisted_func[statement_pdf.download_pdf], ["POST"]
		)

	def test_pdf_uses_chrome_with_server_built_html(self):
		day = self._card("A", [8, 8], "نهاري")
		night = self._card("B", [6], "ليلي")
		with patch(CHROME, return_value=b"%PDF-1.4 test") as chrome:
			statement_pdf.download_pdf(self._filters())
		self.assertEqual(frappe.local.response.type, "pdf")
		self.assertEqual(frappe.local.response.filecontent, b"%PDF-1.4 test")
		args, kwargs = chrome.call_args
		self.assertIsNone(args[0])
		self.assertEqual(kwargs, {"pdf_generator": "chrome"})
		html, options = args[1], args[2]
		self.assertEqual(
			(options["page-size"], options["margin-left"], options["margin-right"]), ("A4", "0mm", "0mm")
		)
		# one style sheet for the print format and the PDF, shared with the customer statement
		self.assertIn(statement_print.statement_style(), html)
		self.assertIn('id="footer-html"', html)
		# every card is listed and numbered, with its shift
		for card in (day, night):
			self.assertIn(card.name + " — ", html)
		self.assertIn('<td class="cst-c">1</td>', html)
		self.assertIn('<td class="cst-c">2</td>', html)
		self.assertIn('<div class="cst-end">', html)
		self.assertNotIn("<script", html)
		self.assertNotIn("ERPNext", html)
		self.assertNotIn("Issued by", html)

	def test_pdf_follows_the_print_language_of_the_request(self):
		self._card("A", [8, 8], "نهاري")
		with patch(CHROME, return_value=b"%PDF-1.4 test") as chrome:
			statement_pdf.download_pdf(self._filters(print_language="ar"))
			arabic = chrome.call_args.args[1]
			statement_pdf.download_pdf(self._filters(print_language="en"))
			english = chrome.call_args.args[1]
		self.assertIn('<div class="cst" dir="rtl" lang="ar">', arabic)
		self.assertIn("كشف حساب مورد", arabic)
		self.assertIn("اعتماد المورد (توقيع وختم)", arabic)
		self.assertIn('<div class="cst" dir="ltr" lang="en">', english)
		self.assertIn("Supplier Statement of Account", english)
		self.assertIn("Supplier Acceptance (Signature &amp; Stamp)", english)
		# the last column of the totals is the label in the other language
		self.assertIn('class="cst-k2"', english)
		self.assertEqual(frappe.local.lang, "en")

	def test_only_the_authorized_user_may_stamp(self):
		values = {"stamp_user": "someone@example.com", "stamp_image": "/private/files/s.png"}
		with (
			patch(
				"card.settings.company_setting", side_effect=lambda company, fieldname: values.get(fieldname)
			),
			patch(CHROME) as chrome,
			self.assertRaises(frappe.PermissionError),
		):
			statement_pdf.download_pdf(self._filters(stamp="stamp"))
		chrome.assert_not_called()

	def test_report_permission_is_required(self):
		self._card("A", [8], "نهاري")
		frappe.set_user(self._user([]))
		with patch(CHROME) as chrome, self.assertRaises(frappe.PermissionError):
			statement_pdf.download_pdf(self._filters())
		chrome.assert_not_called()

	def test_company_outside_user_permission_is_refused(self):
		self._card("A", [8], "نهاري")
		other = frappe.new_doc("Company")
		other.update(
			{
				"company_name": "TEST-SPDF-CO-" + self.token,
				"abbr": "S" + self.token[:6].upper(),
				"default_currency": frappe.db.get_value("Company", self.company, "default_currency"),
				"country": frappe.db.get_value("Company", self.company, "country"),
			}
		)
		other.name = other.company_name
		other.db_insert()
		frappe.set_user(self._user(["Card User"], restrict_to=other.name))
		with patch(CHROME) as chrome, self.assertRaises(frappe.PermissionError):
			statement_pdf.download_pdf(self._filters())
		chrome.assert_not_called()

	def test_link_filter_values_are_checked_like_the_report_run(self):
		self._card("A", [8], "نهاري")
		with (
			patch(
				"frappe.desk.query_report.validate_filters_permissions", side_effect=frappe.PermissionError
			) as check,
			patch(CHROME) as chrome,
			self.assertRaises(frappe.PermissionError),
		):
			statement_pdf.download_pdf(self._filters())
		chrome.assert_not_called()
		js_filters = check.call_args.args[3]
		self.assertIn(
			{"fieldname": "supplier", "fieldtype": "Link", "options": "Card Equipment Supplier"}, js_filters
		)

	def test_drafts_included_by_setting_are_announced(self):
		self._card("A", [8], "نهاري", submit=False)
		frappe.db.set_single_value("Card Settings", "include_draft_in_reports", 1)
		frappe.clear_document_cache("Card Settings", "Card Settings")
		with patch(CHROME, return_value=b"%PDF-1.4 test") as chrome:
			statement_pdf.download_pdf(self._filters())
		self.assertIn('class="cst-flag"', chrome.call_args.args[1])

	def test_non_scalar_filter_values_are_refused(self):
		with patch(CHROME) as chrome, self.assertRaises(frappe.ValidationError):
			statement_pdf.download_pdf(self._filters(supplier={"name": "<img src=x>"}))
		chrome.assert_not_called()

	def test_empty_pdf_is_an_error(self):
		self._card("A", [8], "نهاري")
		with patch(CHROME, return_value=None), self.assertRaises(frappe.ValidationError):
			statement_pdf.download_pdf(self._filters())

	def test_build_html_escapes_text_and_hides_empty_columns(self):
		columns = [
			{"fieldname": f, "label": f.upper()}
			for f in ("label", "first_date", "hours", "additions", "deductions", "net")
		]
		rows = [
			{"row_id": "P|x", "indent": 0, "label": "<b>P</b>", "net": 10},
			{"row_id": "E", "parent_row": "P|x", "indent": 1, "label": "EQ", "net": 10},
			{
				"row_id": "C",
				"parent_row": "E",
				"indent": 2,
				"label": "C-1",
				"card": "C-1",
				"shift": "نهاري",
				"net": 10,
			},
			{"row_id": "TOTAL", "indent": 0, "label": "T", "net": 10},
		]
		summary = [
			{"key": "net_cards", "label": "n", "value": 10, "datatype": "Currency"},
			{"key": "not_invoiced", "label": "x", "value": 0, "datatype": "Currency"},
		]
		html = statement_pdf.build_html(
			frappe._dict(
				{"company": "Co <i>", "supplier": "<script>s</script>", "from_month": "02", "from_year": 2026}
			),
			columns,
			rows,
			None,
			summary,
		)
		self.assertNotIn("<script>s", html)
		self.assertIn("&lt;script&gt;", html)
		self.assertNotIn("<b>P</b>", html)
		# additions/deductions are all zero: no column
		self.assertNotIn(">ADDITIONS<", html)
		self.assertNotIn(">DEDUCTIONS<", html)
		# the not-invoiced line prints only when positive
		self.assertEqual(html.count('class="cst-k"'), 1)
		# the period is full dates: 1 Feb to 28 Feb 2026
		self.assertIn("2026-02-01", html)
		self.assertIn("2026-02-28", html)
		self.assertIn('<td class="cst-c">1</td>', html)
		self.assertNotIn('<td class="cst-c">2</td>', html)

	def test_report_js_routes_only_this_report_to_the_server_pdf(self):
		with open(
			frappe.get_app_path(
				"card", "card", "report", "equipment_supplier_statement", "equipment_supplier_statement.js"
			),
			encoding="utf-8",
		) as f:
			js = f.read()
		self.assertIn("card.card.report.equipment_supplier_statement.statement_pdf.download_pdf", js)
		self.assertIn('this.report_name !== "Equipment Supplier Statement"', js)
		self.assertIn("return standard_pdf.call(this, print_settings);", js)
		self.assertNotIn("outerHTML", js)

	def test_report_js_routes_the_pdf_button_of_the_print_page_to_the_server_pdf(self):
		# frappe 16.60: the PDF button of the report print page (frappe.views.ReportPrintView.download_pdf) does not
		# call report.pdf_report; for a tree report it sends the browser HTML to wkhtmltopdf (issue 324)
		with open(
			frappe.get_app_path(
				"card", "card", "report", "equipment_supplier_statement", "equipment_supplier_statement.js"
			),
			encoding="utf-8",
		) as f:
			js = f.read()
		self.assertIn("frappe.views.ReportPrintView", js)
		self.assertIn("View.prototype.download_pdf = function ()", js)
		self.assertIn("frappe.card_statement_pdf_routes[report_name] = method;", js)
		self.assertEqual(js.count("card_statement_print_page_pdf("), 2)  # the function and its one call
		# every other report keeps the standard button
		self.assertIn("if (!route) return standard.call(this);", js)
		# the class is loaded with the print page, after the report script: the patch is applied before any click
		self.assertIn('document.addEventListener("click", patch, true);', js)
		self.assertIn("card_statement_pdf_args(filters, this.print_settings)", js)
