# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""The printed Equipment Customer Statement (FR-206): the page model and its HTML, checked on the
figures of the owner-approved reference statement, in Arabic and in English. No ledger is read here:
the facts are given to ``card.statement_customer.build`` as the print module would read them."""

import re
from datetime import date

import frappe
from frappe.tests import IntegrationTestCase

from card import statement_customer, statement_print, statement_render

PRINT_FORMAT = "Equipment Customer Statement A4"
REPORT = "Equipment Customer Statement"
CARDS = (
	("EOMC-2026-11-0692", "Crusher 1", "نهاري", 26, 263.25),
	("EOMC-2026-11-0695", "Crusher 1", "ليلي", 7, 70),
	("EOMC-2026-11-0693", "Crusher 2", "نهاري", 26, 266.25),
	("EOMC-2026-11-0696", "Crusher 2", "ليلي", 5, 49),
	("EOMC-2026-11-0691", "Crusher 3", "نهاري", 25, 248.75),
	("EOMC-2026-11-0709", "Crusher 3", "ليلي", 1, 10),
	("EOMC-2026-11-0694", "Crusher 4", "نهاري", 20, 189),
	("EOMC-2026-11-0710", "Crusher 4", "ليلي", 1, 10),
)


def reference_data(lang, **changes):
	cards = [
		{
			"name": name,
			"equipment_name": equipment,
			"shift": statement_print.name_in(shift, lang),
			"days": days,
			"hours": hours,
			"per_day": True,
			"rate": 2500,
			"amount": hours * 250,
			"net": hours * 250,
			"year": 2026,
			"month": 11,
			"end": date(2026, 11, 30),
		}
		for name, equipment, shift, days, hours in CARDS
	]
	data = {
		"lang": lang,
		"start": date(2026, 11, 1),
		"end": date(2026, 11, 30),
		"issue_date": date(2026, 12, 1),
		"currency": "SAR",
		"statement_no": "CST-2026-11-0001",
		"customer_name": "Customer <b>X</b>",
		"customer_tax_id": "300000000000003",
		"project_name": "Project P",
		"contract_no": "",
		"cards": cards,
		"show_money": True,
		"show_ledger": True,
		"vat_rate": 15,
		"opening": 0,
		"movements": [
			{"date": date(2026, 11, 23), "type": "receipt", "doc_no": "ACC-JV-2026-05338", "credit": 57000},
			{
				"date": date(2026, 11, 25),
				"type": "invoice",
				"doc_no": "ACC-SINV-2026-00028",
				"period": (2026, 10),
				"debit": 65550,
			},
		],
		"dues": [{"year": 2026, "month": 11, "end": date(2026, 11, 30), "net": sum(c["net"] for c in cards)}],
		"open_items": [
			{
				"doc_no": "ACC-SINV-2026-00028",
				"amount": 8550,
				"base_date": date(2026, 10, 31),
				"period": (2026, 10),
			}
		],
		"words": lambda value: f"WORDS {value}",
		"attachments": len(cards),
	}
	data.update(changes)
	return data


def build(lang, **changes):
	return statement_customer.build(
		reference_data(lang, **changes),
		statement_print.labels_in(lang),
		statement_print.labels_in(statement_print.other_language(lang)),
	)


class TestCustomerStatementPrint(IntegrationTestCase):
	def test_print_format_is_a_standard_jinja_report_format(self):
		pf = frappe.get_doc("Print Format", PRINT_FORMAT)
		self.assertEqual(
			(pf.standard, pf.print_format_for, pf.report, pf.print_format_type, pf.module),
			("Yes", "Report", REPORT, "Jinja", "Card"),
		)
		# the format only calls the server method: the page is built in one place, in the print language
		self.assertEqual(pf.html.strip(), "{{ card_customer_statement(filters) | safe }}")
		self.assertIn("card.statement_print.card_customer_statement", frappe.get_hooks("jinja")["methods"])

	def test_report_preselects_the_format_and_offers_the_print_options(self):
		js = frappe.read_file(
			frappe.get_app_path(
				"card", "card", "report", "equipment_customer_statement", "equipment_customer_statement.js"
			)
		)
		self.assertIn(f'report.report_doc.default_print_format = "{PRINT_FORMAT}"', js)
		for fieldname in ("print_language", "stamp", "include_attachments"):
			self.assertIn(f'fieldname: "{fieldname}"', js)
			self.assertIn(fieldname, statement_print.PRINT_FILTERS)

	def test_reference_figures(self):
		model = build("en")
		cards, movements, aging = model["sections"]
		self.assertEqual(len(cards["rows"]), 9)
		self.assertEqual(cards["rows"][-1]["cells"][1:], ["111", "1,106.25", "", "276,562.50"])
		self.assertEqual([t[1] for t in cards["totals"]], ["276,562.50", "41,484.38", "318,046.88"])
		# opening, the two ledger vouchers, then the period dues not yet invoiced
		self.assertEqual(
			[r["cells"][-1] for r in movements["rows"]], ["0.00", "-57,000.00", "8,550.00", "326,596.88"]
		)
		self.assertEqual(movements["rows"][3]["cells"][5], "318,046.88")
		self.assertEqual(
			[t[1] for t in movements["totals"]], ["0.00", "383,596.88", "57,000.00", "326,596.88"]
		)
		self.assertEqual(
			aging["rows"][0]["cells"],
			["ACC-SINV-2026-00028", "October 2026", "0.00", "8,550.00", "0.00", "0.00", "8,550.00"],
		)
		self.assertEqual(aging["rows"][1]["cells"][2:], ["318,046.88", "0.00", "0.00", "0.00", "318,046.88"])
		self.assertEqual(
			aging["rows"][2]["cells"][1:], ["318,046.88", "8,550.00", "0.00", "0.00", "326,596.88"]
		)
		# the balance due of the header is the closing balance, highlighted
		due = model["grid"][3]
		self.assertEqual((due[3], due[4]), ("326,596.88", 2))
		self.assertIn("WORDS 326596.88", model["notes"][0])

	def test_vat_rate_is_read_from_the_data(self):
		model = build("en", vat_rate=5)
		totals = model["sections"][0]["totals"]
		self.assertEqual(totals[1][0], "VAT 5%")
		self.assertEqual(totals[1][1], "13,828.13")

	def test_no_sales_tax_template_prints_no_vat_line(self):
		model = build("en", vat_rate=None)
		self.assertEqual(model["sections"][0]["totals"], [("Total", "276,562.50", "الإجمالي", True)])
		# the dues not yet invoiced carry no VAT either
		self.assertEqual(model["sections"][1]["rows"][3]["cells"][5], "276,562.50")
		zero = build("en", vat_rate=0)
		self.assertEqual([t[1] for t in zero["sections"][0]["totals"]], ["276,562.50", "0.00", "276,562.50"])

	def test_language_switches_the_whole_page(self):
		arabic, english = build("ar"), build("en")
		html_ar, html_en = statement_render.render(arabic), statement_render.render(english)
		self.assertIn('<div class="cst" dir="rtl" lang="ar">', html_ar)
		self.assertIn('<div class="cst" dir="ltr" lang="en">', html_en)
		self.assertEqual(english["title"], "Customer Statement of Account – November 2026 Dues")
		self.assertEqual(arabic["title"], "كشف حساب عميل – مستحقات شهر نوفمبر 2026")
		# the small line under the title and the last column of the totals are in the other language
		self.assertEqual(arabic["subtitle"], english["title"])
		self.assertEqual(english["subtitle"], arabic["title"])
		self.assertEqual(arabic["sections"][0]["totals"][0][2], english["sections"][0]["totals"][0][0])
		self.assertEqual(english["sections"][1]["totals"][3][2], arabic["sections"][1]["totals"][3][0])
		# shift values, document types, descriptions, month names and signature labels follow the language
		self.assertEqual(english["sections"][0]["rows"][0]["cells"][3], "Day")
		self.assertEqual(arabic["sections"][0]["rows"][0]["cells"][3], "نهاري")
		self.assertEqual(english["sections"][1]["rows"][1]["cells"][2], "Receipt")
		self.assertEqual(arabic["sections"][1]["rows"][1]["cells"][2], "سند قبض")
		self.assertIn("October 2026", english["sections"][1]["rows"][2]["cells"][4])
		self.assertIn("أكتوبر 2026", arabic["sections"][1]["rows"][2]["cells"][4])
		self.assertEqual(
			english["signs"], ["Accountant", "Finance Manager", "Customer Acceptance (Signature & Stamp)"]
		)
		self.assertEqual(arabic["signs"], ["المحاسب", "المدير المالي", "اعتماد العميل (توقيع وختم)"])
		# no Arabic letter in the English page but the second-language texts, and the reverse
		english_only = dict(english, subtitle="")
		for section in english_only["sections"]:
			section["totals"] = [(a, b, "", d) for a, b, _c, d in section.get("totals") or []]
		self.assertNotRegex(statement_render.render(english_only), "[؀-ۿ]")

	def test_exact_review_note_and_attachment_lines(self):
		english, arabic = build("en"), build("ar")
		self.assertEqual(
			english["notes"][1],
			"Please review this statement and notify us of any discrepancy within 24 hours of the issue date; "
			"otherwise the balance shall be deemed correct and accepted.",
		)
		self.assertEqual(
			arabic["notes"][1],
			"يُرجى مراجعة الكشف وإبلاغنا بأي ملاحظات خلال 24 ساعة من تاريخ الإصدار، وإلا يُعد الرصيد صحيحًا ومعتمدًا.",
		)
		self.assertEqual(
			english["notes"][2], "Attachments: client-signed reference timesheets (8) – pages 2 to 9."
		)
		self.assertEqual(
			arabic["notes"][2],
			"المرفقات: كروت التشغيل المرجعية المعتمدة من العميل (8 كروت) – الصفحات 2 إلى 9.",
		)
		self.assertEqual(len(build("en", attachments=0)["notes"]), 2)
		texts = statement_print.labels_in("en")
		card = {"name": "EOMC-1", "equipment_name": "Crusher 1", "shift": "Day"}
		self.assertEqual(
			statement_customer.attachment_caption(texts, 3, card),
			"Attachment 3: Timesheet EOMC-1 – Crusher 1 – Day shift",
		)
		card_ar = {"name": "EOMC-1", "equipment_name": "Crusher 1", "shift": "نهاري"}
		self.assertEqual(
			statement_customer.attachment_caption(statement_print.labels_in("ar"), 3, card_ar),
			"مرفق 3: كارت التشغيل EOMC-1 – Crusher 1 – وردية نهاري",
		)

	def test_a_long_statement_names_no_attachment_pages(self):
		data = reference_data("en")
		data["cards"] = data["cards"] * 3
		model = statement_customer.build(
			data, statement_print.labels_in("en"), statement_print.labels_in("ar")
		)
		self.assertEqual(model["notes"][2], "Attachments: client-signed reference timesheets (8).")

	def test_optional_columns_print_only_when_used(self):
		plain = [c[0] for c in build("en")["sections"][0]["columns"]]
		self.assertEqual(
			plain,
			["#", "Timesheet No.", "Equipment", "Shift", "Work Days", "Work Hours", "Daily Rate", "Amount"],
		)
		data = reference_data("en")
		data["cards"][0].update(
			stopped=4, loads=3, volume=54, additions=100, net=data["cards"][0]["net"] + 100
		)
		data["cards"][1]["per_day"] = False
		model = statement_customer.build(
			data, statement_print.labels_in("en"), statement_print.labels_in("ar")
		)
		columns = [c[0] for c in model["sections"][0]["columns"]]
		self.assertEqual(
			columns,
			[
				"#",
				"Timesheet No.",
				"Equipment",
				"Shift",
				"Work Days",
				"Work Hours",
				"Stopped Hours",
				"No. of Loads",
				"Volume (m³)",
				"Rate",
				"Timesheet Amount",
				"Additions",
				"Net",
			],
		)
		self.assertAlmostEqual(sum(c[2] for c in model["sections"][0]["columns"]), 100, places=0)
		# the total row adds the net, and VAT follows it
		self.assertEqual(model["sections"][0]["rows"][-1]["cells"][-1], "276,662.50")

	def test_without_the_money_level_no_amount_prints(self):
		model = build("en", show_money=False)
		self.assertEqual(len(model["sections"]), 1)
		columns = [c[0] for c in model["sections"][0]["columns"]]
		self.assertNotIn("Daily Rate", columns)
		self.assertNotIn("Amount", columns)
		self.assertEqual(model["sections"][0]["totals"], [])
		html = statement_render.render(model)
		for value in ("2,500.00", "276,562.50", "326,596.88", "WORDS"):
			self.assertNotIn(value, html)

	def test_without_the_ledger_only_the_cards_print(self):
		model = build("en", show_ledger=False)
		self.assertEqual(len(model["sections"]), 1)
		self.assertEqual(
			[t[1] for t in model["sections"][0]["totals"]], ["276,562.50", "41,484.38", "318,046.88"]
		)
		self.assertNotIn("326,596.88", statement_render.render(model))

	def test_invoiced_cards_are_not_dues_again(self):
		model = build("en", dues=[], open_items=[])
		movements, aging = model["sections"][1], model["sections"][2]
		self.assertEqual(len(movements["rows"]), 3)
		self.assertEqual(movements["totals"][3][1], "8,550.00")
		# what no open document explains still prints, so the aging adds up to the closing balance
		self.assertEqual(aging["rows"][0]["cells"][0], "Not allocated to a document")
		self.assertEqual(aging["rows"][-1]["cells"][-1], "8,550.00")

	def test_html_escapes_text_and_has_no_system_name(self):
		html = statement_render.render(build("en"))
		self.assertNotIn("<b>X</b>", html)
		self.assertIn("Customer &lt;b&gt;X&lt;/b&gt;", html)
		self.assertNotIn("<script", html)
		self.assertNotIn("ERPNext", html)
		self.assertNotIn("Issued by", html)
		for lang in ("ar", "en"):
			for text in statement_print.labels_in(lang).values():
				self.assertNotIn("ERPNext", text)

	def test_stamp_and_attachments_in_the_html(self):
		model = build("en")
		model["stamp"] = {
			"src": "data:image/png;base64,AAAA",
			"placement": {"left": 33.5, "lift": -1, "angle": 23},
		}
		model["attachments"] = [{"caption": "Attachment 1", "src": "data:image/jpeg;base64,BBBB"}]
		html = statement_render.render(model)
		self.assertIn('class="cst-stamp"', html)
		self.assertIn("left: 33.5%; bottom: -1mm; transform: translateX(-50%) rotate(23deg);", html)
		# the stamp is inside the free area over the signature lines, before the labels
		self.assertLess(html.index('class="cst-zone"'), html.index('class="cst-stamp"'))
		self.assertLess(html.index('class="cst-stamp"'), html.index('class="cst-lines"'))
		self.assertEqual(html.count('class="cst-att"'), 1)
		self.assertNotIn("cst-stamp", statement_render.render(build("en")))

	def test_style_sheet_follows_the_approved_print_system(self):
		style = statement_print.statement_style()
		for colour in ("#171717", "#7c7c7c", "#f3f3f3", "#d1d8dd", "#aaa", "#1e40af"):
			self.assertIn(colour, style)
		self.assertRegex(style, r"\.cst \.cst-rows thead \{\s*display: table-header-group;\s*\}")
		self.assertRegex(style, r"\.cst \.cst-att \{[^}]*break-before: page;")
		self.assertNotIn("var(--", style)
		self.assertNotIn("@import", style)
		# the stamp-free area is higher than the stamp at its highest lift
		zone = float(re.search(r"\.cst-zone \{[^}]*height: ([\d.]+)mm", style).group(1))
		stamp = float(re.search(r"\.cst-stamp \{[^}]*width: ([\d.]+)mm", style).group(1))
		from card.statement_math import STAMP_LIMITS

		self.assertGreater(zone, stamp + STAMP_LIMITS["lift"][1])

	def test_every_printed_text_has_an_arabic_translation(self):
		english, arabic = statement_print.labels_in("en"), statement_print.labels_in("ar")
		self.assertEqual(set(english), set(arabic))
		for key, text in english.items():
			self.assertNotEqual(arabic[key], text, key)
			self.assertRegex(arabic[key], "[؀-ۿ]", key)
			self.assertNotRegex(text, "[؀-ۿ]", key)
			# the placeholders survive the translation
			self.assertEqual(
				sorted(re.findall(r"\{\d\}", text)), sorted(re.findall(r"\{\d\}", arabic[key])), key
			)
