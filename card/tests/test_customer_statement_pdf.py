# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""The PDF action of the Equipment Customer Statement (issue #324): the same server
route as the supplier statement. The server runs the report with the user's
permissions, builds the page itself (never from browser HTML) and renders it with
the Frappe Chrome PDF generator, which shapes Arabic. Chrome is not started in
tests: ``get_chrome_pdf`` is replaced and the HTML it receives is checked."""

import json
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from card.card.report.equipment_customer_statement import statement_pdf
from card.statement_print import print_choices
from card.tests.test_controllers import _ensure_masters

CHROME = "frappe.utils.pdf.get_chrome_pdf"
METHOD = "card.card.report.equipment_customer_statement.statement_pdf.download_pdf"


class TestCustomerStatementPdf(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._m = _ensure_masters()

	def setUp(self):
		self.token = frappe.generate_hash(length=8)
		self.company = self._m["company"]
		self.response = frappe.local.response
		frappe.local.response = frappe._dict()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.response = self.response
		frappe.db.rollback()

	def _filters(self, **kw):
		f = {"company": self.company, "from_month": "09", "from_year": 2026}
		f.update(kw)
		return json.dumps(f)

	def _user(self, roles, restrict_to=None):
		email = f"cpdf-{frappe.generate_hash(length=6)}@example.com"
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

	def _print_format(self, **kw):
		doc = frappe.get_doc(
			{
				"doctype": "Print Format",
				"name": f"Statement test {frappe.generate_hash(length=6)}",
				"print_format_for": "Report",
				"report": statement_pdf.REPORT,
				"print_format_type": "JS",
				"custom_format": 1,
				"standard": "No",
				"html": '<div class="chosen-format">{%= __("Net") %}</div>',
				"css": ".chosen-format { color: #123456; }",
				**kw,
			}
		)
		doc.insert(ignore_permissions=True)
		return doc.name

	def _letter_head(self):
		doc = frappe.get_doc(
			{
				"doctype": "Letter Head",
				"letter_head_name": f"Statement test {frappe.generate_hash(length=6)}",
				"source": "HTML",
				"content": "<b>LH-HEADER {{ doc.company }}</b>",
				"footer_source": "HTML",
				"footer": "<i>LH-FOOTER</i>",
			}
		)
		doc.insert(ignore_permissions=True)
		return doc.name

	def _pdf_html(self, **choices):
		with patch(CHROME, return_value=b"%PDF-1.4 test") as chrome:
			statement_pdf.download_pdf(self._filters(), **choices)
		return chrome.call_args.args[1], chrome.call_args.args[2]

	def test_pdf_uses_the_chosen_print_format(self):
		# owner 2026-12-02: the format picked on the report print page, not always the standard one
		chosen = self._print_format()
		html, options = self._pdf_html(print_format=chosen)
		# the page carries the template of the chosen format and the runtime that renders it in Chrome
		self.assertIn('id="card-statement-body"', html)
		self.assertIn("chosen-format", html)
		self.assertIn(".chosen-format { color: #123456; }", html)
		self.assertIn("card_statement_render();", html)
		self.assertIn("frappe.template.compile", html)
		# the standard page is not built for it
		self.assertNotIn('<div class="ess-end">', html)
		self.assertEqual(options["margin-top"], "10mm")
		# the rows and the filters of the server's own report run are the data of the template
		data = html.split("window.card_statement_data = ", 1)[1].split(";</script>", 1)[0]
		payload = json.loads(data)
		self.assertEqual(payload["filters"]["company"], self.company)
		self.assertEqual(payload["print_settings"]["print_format"], chosen)
		self.assertIsInstance(payload["rows"], list)
		self.assertNotIn("<", data)
		# no choice, or the standard format by name: the standard page as before
		for standard in (None, "", statement_pdf.PRINT_FORMAT):
			html, _options = self._pdf_html(print_format=standard)
			self.assertIn('<div class="ess-end">', html)
			self.assertNotIn("card-statement-body", html)

	def test_pdf_refuses_a_print_format_that_is_not_of_this_report(self):
		other_report = (
			"Equipment Supplier Statement"
			if statement_pdf.REPORT == "Equipment Customer Statement"
			else "Equipment Customer Statement"
		)
		refused = [
			self._print_format(report=other_report),
			self._print_format(disabled=1),
			self._print_format(print_format_type="Jinja", html="<p>{{ 1 }}</p>"),
			"No such print format",
		]
		doc_format = frappe.db.get_value("Print Format", {"print_format_for": "DocType", "disabled": 0})
		if doc_format:
			refused.append(doc_format)
		for name in refused:
			with patch(CHROME) as chrome, self.assertRaises(frappe.ValidationError):
				statement_pdf.download_pdf(self._filters(), print_format=name)
			chrome.assert_not_called()
		# the choices are plain texts: Frappe's argument type check refuses a list or an object before the method
		# runs (FrappeTypeError, also on a direct call); print_choices refuses them too, and an unknown orientation
		for bad in ({"print_format": ["x"]}, {"letter_head": {"a": 1}}):
			with patch(CHROME) as chrome, self.assertRaises(frappe.exceptions.FrappeTypeError):
				statement_pdf.download_pdf(self._filters(), **bad)
			chrome.assert_not_called()
			with self.assertRaises(frappe.ValidationError):
				print_choices(**bad)
		with patch(CHROME) as chrome, self.assertRaises(frappe.ValidationError):
			statement_pdf.download_pdf(self._filters(), orientation="Sideways")
		chrome.assert_not_called()

	def test_pdf_needs_the_report_print_right_for_a_chosen_format(self):
		chosen = self._print_format()
		frappe.set_user(self._user(["Employee"]))
		with patch(CHROME) as chrome, self.assertRaises(frappe.PermissionError):
			statement_pdf.download_pdf(self._filters(), print_format=chosen)
		chrome.assert_not_called()

	def test_pdf_carries_the_chosen_letter_head(self):
		letter_head = self._letter_head()
		chosen = self._print_format()
		for print_format in (None, chosen):
			html, _options = self._pdf_html(print_format=print_format, letter_head=letter_head)
			# the two blocks the Chrome generator repeats on every page
			self.assertIn('<div id="header-html"><div class="letter-head">', html)
			self.assertIn(f"LH-HEADER {frappe.utils.escape_html(self.company)}", html)
			self.assertIn('<div id="footer-html"><div class="letter-head-footer">', html)
			self.assertIn("LH-FOOTER", html)
			# a filter value is the user's text: it reaches the letter head template escaped
			filters = json.loads(self._filters())
			filters["company_note"] = "<script>x</script>"
			frappe.db.set_value("Letter Head", letter_head, "content", "<b>{{ doc.company_note }}</b>")
			with patch(CHROME, return_value=b"%PDF-1.4 test") as chrome:
				statement_pdf.download_pdf(
					json.dumps(filters), print_format=print_format, letter_head=letter_head
				)
			self.assertNotIn("<script>x</script>", chrome.call_args.args[1])
			self.assertIn("&lt;script&gt;x&lt;/script&gt;", chrome.call_args.args[1])
			frappe.db.set_value("Letter Head", letter_head, "content", "<b>LH-HEADER {{ doc.company }}</b>")
			self.assertLess(html.index("header-html"), html.index("footer-html"))
		# no letter head chosen: none in the page
		html, _options = self._pdf_html(print_format=chosen)
		self.assertNotIn('id="header-html"', html)
		self.assertNotIn('id="footer-html"', html)
		# an unknown or a disabled letter head is refused
		frappe.db.set_value("Letter Head", letter_head, "disabled", 1)
		for name in (letter_head, "No such letter head"):
			with patch(CHROME) as chrome, self.assertRaises(frappe.ValidationError):
				statement_pdf.download_pdf(self._filters(), letter_head=name)
			chrome.assert_not_called()

	def test_pdf_honours_the_chosen_orientation(self):
		chosen = self._print_format()
		for print_format in (None, chosen):
			_html, options = self._pdf_html(print_format=print_format, orientation="Landscape")
			# the generator sets the paper itself: the orientation is one of its options
			self.assertEqual(options["orientation"], "Landscape")
			self.assertEqual(options["margin-top"], "10mm")
			for portrait in (None, "", "Portrait"):
				_html, options = self._pdf_html(print_format=print_format, orientation=portrait)
				self.assertNotIn("orientation", options)
		html, _options = self._pdf_html(print_format=chosen, orientation="Landscape")
		self.assertIn('class="print-format landscape"', html)

	def test_pdf_uses_chrome_with_server_built_html(self):
		log = {"report_name": statement_pdf.REPORT, "file_type": "PDF"}
		logs_before = frappe.db.count("Access Log", log)
		with patch(CHROME, return_value=b"%PDF-1.4 test") as chrome:
			statement_pdf.download_pdf(self._filters())
		self.assertEqual(frappe.local.response.type, "pdf")
		self.assertEqual(frappe.local.response.filecontent, b"%PDF-1.4 test")
		args, kwargs = chrome.call_args
		self.assertIsNone(args[0])
		self.assertEqual(kwargs, {"pdf_generator": "chrome"})
		html = args[1]
		self.assertEqual(args[2]["margin-top"], "10mm")
		self.assertNotIn("orientation", args[2])
		# the CSS is the browser template's own style block: one source for both paths
		self.assertIn(statement_pdf.template_style(), html)
		self.assertIn("size: A4 portrait", html)
		self.assertIn('<div class="ess-end">', html)
		self.assertNotIn("<script", html)
		# one Access Log row, as the standard report PDF writes
		self.assertEqual(frappe.db.count("Access Log", log), logs_before + 1)

	def test_report_permission_is_required(self):
		frappe.set_user(self._user([]))
		with patch(CHROME) as chrome, self.assertRaises(frappe.PermissionError):
			statement_pdf.download_pdf(self._filters())
		chrome.assert_not_called()

	def test_company_outside_user_permission_is_refused(self):
		other = frappe.new_doc("Company")
		other.update(
			{
				"company_name": "TEST-CPDF-CO-" + self.token,
				"abbr": "C" + self.token[:6].upper(),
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
			{"fieldname": "customer", "fieldtype": "Link", "options": "Card Equipment Customer"}, js_filters
		)

	def test_non_scalar_filter_values_are_refused(self):
		with patch(CHROME) as chrome, self.assertRaises(frappe.ValidationError):
			statement_pdf.download_pdf(self._filters(customer={"name": "<img src=x>"}))
		chrome.assert_not_called()

	def test_filters_must_be_an_object(self):
		for bad in ("5", "[1, 2]", '"x"'):
			with patch(CHROME) as chrome, self.assertRaises(frappe.ValidationError):
				statement_pdf.download_pdf(bad)
			chrome.assert_not_called()

	def test_empty_pdf_is_an_error(self):
		with patch(CHROME, return_value=None), self.assertRaises(frappe.ValidationError):
			statement_pdf.download_pdf(self._filters())

	def _columns(self, *fieldnames):
		return [{"fieldname": f, "label": f.upper()} for f in fieldnames]

	def _rows(self, **card):
		return [
			{"row_id": "P|x", "indent": 0, "label": "<b>P</b>", "net": 10},
			{"row_id": "E", "parent_row": "P|x", "indent": 1, "label": "EQ", "net": 10},
			{
				"row_id": "C",
				"parent_row": "E",
				"indent": 2,
				"label": "C-1",
				"card": "C-1",
				"shift": "نهاري",
				"customer_rate_type": "باليوم",
				"customer_rate": 5,
				"customer_amount": 10,
				"net": 10,
				**card,
			},
			{"row_id": "TOTAL", "indent": 0, "label": "T", "net": 10},
		]

	def test_shift_prints_in_its_own_column_on_every_row(self):
		rows = self._rows()
		for row in rows:
			row["shift"] = "نهاري" if row.get("card") else "نهاري + ليلي"
		filters = frappe._dict({"company": "Co", "customer": "C", "from_month": "02", "from_year": 2026})
		columns = self._columns("label", "shift", "hours", "net")
		html = statement_pdf.build_html(filters, columns, rows, [])
		# the project, the equipment, the card and the total: no empty Shift cell, no suffix on the card number
		self.assertEqual(html.count('<td class="ess-s">'), 4)
		self.assertNotIn('<td class="ess-s"></td>', html)
		self.assertIn('<td class="ess-t">C-1</td>', html)
		self.assertNotIn("C-1 — ", html)
		lang = frappe.local.lang
		try:
			frappe.local.lang = "en"
			english = statement_pdf.build_html(filters, columns, rows, [])
		finally:
			frappe.local.lang = lang
		self.assertEqual(english.count('<td class="ess-s">Day + Night</td>'), 3)
		self.assertEqual(english.count('<td class="ess-s">Day</td>'), 1)
		self.assertNotIn("نهاري", english)

	def test_optional_columns_print_only_when_a_row_has_a_value(self):
		every = {
			f[0]: f[0].upper()
			for f in (*statement_pdf.FIELDS, statement_pdf.STOPPED_HOURS, *statement_pdf.QUANTITY_FIELDS)
		}
		names = lambda rows: [f[0] for f in statement_pdf._shown_fields(rows, every)]  # noqa: E731
		mandatory = ["label", "first_date", "last_date", "working_days", "hours", "customer_amount", "net"]
		self.assertEqual(names([{"hours": 8, "customer_amount": 10, "net": 10}]), mandatory)
		for empty in (None, "", 0, 0.0, "0"):
			row = {f: empty for f in statement_pdf.OPTIONAL_FIELDS}
			self.assertEqual(names([row]), mandatory, repr(empty))
		full = {
			"shift": "نهاري + ليلي",
			"stopped_hours": 2,
			"total_loads": 3,
			"total_volume_m3": 60,
			"customer_rate_type": "باليوم",
			"customer_rate": 5,
			"additions": 5,
			"deductions": 1,
		}
		for fieldname, value in full.items():
			self.assertEqual(sorted(names([{}, {fieldname: value}])), sorted([*mandatory, fieldname]))
		self.assertEqual(
			names([full]),
			[
				"label",
				"shift",
				"first_date",
				"last_date",
				"working_days",
				"hours",
				"stopped_hours",
				"total_loads",
				"total_volume_m3",
				"customer_rate_type",
				"customer_rate",
				"customer_amount",
				"additions",
				"deductions",
				"net",
			],
		)
		for rows in ([{}], [full]):
			self.assertAlmostEqual(sum(f[1] for f in statement_pdf._shown_fields(rows, every)), 97, places=0)

	def test_report_rows_carry_their_shifts_at_every_level(self):
		from card.constants import shifts_label

		self.assertEqual(shifts_label({"ليلي", "نهاري"}), "نهاري + ليلي")
		self.assertEqual(shifts_label({"ليلي"}), "ليلي")
		self.assertIsNone(shifts_label({None}))
		path = frappe.get_app_path(
			"card", "card", "report", "equipment_customer_statement", "equipment_customer_statement.py"
		)
		with open(path, encoding="utf-8") as f:
			source = f.read()
		# the project row, the equipment row, the card row and the grand total each carry the shift
		self.assertIn('"shift": c.shift,', source)
		self.assertIn('"shift": shifts_label({c.shift for c in be["cards"]}),', source)
		self.assertIn('p_row["shift"] = shifts_label(p_shifts)', source)
		self.assertIn('"shift": shifts_label(grand["shifts"]),', source)

	def test_build_html_escapes_text_and_hides_empty_columns(self):
		columns = self._columns(
			"label",
			"first_date",
			"hours",
			"customer_rate_type",
			"customer_rate",
			"customer_amount",
			"total_loads",
			"total_volume_m3",
			"additions",
			"deductions",
			"net",
		)
		summary = [
			{"key": "net_cards", "label": "n", "value": 10, "datatype": "Currency"},
			{"key": "not_invoiced", "label": "x", "value": 0, "datatype": "Currency"},
			{"key": "closing", "label": "ledger", "value": 99, "datatype": "Currency"},
		]
		html = statement_pdf.build_html(
			frappe._dict(
				{"company": "Co <i>", "customer": "<script>s</script>", "from_month": "02", "from_year": 2026}
			),
			columns,
			self._rows(),
			summary,
		)
		self.assertNotIn("<script>s", html)
		self.assertIn("&lt;script&gt;", html)
		self.assertNotIn("<b>P</b>", html)
		# additions/deductions and the per-m3 quantities are all zero: no column
		for label in ("ADDITIONS", "DEDUCTIONS", "TOTAL_LOADS", "TOTAL_VOLUME_M3"):
			self.assertNotIn(f">{label}<", html)
		self.assertIn(">CUSTOMER_RATE<", html)
		# only the cards net prints: not-invoiced is zero and ledger items stay on the screen report
		self.assertEqual(html.count('class="ess-k"'), 1)
		# the period is full dates: 1 Feb to 28 Feb 2026
		self.assertIn(frappe.utils.formatdate("2026-02-28"), html)
		self.assertIn('<td class="ess-c">1</td>', html)
		self.assertNotIn('<td class="ess-c">2</td>', html)
		self.assertIn(frappe._("Customer signature"), html)
		self.assertNotIn('class="ess-note"', html)

	def test_build_html_prints_loads_and_volume_of_a_per_m3_card(self):
		columns = self._columns(
			"label", "hours", "customer_rate", "customer_amount", "total_loads", "total_volume_m3", "net"
		)
		html = statement_pdf.build_html(
			frappe._dict({"company": "Co", "customer": "Cu", "from_month": "02", "from_year": 2026}),
			columns,
			self._rows(total_loads=4, total_volume_m3=72),
			[],
		)
		self.assertLess(html.index(">HOURS<"), html.index(">TOTAL_LOADS<"))
		self.assertLess(html.index(">TOTAL_LOADS<"), html.index(">TOTAL_VOLUME_M3<"))
		self.assertLess(html.index(">TOTAL_VOLUME_M3<"), html.index(">CUSTOMER_RATE<"))

	def test_build_html_follows_the_report_when_money_columns_are_withheld(self):
		# FR-178: the report sends no money column to a user who cannot read the card amounts
		html = statement_pdf.build_html(
			frappe._dict({"company": "Co", "customer": "Cu", "from_month": "02", "from_year": 2026}),
			self._columns("label", "first_date", "hours"),
			self._rows(),
			[],
		)
		self.assertNotIn('<td class="ess-num">5.00</td>', html)
		self.assertNotIn('<td class="ess-num">10.00</td>', html)

	def test_build_html_announces_drafts_and_a_missing_customer(self):
		rows = self._rows(label="C-1 " + frappe._("(Draft)"))
		html = statement_pdf.build_html(
			frappe._dict({"company": "Co", "from_month": "02", "from_year": 2026}),
			self._columns("label", "net"),
			rows,
			[],
		)
		self.assertIn(frappe.utils.escape_html(frappe._("Includes draft cards")), html)
		self.assertIn(frappe.utils.escape_html(frappe._("Select a customer to display the statement.")), html)

	def test_report_js_routes_only_this_report_to_the_server_pdf(self):
		with open(
			frappe.get_app_path(
				"card", "card", "report", "equipment_customer_statement", "equipment_customer_statement.js"
			),
			encoding="utf-8",
		) as f:
			js = f.read()
		self.assertIn(METHOD, js)
		self.assertIn('this.report_name !== "Equipment Customer Statement"', js)
		self.assertIn("return standard_pdf.call(this, print_settings);", js)
		self.assertNotIn("outerHTML", js)

	def test_report_js_routes_the_pdf_button_of_the_print_page_to_the_server_pdf(self):
		# frappe 16.60: the PDF button of the report print page (frappe.views.ReportPrintView.download_pdf) does not
		# call report.pdf_report; for a tree report it sends the browser HTML to wkhtmltopdf (issue 324)
		with open(
			frappe.get_app_path(
				"card", "card", "report", "equipment_customer_statement", "equipment_customer_statement.js"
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
		self.assertIn("{ filters, ...card_statement_print_choices(this.print_settings) },", js)
		self.assertIn('if (this.format && this.format.type === "jinja") return standard.call(this);', js)

	def test_print_page_pdf_function_is_the_same_in_both_statement_scripts(self):
		# the copy of the report opened first in a session is the one installed: the two must not drift
		def body(folder):
			with open(
				frappe.get_app_path("card", "card", "report", folder, folder + ".js"), encoding="utf-8"
			) as f:
				js = f.read()
			start = js.index("function card_statement_print_page_pdf(")
			return js[start : js.index("\n\t}\n", start)]

		self.assertEqual(body("equipment_customer_statement"), body("equipment_supplier_statement"))
		self.assertIn("if (!this.html) return;", body("equipment_customer_statement"))
