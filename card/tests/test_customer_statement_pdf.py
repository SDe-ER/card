# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""The PDF action and the data of the printed Equipment Customer Statement (issue #324, FR-206).

The server runs the report with the user's permissions, builds the page itself (never from browser
HTML) in the print language of the request and renders it with the Frappe Chrome PDF generator, which
shapes Arabic. Chrome is not started in tests: ``get_chrome_pdf`` is replaced and the HTML it receives
is checked. The ledger rules are checked on the rows of the owner-approved reference statement."""

import json
from datetime import date
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from card import statement_print
from card.card.report.equipment_customer_statement import statement_pdf
from card.tests.test_controllers import _ensure_masters

CHROME = "frappe.utils.pdf.get_chrome_pdf"
METHOD = "card.card.report.equipment_customer_statement.statement_pdf.download_pdf"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
JPEG = b"\xff\xd8\xff" + b"0" * 32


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

	def _html(self, **filters):
		with patch(CHROME, return_value=b"%PDF-1.4 test") as chrome:
			statement_pdf.download_pdf(self._filters(**filters))
		return chrome.call_args.args[1]

	# ---- the endpoint ----
	def test_endpoints_declare_their_methods(self):
		allowed = frappe.allowed_http_methods_for_whitelisted_func
		self.assertEqual(allowed[statement_pdf.download_pdf], ["POST"])
		self.assertEqual(allowed[statement_print.print_options], ["GET"])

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
		html, options = args[1], args[2]
		self.assertEqual(
			(options["page-size"], options["margin-left"], options["margin-right"]), ("A4", "0mm", "0mm")
		)
		# one style sheet for the print format and the PDF
		self.assertIn(statement_print.statement_style(), html)
		self.assertIn('<div class="cst"', html)
		self.assertIn('class="cst-end"', html)
		# the standard report print page: footer on every page with the page numbers
		self.assertIn('id="footer-html"', html)
		self.assertIn('class="page"', html)
		self.assertIn('class="topage"', html)
		self.assertNotIn("<script", html)
		self.assertNotIn("ERPNext", html)
		# one Access Log row, as the standard report PDF writes
		self.assertEqual(frappe.db.count("Access Log", log), logs_before + 1)

	def test_pdf_follows_the_print_language_of_the_request(self):
		english = self._html(print_language="en")
		arabic = self._html(print_language="ar")
		self.assertIn('<div class="cst" dir="ltr" lang="en">', english)
		self.assertIn("Customer Statement of Account – September 2026 Dues", english)
		self.assertIn('<html lang="en"', english)
		self.assertIn('<div class="cst" dir="rtl" lang="ar">', arabic)
		self.assertIn("كشف حساب عميل – مستحقات شهر سبتمبر 2026", arabic)
		self.assertIn('<html lang="ar" dir="rtl"', arabic)
		# the user's language is unchanged after the print
		self.assertEqual(frappe.local.lang, "en")
		# with no choice the print is in the user's language
		self.assertIn('lang="en"', self._html())
		self.assertEqual(statement_print.statement_language({"print_language": "xx"}), "en")

	def test_letter_head_choice_reaches_the_page(self):
		with (
			patch(
				"frappe.utils.print_format.render_letterhead_for_print",
				return_value={"header": "<b>HEAD</b>"},
			) as head,
			patch(CHROME, return_value=b"%PDF") as chrome,
		):
			statement_pdf.download_pdf(self._filters(), letterhead="LH-1")
			self.assertEqual(head.call_args.kwargs["letterhead"], "LH-1")
			self.assertIn("<b>HEAD</b>", chrome.call_args.args[1])
			self.assertNotIn("margin-top", chrome.call_args.args[2])
			head.reset_mock()
			statement_pdf.download_pdf(self._filters(), no_letterhead=1)
			head.assert_not_called()
			self.assertEqual(chrome.call_args.args[2]["margin-top"], "10mm")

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

	# ---- drafts ----
	def test_drafts_never_print_and_print_filters_stay_out_of_the_report(self):
		result = {"columns": [], "result": [], "report_summary": []}
		with (
			patch("frappe.desk.query_report.run", return_value=result) as run,
			patch("card.statement_print.may_stamp", return_value=True),
		):
			statement_print.customer_statement_data(
				frappe._dict(
					company=self.company,
					from_month="09",
					from_year=2026,
					include_draft=1,
					print_language="ar",
					stamp="stamp",
					include_attachments=1,
				),
				"en",
			)
		sent = json.loads(run.call_args.kwargs["filters"])
		self.assertEqual(sent["include_draft"], 0)
		for key in statement_print.PRINT_FILTERS:
			self.assertNotIn(key, sent)

	# ---- stamp ----
	def _stamp_settings(self, user):
		values = {
			"stamp_user": user,
			"stamp_image": "/private/files/s.png",
			"signature_image": "/private/files/g.png",
		}
		return patch(
			"card.settings.company_setting", side_effect=lambda company, fieldname: values.get(fieldname)
		)

	def test_only_the_authorized_user_may_stamp(self):
		other = self._user(["Card Manager", "Accounts Manager", "System Manager"])
		with self._stamp_settings(other), patch(CHROME) as chrome:
			# hidden option or not: the server refuses, also for the Administrator
			with self.assertRaises(frappe.PermissionError):
				statement_pdf.download_pdf(self._filters(stamp="stamp"))
			with self.assertRaises(frappe.PermissionError):
				statement_print.card_customer_statement(self._filters(stamp="stamp_signature"))
			chrome.assert_not_called()
			self.assertFalse(statement_print.print_options(self.company)["can_stamp"])
			frappe.set_user(other)
			self.assertTrue(statement_print.print_options(self.company)["can_stamp"])
		# no user named in Card Settings: nobody may stamp
		with self._stamp_settings(None), self.assertRaises(frappe.PermissionError):
			statement_print.stamp_for({"stamp": "stamp"}, self.company, "CST-1", "en")

	def test_authorized_stamp_prints_and_no_stamp_is_the_default(self):
		with (
			self._stamp_settings("Administrator"),
			patch("card.statement_print._file_content", return_value=PNG),
		):
			self.assertNotIn('class="cst-stamp"', self._html())
			self.assertNotIn('class="cst-stamp"', self._html(stamp="other"))
			stamped = self._html(stamp="stamp")
			self.assertIn('class="cst-stamp"', stamped)
			self.assertIn("data:image/png;base64,", stamped)
			self.assertNotIn('class="cst-signature"', stamped)
			self.assertNotIn("/private/files/s.png", stamped)
			self.assertIn('class="cst-signature"', self._html(stamp="stamp_signature"))
			# the placement differs between the two languages of the same statement
			arabic = statement_print.stamp_for({"stamp": "stamp"}, self.company, "CST-1", "ar")
			english = statement_print.stamp_for({"stamp": "stamp"}, self.company, "CST-1", "en")
			self.assertNotEqual(arabic["placement"], english["placement"])
		with (
			self._stamp_settings("Administrator"),
			patch("card.statement_print._file_content", return_value=None),
		):
			with self.assertRaises(frappe.ValidationError):
				statement_print.stamp_for({"stamp": "stamp"}, self.company, "CST-1", "en")

	def test_stamp_settings_need_a_system_manager_and_a_private_image(self):
		settings = frappe.get_doc("Card Settings")
		row = settings.append("company_settings", {"company": self.company})
		row.stamp_user = "Administrator"
		settings.flags.card_hidden_names = set()
		with patch.object(type(settings), "get_doc_before_save", return_value=None):
			with patch("frappe.get_roles", return_value=["Accounts Manager"]):
				with self.assertRaises(frappe.PermissionError):
					settings._validate_statement_stamp()
			settings._validate_statement_stamp()
			row.stamp_image = "/files/public.png"
			with self.assertRaises(frappe.ValidationError):
				settings._validate_statement_stamp()

	# ---- attachments ----
	def test_attachments_are_the_latest_image_of_each_permitted_card(self):
		files = {
			"C-1": [
				frappe._dict(name="F3", file_name="notes.pdf"),
				frappe._dict(name="F2", file_name="C-1_v2.JPG"),
				frappe._dict(name="F1", file_name="C-1.jpg"),
			],
			"C-2": [frappe._dict(name="F4", file_name="C-2.png")],
			"C-3": [frappe._dict(name="F5", file_name="C-3.jpg")],
			"C-4": [],
		}
		content = {"F1": JPEG, "F2": JPEG + b"v2", "F4": PNG, "F5": JPEG}
		calls = []

		def get_all(doctype, filters=None, **kw):
			self.assertEqual(doctype, "File")
			self.assertEqual(kw["order_by"], "creation desc")
			calls.append(filters["attached_to_name"])
			return files[filters["attached_to_name"]]

		cards = [{"name": name} for name in ("C-1", "C-2", "C-3", "C-4")]
		with (
			patch("card.statement_print.frappe.get_all", side_effect=get_all),
			patch("card.statement_print._raw_content", side_effect=lambda name: content.get(name)),
			# the user may not read C-3: its image never reaches the page
			patch(
				"card.statement_print.frappe.has_permission", side_effect=lambda dt, ptype, doc: doc != "C-3"
			),
		):
			count = statement_print._attach_images(cards)
		self.assertEqual(count, 2)
		self.assertEqual(calls, ["C-1", "C-2", "C-4"])
		self.assertEqual(
			cards[0]["image"], statement_print.data_uri(JPEG + b"v2")
		)  # the newest image, not the PDF
		self.assertTrue(cards[1]["image"].startswith("data:image/png;base64,"))
		self.assertNotIn("image", cards[2])
		self.assertNotIn("image", cards[3])
		self.assertIsNone(statement_print.data_uri(b"%PDF-1.4"))
		self.assertIsNone(statement_print.data_uri(b"<svg onload=alert(1)>"))

	# ---- the ledger of the statement ----
	def _reference_ledger(self, cash=True):
		october = ("EOMC-2026-10-0293-2", "EOMC-2026-10-0300-2", "EOMC-2026-10-0301-2")
		invoice, receipt = "ACC-SINV-2026-00028", "ACC-JV-2026-05338"

		def get_all(doctype, filters=None, **kw):
			rows = []
			if doctype == "GL Entry":
				self.assertEqual(
					(filters["party_type"], filters["party"], filters["is_cancelled"]),
					("Customer", "CUST", 0),
				)
				if filters["posting_date"][0] == "between":
					rows = [
						dict(
							posting_date="2026-11-23",
							voucher_type="Journal Entry",
							voucher_no=receipt,
							debit=0,
							credit=57000,
						),
						dict(
							posting_date="2026-11-25",
							voucher_type="Sales Invoice",
							voucher_no=invoice,
							debit=65550,
							credit=0,
						),
					]
			elif doctype == "GL Posting Log":
				self.assertEqual(filters["status"], "Submitted")
				rows = [dict(name="LOG", posting_doc=invoice)]
			elif doctype == "GL Posting Source":
				rows = [dict(parent="LOG", source_name=name) for name in october]
			elif doctype == "Card Monthly Card":
				rows = [dict(name=name, to_date="2026-10-31") for name in october]
			elif doctype == "Sales Invoice":
				rows = [
					dict(
						name=invoice,
						is_return=0,
						is_debit_note=0,
						return_against=None,
						posting_date="2026-11-25",
					)
				]
			elif doctype == "Payment Ledger Entry":
				self.assertEqual(filters["delinked"], 0)
				rows = [
					dict(
						against_voucher_type="Sales Invoice",
						against_voucher_no=invoice,
						voucher_no=receipt,
						posting_date="2026-11-23",
						amount=-57000,
					),
					dict(
						against_voucher_type="Sales Invoice",
						against_voucher_no=invoice,
						voucher_no=invoice,
						posting_date="2026-11-25",
						amount=65550,
					),
				]
			elif doctype == "Journal Entry Account":
				rows = [dict(parent=receipt, account="OTHER SIDE")]
			elif doctype == "Account":
				self.assertEqual(filters["root_type"], ["in", ["Income", "Expense"]])
				rows = [] if cash else [dict(name="OTHER SIDE")]
			if kw.get("pluck"):
				return [row[kw["pluck"]] for row in rows]
			return [frappe._dict(row) for row in rows]

		return get_all

	def test_ledger_of_the_reference_statement(self):
		cards = [
			{"name": f"EOMC-2026-11-{n}", "year": 2026, "month": 11, "end": date(2026, 11, 30), "net": net}
			for n, net in (
				("0691", 62187.5),
				("0692", 65812.5),
				("0693", 66562.5),
				("0694", 47250),
				("0695", 17500),
				("0696", 12250),
				("0709", 2500),
				("0710", 2500),
			)
		]
		with patch("card.statement_print.frappe.get_all", side_effect=self._reference_ledger()):
			ledger = statement_print._customer_ledger(
				"CO", "CUST", date(2026, 11, 1), date(2026, 11, 30), cards
			)
		self.assertEqual(ledger["opening"], 0)
		self.assertEqual(
			[(m["type"], m["doc_no"], m["debit"], m["credit"], m["period"]) for m in ledger["movements"]],
			[
				# a journal entry that credits the customer and touches no income or expense account is a receipt
				("receipt", "ACC-JV-2026-05338", 0, 57000, None),
				# the invoice was linked to the October cards: that is its service period
				("invoice", "ACC-SINV-2026-00028", 65550, 0, (2026, 10)),
			],
		)
		# the eight November cards have no submitted invoice: they are the dues of the period
		self.assertEqual(len(ledger["dues"]), 1)
		self.assertEqual(
			(ledger["dues"][0]["year"], ledger["dues"][0]["month"], ledger["dues"][0]["net"]),
			(2026, 11, 276562.5),
		)
		self.assertEqual(
			ledger["open_items"],
			[
				{
					"doc_no": "ACC-SINV-2026-00028",
					"amount": 8550,
					"base_date": date(2026, 10, 31),
					"period": (2026, 10),
				}
			],
		)

	def test_an_invoiced_card_is_not_due_again(self):
		get_all = self._reference_ledger()
		cards = [
			{
				"name": "EOMC-2026-10-0293-2",
				"year": 2026,
				"month": 10,
				"end": date(2026, 10, 31),
				"net": 19000,
			},
			{"name": "EOMC-2026-10-0999", "year": 2026, "month": 10, "end": date(2026, 10, 31), "net": 500},
		]
		with patch("card.statement_print.frappe.get_all", side_effect=get_all):
			ledger = statement_print._customer_ledger(
				"CO", "CUST", date(2026, 10, 1), date(2026, 11, 30), cards
			)
		self.assertEqual([(d["month"], d["net"]) for d in ledger["dues"]], [(10, 500)])

	def test_movement_types(self):
		invoice = frappe._dict(is_return=0, is_debit_note=0)
		kind = statement_print._movement_type
		self.assertEqual(kind("Sales Invoice", 100, invoice), "invoice")
		self.assertEqual(kind("Sales Invoice", -100, frappe._dict(is_return=1)), "credit_note")
		self.assertEqual(kind("Sales Invoice", 100, frappe._dict(is_return=0, is_debit_note=1)), "debit_note")
		self.assertEqual(kind("Payment Entry", -100, None), "receipt")
		self.assertEqual(kind("Payment Entry", 100, None), "refund")
		# a journal entry is a receipt only when it settles money: a write-off is not a payment
		self.assertEqual(kind("Journal Entry", -100, None), "journal")
		self.assertEqual(kind("Journal Entry", -100, None, True), "receipt")
		self.assertEqual(kind("Journal Entry", 100, None), "journal")

	def test_a_write_off_journal_is_not_a_receipt(self):
		with patch("card.statement_print.frappe.get_all", side_effect=self._reference_ledger(cash=False)):
			ledger = statement_print._customer_ledger("CO", "CUST", date(2026, 11, 1), date(2026, 11, 30), [])
		self.assertEqual(ledger["movements"][0]["type"], "journal")

	def test_cards_invoiced_after_the_period_stay_dues(self):
		# the invoice of the October cards is posted on 25 November: an October statement still owes them
		cards = [
			{
				"name": "EOMC-2026-10-0293-2",
				"year": 2026,
				"month": 10,
				"end": date(2026, 10, 31),
				"net": 19000,
			}
		]
		with patch("card.statement_print.frappe.get_all", side_effect=self._reference_ledger()):
			october = statement_print._customer_ledger(
				"CO", "CUST", date(2026, 10, 1), date(2026, 10, 31), cards
			)
			november = statement_print._customer_ledger(
				"CO", "CUST", date(2026, 10, 1), date(2026, 11, 30), cards
			)
		self.assertEqual([d["net"] for d in october["dues"]], [19000])
		self.assertEqual(november["dues"], [])

	def test_vat_rate_comes_from_the_sales_tax_template(self):
		with (
			patch("card.settings.company_setting", return_value="TPL"),
			patch("card.gl.masters._single_template_rate", return_value=5) as rate,
		):
			self.assertEqual(statement_print.sales_vat_rate("CO"), 5)
			self.assertEqual(rate.call_args.args, ("TPL", "Sales Taxes and Charges"))
		# a template with no positive rate is 0%; with no template the statement prints no VAT line
		with (
			patch("card.settings.company_setting", return_value="TPL"),
			patch("card.gl.masters._single_template_rate", return_value=None),
		):
			self.assertEqual(statement_print.sales_vat_rate("CO"), 0)
		with patch("card.settings.company_setting", return_value=None):
			self.assertIsNone(statement_print.sales_vat_rate("CO"))

	def test_attachments_can_be_turned_off(self):
		result = {"columns": [], "result": [], "report_summary": []}
		card = {"name": "C-1", "equipment": "E", "equipment_name": "E", "project_name": "", "net": 0}
		for value, expected in (("no", 0), (0, 0), (None, 1), ("", 1), (1, 1)):
			filters = frappe._dict(company=self.company, from_month="09", from_year=2026)
			if value is not None:
				filters.include_attachments = value
			with (
				patch("frappe.desk.query_report.run", return_value=result),
				patch("card.statement_print._customer_cards", return_value=[dict(card)]),
				patch("card.statement_print._customer_identity", return_value={}),
				patch("card.statement_print._attach_images", return_value=1) as attach,
			):
				statement_print.customer_statement_data(filters, "en")
			self.assertEqual(attach.call_count, expected, value)

	def test_contract_number_needs_every_equipment(self):
		cards = [
			{"equipment": "E1", "project_name": "P"},
			{"equipment": "E2", "project_name": "P"},
		]
		for stored, expected in (
			(["C-17", "C-17"], "C-17"),
			(["C-17", None], ""),
			(["C-17", "C-18"], ""),
			([None, None], ""),
		):
			with (
				patch("card.statement_print.frappe.get_all", return_value=stored),
				patch("card.statement_print.frappe.db.get_value", return_value=None),
			):
				self.assertEqual(
					statement_print._customer_identity("X", cards, "en")["contract_no"], expected
				)

	def test_statement_number_is_stable(self):
		first = statement_print.statement_number("CST", "Customer A", "Co", date(2026, 11, 1))
		self.assertRegex(first, r"^CST-2026-11-\d{4}$")
		self.assertEqual(
			first, statement_print.statement_number("CST", "Customer A", "Co", date(2026, 11, 1))
		)
		self.assertNotEqual(
			first, statement_print.statement_number("CST", "Customer B", "Co", date(2026, 11, 1))
		)

	def test_statement_number_of_a_longer_period(self):
		first = statement_print.statement_number("CST", "Customer A", "Co", date(2026, 11, 1))
		# the statement of one month keeps its number; a statement of several months has its own
		one = statement_print.statement_number(
			"CST", "Customer A", "Co", date(2026, 11, 1), date(2026, 11, 30)
		)
		many = statement_print.statement_number(
			"CST", "Customer A", "Co", date(2026, 11, 1), date(2027, 1, 31)
		)
		self.assertEqual(one, first)
		self.assertNotEqual(many, first)

	# ---- the report script ----
	def _js(self, folder="equipment_customer_statement"):
		return frappe.read_file(frappe.get_app_path("card", "card", "report", folder, folder + ".js"))

	def test_report_js_routes_only_this_report_to_the_server_pdf(self):
		js = self._js()
		self.assertIn(METHOD, js)
		self.assertIn('this.report_name !== "Equipment Customer Statement"', js)
		self.assertIn("return standard_pdf.call(this, print_settings);", js)
		self.assertNotIn("outerHTML", js)

	def test_report_js_routes_the_pdf_button_of_the_print_page_to_the_server_pdf(self):
		# frappe 16.60: the PDF button of the report print page (frappe.views.ReportPrintView.download_pdf) does not
		# call report.pdf_report; for a tree report it sends the browser HTML to wkhtmltopdf (issue 324)
		js = self._js()
		self.assertIn("frappe.views.ReportPrintView", js)
		self.assertIn("View.prototype.download_pdf = function ()", js)
		self.assertIn("frappe.card_statement_pdf_routes[report_name] = method;", js)
		self.assertEqual(js.count("card_statement_print_page_pdf("), 2)  # the function and its one call
		# every other report keeps the standard button
		self.assertIn("if (!route) return standard.call(this);", js)
		# the class is loaded with the print page, after the report script: the patch is applied before any click
		self.assertIn('document.addEventListener("click", patch, true);', js)
		# only the filters and the Letter Head choice are sent: never HTML
		self.assertIn("card_statement_pdf_args(filters, this.print_settings)", js)
		self.assertIn("const args = { filters };", js)

	def test_shared_functions_are_the_same_in_both_statement_scripts(self):
		# the copy of the report opened first in a session is the one installed: the two must not drift
		def body(folder, name):
			js = self._js(folder)
			start = js.index(f"function {name}(")
			return js[start : js.index("\n\t}\n", start)]

		for name in (
			"card_statement_print_page_pdf",
			"card_statement_pdf_args",
			"card_statement_stamp_option",
		):
			self.assertEqual(
				body("equipment_customer_statement", name), body("equipment_supplier_statement", name), name
			)
		self.assertIn(
			"if (!this.html) return;", body("equipment_customer_statement", "card_statement_print_page_pdf")
		)
