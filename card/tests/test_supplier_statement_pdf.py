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

from card.card.report.equipment_supplier_statement import statement_pdf
from card.statement_print import print_choices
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
		day = self._card("A", [8, 8], "نهاري")
		night = self._card("B", [6], "ليلي")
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
		# every card is listed and numbered; its shift has its own column, not a suffix of the card number
		for card in (day, night):
			self.assertIn(f'<td class="ess-t">{card.name}</td>', html)
			self.assertNotIn(card.name + " — ", html)
		# the Shift column is filled on every row: the project, two equipment, two cards and the total
		self.assertEqual(html.count('<td class="ess-s">'), 6)
		self.assertNotIn('<td class="ess-s"></td>', html)
		both = frappe._("نهاري") + " + " + frappe._("ليلي")
		self.assertEqual(html.count(f'<td class="ess-s">{both}</td>'), 2)
		self.assertIn('<td class="ess-c">1</td>', html)
		self.assertIn('<td class="ess-c">2</td>', html)
		self.assertIn('<div class="ess-end">', html)
		self.assertNotIn("<script", html)

	def test_every_row_level_carries_its_shifts(self):
		from card.card.report.equipment_supplier_statement.equipment_supplier_statement import execute

		day = self._card("A", [8, 8], "نهاري")
		night = self._card("B", [6], "ليلي")
		columns, rows, *_rest = execute(frappe._dict(json.loads(self._filters())))
		self.assertIn("shift", [c["fieldname"] for c in columns])
		rows = [r for r in rows if r and not r.get("payment")]
		by_card = {r["card"]: r for r in rows if r.get("card")}
		self.assertEqual(by_card[day.name]["shift"], "نهاري")
		self.assertEqual(by_card[night.name]["shift"], "ليلي")
		equipment_rows = {r["equipment"]: r for r in rows if r.get("indent") == 1 and not r.get("card")}
		self.assertEqual(equipment_rows[day.equipment]["shift"], "نهاري")
		self.assertEqual(equipment_rows[night.equipment]["shift"], "ليلي")
		# the project and the grand total aggregate both shifts, day first
		for row in rows:
			if not row.get("indent") and not row.get("card"):
				self.assertEqual(row["shift"], "نهاري + ليلي", row["row_id"])
		self.assertTrue(all(r.get("shift") for r in rows))

	def test_english_print_shows_day_and_night(self):
		columns = [{"fieldname": f, "label": f.upper()} for f in ("label", "shift", "hours", "net")]
		both = "نهاري + ليلي"
		rows = [
			{"row_id": "P|x", "indent": 0, "label": "P", "shift": both, "net": 10},
			{"row_id": "E", "parent_row": "P|x", "indent": 1, "label": "EQ", "shift": both, "net": 10},
			{"row_id": "C1", "parent_row": "E", "indent": 2, "label": "C-1", "card": "C-1", "shift": "نهاري"},
			{"row_id": "C2", "parent_row": "E", "indent": 2, "label": "C-2", "card": "C-2", "shift": "ليلي"},
			{"row_id": "TOTAL", "indent": 0, "label": "T", "shift": both, "net": 10},
		]
		filters = frappe._dict({"company": "Co", "supplier": "S", "from_month": "02", "from_year": 2026})
		lang = frappe.local.lang
		try:
			frappe.local.lang = "en"
			html = statement_pdf.build_html(filters, columns, rows, None, [])
		finally:
			frappe.local.lang = lang
		self.assertIn(">SHIFT</th>", html)
		self.assertEqual(html.count('<td class="ess-s">Day + Night</td>'), 3)
		self.assertEqual(html.count('<td class="ess-s">Day</td>'), 1)
		self.assertEqual(html.count('<td class="ess-s">Night</td>'), 1)
		self.assertNotIn("نهاري", html)
		self.assertNotIn("ليلي", html)
		self.assertNotIn("C-1 — ", html)

	def test_optional_columns_print_only_when_a_row_has_a_value(self):
		shown = statement_pdf._shown_fields
		names = lambda rows: [f[0] for f in shown(statement_pdf.MONEY_FIELDS, rows)]  # noqa: E731
		mandatory = ["label", "first_date", "last_date", "working_days", "hours", "amount", "net"]
		# no optional value at all: only the mandatory columns, sharing the full width
		self.assertEqual(names([{"hours": 8, "amount": 10, "net": 10}]), mandatory)
		for empty in (None, "", 0, 0.0, "0", "0.00"):
			row = {"shift": empty, "hourly_rate": empty, "additions": empty, "deductions": empty}
			self.assertEqual(names([row]), mandatory, repr(empty))
		# each optional column joins when one row has a value: a text for the shift, a number for the others
		full = {"shift": "ليلي", "stopped_hours": 2, "hourly_rate": 75, "additions": 5, "deductions": 1}
		for fieldname, value in full.items():
			self.assertIn(fieldname, names([{}, {fieldname: value}]), fieldname)
			self.assertEqual(len(names([{}, {fieldname: value}])), len(mandatory) + 1)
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
				"hourly_rate",
				"amount",
				"additions",
				"deductions",
				"net",
			],
		)
		for rows in ([{}], [full]):
			self.assertAlmostEqual(sum(f[1] for f in shown(statement_pdf.MONEY_FIELDS, rows)), 97, places=0)
		# the owned-equipment layout: the shift is its only optional column
		owned = lambda rows: [f[0] for f in shown(statement_pdf.OWNED_FIELDS, rows)]  # noqa: E731
		self.assertEqual(owned([{}]), ["label", "first_date", "last_date", "working_days", "hours"])
		self.assertIn("shift", owned([{"shift": "نهاري"}]))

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
		self.assertIn("ess-note", chrome.call_args.args[1])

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
		self.assertEqual(html.count('class="ess-k"'), 1)
		# the period is full dates: 1 Feb to 28 Feb 2026
		self.assertIn(frappe.utils.formatdate("2026-02-28"), html)
		self.assertIn('<td class="ess-c">1</td>', html)
		self.assertNotIn('<td class="ess-c">2</td>', html)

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
		self.assertIn("{ filters, ...card_statement_print_choices(this.print_settings) },", js)
		self.assertIn('if (this.format && this.format.type === "jinja") return standard.call(this);', js)
