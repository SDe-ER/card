# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""The printed Equipment Supplier Statement (FR-089, FR-206): a standard Jinja report print format
whose page is built on the server, in the visual system it shares with the customer statement. The
supplier's own rows, totals and payment rules stay in its ``statement_pdf`` module."""

import re

import frappe
from frappe.tests import IntegrationTestCase

from card import statement_print
from card.card.report.equipment_supplier_statement import statement_pdf

PRINT_FORMAT = "Equipment Supplier Statement A4"
REPORT = "Equipment Supplier Statement"
FILTERS = {"company": "Co", "supplier": "Supplier S", "from_month": "02", "from_year": 2026}


def _columns(*fieldnames):
	return [{"fieldname": f, "label": f.upper()} for f in fieldnames]


def _rows():
	return [
		{"row_id": "P|x", "indent": 0, "label": "Project", "net": 30},
		{"row_id": "E", "parent_row": "P|x", "indent": 1, "label": "EQ", "net": 30},
		{
			"row_id": "C1",
			"parent_row": "E",
			"indent": 2,
			"label": "C-1",
			"card": "C-1",
			"shift": "نهاري",
			"hours": 8,
			"net": 10,
		},
		{
			"row_id": "C2",
			"parent_row": "E",
			"indent": 2,
			"label": "C-2",
			"card": "C-2",
			"shift": "ليلي",
			"hours": 16,
			"net": 20,
		},
		{"row_id": "TOTAL", "indent": 0, "label": "T", "net": 30},
	]


class TestSupplierStatementPrint(IntegrationTestCase):
	def test_print_format_is_a_standard_jinja_report_format(self):
		pf = frappe.get_doc("Print Format", PRINT_FORMAT)
		self.assertEqual(
			(pf.standard, pf.print_format_for, pf.report, pf.print_format_type, pf.module),
			("Yes", "Report", REPORT, "Jinja", "Card"),
		)
		self.assertEqual(pf.html.strip(), "{{ card_supplier_statement(filters) | safe }}")
		self.assertIn("card.statement_print.card_supplier_statement", frappe.get_hooks("jinja")["methods"])

	def test_report_preselects_the_format_and_offers_the_print_options(self):
		js = frappe.read_file(
			frappe.get_app_path(
				"card", "card", "report", "equipment_supplier_statement", "equipment_supplier_statement.js"
			)
		)
		self.assertIn(f'report.report_doc.default_print_format = "{PRINT_FORMAT}"', js)
		for fieldname in ("print_language", "stamp"):
			self.assertIn(f'fieldname: "{fieldname}"', js)
		# the reference timesheets are attached to the customer statement only
		self.assertNotIn("include_attachments", js)

	def test_same_visual_system_as_the_customer_statement(self):
		model = statement_pdf.build_model(
			frappe._dict(FILTERS), _columns("label", "hours", "net"), _rows(), None, [], "en"
		)
		self.assertEqual(model["title"], "Supplier Statement of Account – February 2026")
		self.assertEqual(model["subtitle"], "كشف حساب مورد – فبراير 2026")
		self.assertRegex(model["statement_no"], r"^SST-2026-02-\d{4}$")
		self.assertEqual(
			model["signs"], ["Accountant", "Finance Manager", "Supplier Acceptance (Signature & Stamp)"]
		)
		kinds = [row["kind"] for row in model["sections"][0]["rows"]]
		self.assertEqual(kinds, ["group", "sub", "plain", "plain", "total"])
		# every card is numbered, with its shift in the print language
		cells = [row["cells"][:2] for row in model["sections"][0]["rows"]]
		self.assertEqual(cells[2], [1, "C-1 — Day"])
		self.assertEqual(cells[3], [2, "C-2 — Night"])
		self.assertAlmostEqual(sum(c[2] for c in model["sections"][0]["columns"]), 100, places=1)
		html = statement_pdf.build_html(FILTERS, _columns("label", "hours", "net"), _rows(), None, [])
		self.assertIn(statement_print.statement_style(), html)
		self.assertIn('<div class="cst" dir="ltr" lang="en">', html)
		self.assertIn('<tr class="cst-group">', html)
		self.assertIn('<tr class="cst-total">', html)

	def test_owned_equipment_statement_has_no_supplier_signature(self):
		model = statement_pdf.build_model(
			frappe._dict(FILTERS, statement_type="معدات ملك"),
			_columns("label", "hours"),
			_rows(),
			None,
			[],
			"en",
		)
		self.assertEqual(model["signs"], ["Accountant", "Finance Manager"])
		self.assertIn("Owned equipment", [row[1] for row in model["grid"]])
		self.assertNotIn("NET", [c[0] for c in model["sections"][0]["columns"]])

	def test_language_switches_the_whole_page(self):
		summary = [{"key": "net_cards", "label": "n", "value": 30, "datatype": "Currency"}]
		arabic = statement_pdf.build_html(
			dict(FILTERS, print_language="ar"), _columns("label", "hours", "net"), _rows(), None, summary
		)
		self.assertIn('<div class="cst" dir="rtl" lang="ar">', arabic)
		self.assertIn("كشف حساب مورد – فبراير 2026", arabic)
		self.assertIn("C-1 — نهاري", arabic)
		self.assertIn("المدير المالي", arabic)
		self.assertEqual(frappe.local.lang, "en")

	def test_printed_totals_are_a_short_statement(self):
		summary = [
			{"key": "net_cards", "label": "n", "value": 30, "datatype": "Currency"},
			{"key": "not_invoiced", "label": "x", "value": 12, "datatype": "Currency"},
			{"key": "closing", "label": "ledger", "value": 99, "datatype": "Currency"},
		]
		second = [dict(item, label="second " + item["label"]) for item in summary]
		model = statement_pdf.build_model(
			frappe._dict(FILTERS), _columns("label", "hours", "net"), _rows(), None, summary, "en", second
		)
		totals = model["sections"][0]["totals"]
		# the cards net and what is not invoiced yet; reconciliation and ledger items stay on the screen
		self.assertEqual(len(totals), 2)
		self.assertEqual([t[3] for t in totals], [False, True])
		self.assertEqual(totals[0][0], frappe._("Cards net for the period"))
		source = frappe.read_file(
			frappe.get_app_path(
				"card", "card", "report", "equipment_supplier_statement", "equipment_supplier_statement.py"
			)
		)
		for key in ("net_cards", "not_invoiced", "equipment", "days", "hours"):
			self.assertIn(f'"key": "{key}"', source)

	def test_range_statement_prints_its_balance_lines_and_payments(self):
		summary = [
			{"key": "previous_due", "label": "prev", "value": 5},
			{"key": "period_net", "label": "net", "value": 30},
			{"key": "period_vat", "label": "vat", "value": 0},
			{"key": "period_paid", "label": "paid", "value": 10},
			{"key": "current_due", "label": "due", "value": 25},
			{"key": "unallocated_paid", "label": "loose", "value": 7},
		]
		rows = [
			*_rows(),
			{
				"row_id": "PAY",
				"parent_row": "E",
				"payment": 1,
				"posting_date": "2026-02-10",
				"voucher_no": "JV-1",
				"remarks": "<i>r</i>",
				"net": 10,
			},
		]
		model = statement_pdf.build_model(
			frappe._dict(FILTERS, from_date="2026-02-01", to_date="2026-02-15"),
			_columns("label", "hours", "net"),
			rows,
			None,
			summary,
			"en",
		)
		# zero VAT is hidden; the current due is the strong last line and the highlighted header value
		self.assertEqual([t[0] for t in model["sections"][0]["totals"]], ["prev", "net", "paid", "due"])
		self.assertEqual(model["grid"][-1][4], 2)
		self.assertEqual(model["sections"][0]["notes"], ["loose: " + statement_pdf._num(7)])
		self.assertEqual(model["sections"][1]["rows"][0]["cells"][2:4], ["JV-1", "<i>r</i>"])
		self.assertEqual(len(model["sections"][0]["rows"]), 5)  # the payment is not a work row
		self.assertIn("2026-02-15", model["title"])
		html = statement_pdf.build_html(
			dict(FILTERS, from_date="2026-02-01", to_date="2026-02-15"),
			_columns("label", "hours", "net"),
			rows,
			None,
			summary,
		)
		self.assertNotIn("<i>r</i>", html)

	def test_new_strings_are_translated(self):
		with open(frappe.get_app_path("card", "locale", "ar.po"), encoding="utf-8") as f:
			po = f.read()
		for msgid in (
			"Statement type",
			"Owned equipment",
			"Includes draft cards",
			"Cards net for the period",
			"Work done not yet invoiced (before VAT)",
			"Payments in the period",
			"You are not permitted to put the company stamp on a print.",
			"Only a System Manager changes the statement stamp settings.",
		):
			self.assertRegex(po, rf'msgid "{re.escape(msgid)}"\nmsgstr "[^"]+"')
