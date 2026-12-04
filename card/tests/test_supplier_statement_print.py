# Copyright (c) 2026, SDCE and contributors
# For license information, please see LICENSE
"""The A4 print of the Equipment Supplier Statement: one layout for both print
paths (the report's html template and the standard Report Print Format the PDF
dialog pre-selects)."""

import re

import frappe
from frappe.tests import IntegrationTestCase

REPORT = "Equipment Supplier Statement"
PRINT_FORMAT = "Equipment Supplier Statement A4"
REPORT_DIR = ("card", "report", "equipment_supplier_statement")


def _read(*parts):
	with open(frappe.get_app_path("card", *parts), encoding="utf-8") as f:
		return f.read().replace("\r\n", "\n")


class TestSupplierStatementPrint(IntegrationTestCase):
	def test_print_format_is_a_standard_report_format(self):
		pf = frappe.get_doc("Print Format", PRINT_FORMAT)
		self.assertEqual(
			(pf.print_format_for, pf.report, pf.print_format_type, pf.standard, pf.disabled),
			("Report", REPORT, "JS", "Yes", 0),
		)

	def test_both_print_paths_use_the_same_layout(self):
		template = _read(*REPORT_DIR, "equipment_supplier_statement.html")
		self.assertEqual(
			frappe.db.get_value("Print Format", PRINT_FORMAT, "html").replace("\r\n", "\n"), template
		)
		shipped = _read(
			"card", "print_format", "equipment_supplier_statement_a4", "equipment_supplier_statement_a4.json"
		)
		self.assertEqual(frappe.parse_json(shipped)["html"], template)

		from frappe.desk.query_report import get_print_format_data

		self.assertEqual(get_print_format_data(PRINT_FORMAT)["html"].replace("\r\n", "\n"), template)

	def test_report_preselects_the_format(self):
		js = _read(*REPORT_DIR, "equipment_supplier_statement.js")
		self.assertIn(f'report.report_doc.default_print_format = "{PRINT_FORMAT}"', js)

	def test_template_escapes_text_and_has_no_line_comments_in_code(self):
		template = _read(*REPORT_DIR, "equipment_supplier_statement.html")
		# the microtemplate compiler joins lines, so a // comment would swallow the rest of the code block
		for block in re.findall(r"{%(?!=)(.*?)%}", template, flags=re.S):
			self.assertNotRegex(block, r"(?<![:\"])//")
		for field in (
			"filters.company",
			"filters.supplier",
			"statement_type",
			"item.label",
			"String(raw.message)",
		):
			self.assertIn(f"esc({field}", template)
		self.assertIn("size: A4 portrait", template)

	def test_font_wins_over_site_print_style_and_pdf_shapes_arabic(self):
		template = _read(*REPORT_DIR, "equipment_supplier_statement.html")
		# a site print style may set ".print-format *" font-family with !important: the statement's own rule must be
		# !important and more specific, so the browser print keeps Noto Sans Arabic
		rule = re.search(r"([^{}]+)\{\s*font-family:\s*([^;}]+);\s*\}", template.split("<style>")[1])
		self.assertIsNotNone(rule)
		selectors = [s.strip() for s in rule.group(1).strip().splitlines()[-1].split(",")]
		self.assertIn(".print-format .ess *", selectors)
		self.assertIn(".ess *", selectors)
		self.assertTrue(rule.group(2).startswith('"Noto Sans Arabic", "Card Noto Arabic"'))
		self.assertTrue(rule.group(2).rstrip().endswith("!important"))

	def test_one_portrait_page_with_level_signatures(self):
		template = _read(*REPORT_DIR, "equipment_supplier_statement.html")
		self.assertIn("@page { size: A4 portrait; margin: 10mm; }", template)
		# the signatures and the issued-by line stay together, after the totals, on one level
		self.assertLess(template.index('<div class="ess-end">'), template.index('class="ess-signs"'))
		self.assertLess(template.index('class="ess-issued"'), template.rindex("</div>\n</div>"))
		self.assertRegex(template, r"\.ess \.ess-end \{[^}]*break-inside: avoid;")
		self.assertRegex(template, r"\.ess \.ess-signs td \{[^}]*vertical-align: top;")

	def test_totals_table_follows_the_rows_and_no_css_variables(self):
		template = _read(*REPORT_DIR, "equipment_supplier_statement.html")
		# the summary figures print as a "Totals" table after the rows, before the signatures
		self.assertLess(template.index('class="ess-rows"'), template.index('class="ess-totals"'))
		self.assertLess(template.index('class="ess-totals"'), template.index('class="ess-signs"'))
		# wkhtmltopdf (old QtWebKit) drops CSS custom properties and cannot shape Arabic from webfonts
		self.assertNotIn("var(--", template)
		self.assertNotIn("@import", template)
		# owner 2026-11-09: no equipment number, rate type or rate column in the print; widths fill the A4 width
		# owner 2026-12-02: every optional column is hidden when no row has a value (text or number)
		self.assertIn("var optional = { shift: 1, hourly_rate: 1, additions: 1, deductions: 1 };", template)
		self.assertIn("if (filled(rows[r][fieldname])) return true;", template)
		# owner 2026-12-02: portrait unless the print page asks for landscape; the report has no such filter
		self.assertIn("@page { size: A4 portrait; margin: 10mm; }", template)
		self.assertNotIn("filters.orientation", template)
		# owner 2026-12-02: on the screen the shift shows in the user's language at every row level, and the
		# Hours label has its own translation (the plain word is not a CARD string)
		screen = _read(*REPORT_DIR, "equipment_supplier_statement.js")
		self.assertIn('if (column.fieldname === "shift" && value)', screen)
		self.assertIn(".map((s) => __(s))", screen)
		self.assertIn(
			'_("Hours", context="Equipment Supplier Statement")',
			_read(*REPORT_DIR, "equipment_supplier_statement.py"),
		)
		self.assertIn(
			'msgctxt "Equipment Supplier Statement"\nmsgid "Hours"\nmsgstr "الساعات"\n',
			_read("locale", "ar.po"),
		)
		# code review F1: the PDF dialog always opens on "Landscape", so its orientation is no choice and never
		# reaches the server (the portrait A4 statement stays portrait); the print page sends its own orientation
		self.assertIn(
			"function card_statement_print_choices(print_settings, with_orientation = true) {", screen
		)
		self.assertIn("if (with_orientation && s.orientation) choices.orientation = s.orientation;", screen)
		self.assertIn("{ filters, ...card_statement_print_choices(print_settings, false) },", screen)
		# the Arabic filter value is printed in the user's language
		self.assertIn('__("Owned equipment")', template)
		# owner 2026-12-02: the shift has its own column in both layouts, no suffix on the card number
		self.assertEqual(template.count('["shift", '), 2)
		self.assertNotIn("row.card && row.shift", template)
		for field in ("equipment", "rate_type", "rate"):
			# a column entry is ["<fieldname>", <width>, ...]; the totals key lists are plain names
			self.assertNotRegex(template, r'\["' + field + r'", \d')
		for widths in re.findall(r"\? (\[\[.*?\]\])\n\t\t: (\[\[.*?\]\]);", template, flags=re.S)[0]:
			self.assertAlmostEqual(sum(float(w) for w in re.findall(r"\[\"\w+\", ([\d.]+)", widths)) + 3, 100)

	def test_printed_totals_are_a_short_statement(self):
		# owner 2026-11-09: the printed totals come from the cards of the period;
		# the reconciliation figures stay on the screen report. Picked by stable summary keys.
		template = _read(*REPORT_DIR, "equipment_supplier_statement.html")
		# owner 2026-11-09: the printed totals come from the cards only (no ledger block); every card prints
		self.assertIn('var print_keys = money ? ["net_cards", "not_invoiced"]', template)
		# FR-175: every work row prints; the payment rows of a date-range statement print in their own table
		self.assertIn("if (!original_data[i].payment) rows.push(original_data[i]);", template)
		self.assertIn('["equipment", "days", "hours"]', template)
		source = _read(*REPORT_DIR, "equipment_supplier_statement.py")
		for key in ("equipment", "days", "hours", "net_cards", "accrued", "opening", "paid", "closing"):
			self.assertIn(f'"key": "{key}"', source)

	def test_new_strings_are_translated(self):
		po = _read("locale", "ar.po")
		for msgid in (
			"Issue date",
			"Accountant signature",
			"Reviewer signature",
			"Supplier signature",
			"Includes draft cards",
			"Statement totals",
			"Period charges (incl. VAT)",
			"Cards net for the period",
			"Issued by the electronic system of {0}",
			"Work done not yet invoiced (before VAT)",
			"Owned equipment",
		):
			self.assertRegex(po, rf'msgid "{re.escape(msgid)}"\nmsgstr "[^"]+"')
