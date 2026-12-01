# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""The printed statements: data, texts, stamp, attachments and the PDF page.

Read-only. The browser sends only the report filters; this module runs the report with the user's
permissions, reads the customer's official ledger (GL Entry, Payment Ledger Entry) when the user may
see it, and builds the page in the print language chosen for this print (``print_language`` filter),
whatever the user's own language is. ``card.statement_customer`` and ``card.statement_render`` turn
the facts into the page; ``card.statement_math`` holds the arithmetic.

Jinja methods (hooks.jinja), used by the two standard report print formats:
``card_customer_statement`` and ``card_supplier_statement``."""

import base64
import functools
import zlib

import frappe
from frappe import _
from frappe.translate import print_language
from frappe.utils import cint, flt, get_last_day, getdate, today

from card import statement_customer, statement_render
from card.attachment_validator import MAX_BYTES, detect_kind
from card.statement_math import stamp_placement

CTX = "Card Statement"
LANGUAGES = ("ar", "en")
CUSTOMER_REPORT = "Equipment Customer Statement"
SUPPLIER_REPORT = "Equipment Supplier Statement"
STYLE = ("card", "statement_print.css")
STAMP_MODES = ("stamp", "stamp_signature")
IMAGE_KINDS = {"jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp")
# a statement prints at most this many attachment pages (one image a card)
MAX_ATTACHMENTS = 62
# and at most this many image bytes in all, so one statement never builds a page the server cannot hold
MAX_ATTACHMENT_BYTES = 40 * 1024 * 1024
# values of the "include_attachments" filter that turn the attachments off (they are on by default)
NO_ATTACHMENTS = ("no", "0", 0, False)
# the report's Link filters (script report filters live in its JS): frappe checks the user may read each value
SUPPLIER_LINK_FILTERS = [
	{"fieldname": "supplier", "fieldtype": "Link", "options": "Card Equipment Supplier"},
	{"fieldname": "equipment", "fieldtype": "Link", "options": "Card Equipment"},
	{"fieldname": "equipment_type", "fieldtype": "Link", "options": "Card Equipment Type"},
]
CUSTOMER_LINK_FILTERS = [
	{"fieldname": "customer", "fieldtype": "Link", "options": "Card Equipment Customer"},
	{"fieldname": "equipment", "fieldtype": "Link", "options": "Card Equipment"},
	{"fieldname": "equipment_type", "fieldtype": "Link", "options": "Card Equipment Type"},
]
# the filters that only shape the print; the report itself never reads them
PRINT_FILTERS = ("print_language", "stamp", "include_attachments")


# ---- language ---------------------------------------------------------------------------------------


def statement_language(filters) -> str:
	"""The language of this print: the ``print_language`` filter, else the user's language."""
	chosen = (filters or {}).get("print_language")
	if chosen in LANGUAGES:
		return chosen
	return "ar" if (frappe.local.lang or "").startswith("ar") else "en"


def other_language(lang) -> str:
	return "en" if lang == "ar" else "ar"


def labels() -> dict:
	"""Every text of the printed customer statement, in the language that is active now."""
	texts = {
		"title": _("Customer Statement of Account – {0} Dues", context=CTX),
		"month_range": _("{0} to {1}", context=CTX),
		"date_range": _("{0} to {1}", context=CTX + " Dates"),
		"customer": _("Customer", context=CTX),
		"customer_vat": _("Customer VAT No.", context=CTX),
		"project": _("Project", context=CTX),
		"contract": _("Contract No.", context=CTX),
		"statement_no": _("Statement No.", context=CTX),
		"issue_date": _("Issue Date", context=CTX),
		"period": _("Period", context=CTX),
		"balance_due": _("Balance Due ({0})", context=CTX),
		"section_cards": _("1. Operation Dues – {0} (per approved timesheets)", context=CTX),
		"section_movements": _("2. Account Movements", context=CTX),
		"section_aging": _("3. Aging of Balance Due – as of {0}", context=CTX),
		"card_no": _("Timesheet No.", context=CTX),
		"equipment": _("Equipment", context=CTX),
		"shift": _("Shift", context=CTX),
		"work_days": _("Work Days", context=CTX),
		"work_hours": _("Work Hours", context=CTX),
		"stopped_hours": _("Stopped Hours", context=CTX),
		"loads": _("No. of Loads", context=CTX),
		"volume": _("Volume (m³)", context=CTX),
		"daily_rate": _("Daily Rate", context=CTX),
		"rate": _("Rate", context=CTX),
		"card_amount": _("Timesheet Amount", context=CTX),
		"additions": _("Additions", context=CTX),
		"deductions": _("Deductions", context=CTX),
		"net": _("Net", context=CTX),
		"amount": _("Amount", context=CTX),
		"total": _("Total", context=CTX),
		"subtotal": _("Subtotal", context=CTX),
		"vat": _("VAT {0}%", context=CTX),
		"month_dues_incl_vat": _("{0} Dues incl. VAT", context=CTX),
		"period_dues_incl_vat": _("Period Dues incl. VAT", context=CTX),
		"no_cards": _("No approved timesheets in this period.", context=CTX),
		"date": _("Date", context=CTX),
		"doc_type": _("Document Type", context=CTX),
		"doc_no": _("Document No.", context=CTX),
		"description": _("Description", context=CTX),
		"debit": _("Debit", context=CTX),
		"credit": _("Credit", context=CTX),
		"balance": _("Balance", context=CTX),
		"opening_row": _("Opening Balance", context=CTX + " Row"),
		"opening_balance": _("Opening Balance", context=CTX),
		"total_debit": _("Total Debit", context=CTX),
		"total_credit": _("Total Credit", context=CTX),
		"closing_balance": _("Closing Balance Due", context=CTX),
		"doc_invoice": _("Sales Invoice", context=CTX),
		"doc_credit_note": _("Credit Note", context=CTX),
		"doc_debit_note": _("Debit Note", context=CTX),
		"doc_receipt": _("Receipt", context=CTX),
		"doc_refund": _("Refund", context=CTX),
		"doc_journal": _("Journal Entry", context=CTX),
		"doc_dues": _("Monthly Dues", context=CTX),
		"text_invoice": _("Sales invoice (incl. VAT)", context=CTX),
		"text_invoice_period": _("Invoice for {0} (incl. VAT)", context=CTX),
		"text_credit_note": _("Credit note against {0}", context=CTX),
		"text_debit_note": _("Debit note (incl. VAT)", context=CTX),
		"text_receipt": _("Payment from customer", context=CTX),
		"text_refund": _("Refund to customer", context=CTX),
		"text_journal": _("Journal entry", context=CTX),
		"text_dues": _("{0} operation dues – Section 1", context=CTX),
		"cards_of": _("{0} Timesheets", context=CTX),
		"dues_of_cards": _("{0} timesheet dues", context=CTX),
		"unallocated": _("Not allocated to a document", context=CTX),
		"document": _("Document", context=CTX),
		"period_column": _("Period", context=CTX + " Column"),
		"age_0_30": _("0 – 30 Days", context=CTX),
		"age_31_60": _("31 – 60 Days", context=CTX),
		"age_61_90": _("61 – 90 Days", context=CTX),
		"age_over_90": _("Over 90 Days", context=CTX),
		"amount_in_words": _("Amount in words: {0}", context=CTX),
		"review_note": _(
			"Please review this statement and notify us of any discrepancy within 24 hours of the issue date; otherwise the balance shall be deemed correct and accepted.",
			context=CTX,
		),
		"attachments_pages": _(
			"Attachments: client-signed reference timesheets ({0}) – pages {1} to {2}.", context=CTX
		),
		"attachments": _("Attachments: client-signed reference timesheets ({0}).", context=CTX),
		"attachment_caption": _("Attachment {0}: Timesheet {1} – {2} – {3} shift", context=CTX),
		"sign_accountant": _("Accountant", context=CTX),
		"sign_finance": _("Finance Manager", context=CTX),
		"sign_customer": _("Customer Acceptance (Signature & Stamp)", context=CTX),
		"sign_supplier": _("Supplier Acceptance (Signature & Stamp)", context=CTX),
		"supplier_title": _("Supplier Statement of Account – {0}", context=CTX),
		"supplier": _("Supplier", context=CTX),
		"statement_type": _("Statement Type", context=CTX),
		"section_supplier_cards": _("1. Equipment Dues – {0} (per timesheets)", context=CTX),
		"section_owned_cards": _("1. Equipment Operation – {0} (per timesheets)", context=CTX),
		"section_payments": _("2. Payments in the Period", context=CTX),
		"month_1": _("January", context=CTX),
		"month_2": _("February", context=CTX),
		"month_3": _("March", context=CTX),
		"month_4": _("April", context=CTX),
		"month_5": _("May", context=CTX),
		"month_6": _("June", context=CTX),
		"month_7": _("July", context=CTX),
		"month_8": _("August", context=CTX),
		"month_9": _("September", context=CTX),
		"month_10": _("October", context=CTX),
		"month_11": _("November", context=CTX),
		"month_12": _("December", context=CTX),
	}
	return texts


def labels_in(lang) -> dict:
	with print_language(lang):
		return labels()


def name_in(value, lang):
	"""A stored name (customer, project, equipment, shift) in the print language. A name prints as it is
	stored unless the site holds a translation of it for that language (shift values ship with one)."""
	if not value:
		return ""
	with print_language(lang):
		return _(str(value))


# ---- shared helpers -----------------------------------------------------------------------------------


@functools.cache
def statement_style() -> str:
	"""The one style sheet of both statements, as a <style> block."""
	return "<style>" + (frappe.read_file(frappe.get_app_path(*STYLE)) or "") + "</style>"


def clean_filters(filters) -> frappe._dict:
	"""Filter values are plain values only: a list or an object never reaches the page."""
	filters = frappe.parse_json(filters) if isinstance(filters, str) else (filters or {})
	if not isinstance(filters, dict):
		frappe.throw(_("Invalid filters"))
	if any(isinstance(value, list | dict) for value in filters.values()):
		frappe.throw(_("Invalid filters"))
	return frappe._dict(filters)


def report_filters(filters) -> dict:
	"""The filters the report runs with: without the print-only ones."""
	return {key: value for key, value in filters.items() if key not in PRINT_FILTERS}


def data_uri(content: bytes) -> str | None:
	"""An image as a data URI (the page then needs no file request), or None when it is not an image."""
	kind = detect_kind(content or b"")
	if kind not in IMAGE_KINDS or len(content) > MAX_BYTES:
		return None
	return f"data:{IMAGE_KINDS[kind]};base64," + base64.b64encode(content).decode()


def _file_content(file_url) -> bytes | None:
	name = frappe.db.get_value("File", {"file_url": file_url, "is_folder": 0}, "name")
	if not name:
		return None
	return _raw_content(name)


def _raw_content(file_row) -> bytes | None:
	"""The raw bytes of a File through the official File API (no text decoding: a photo stays intact)."""
	try:
		content = frappe.get_doc("File", file_row).get_content(encodings=())
	except (OSError, frappe.DoesNotExistError):
		return None
	return content if isinstance(content, bytes) else None


@frappe.whitelist(methods=["GET"])
def print_options(company: str | None = None):
	"""What the statement print offers this user for a company: only whether the stamp option shows.
	Read-only; the stamp itself is checked again when a print asks for it."""
	from card.report_access import assert_report_role, permitted_companies

	assert_report_role()
	return {"can_stamp": bool(company) and company in permitted_companies() and may_stamp(company)}


# ---- stamp --------------------------------------------------------------------------------------------


def may_stamp(company, user=None) -> bool:
	"""Only the user named in the company's Card Settings row may put the stamp on a print."""
	from card.settings import company_setting

	allowed = company_setting(company, "stamp_user")
	return bool(allowed) and allowed == (user or frappe.session.user)


def check_stamp_request(filters, company):
	"""Refuse a print that asks for the stamp from a user who may not use it, before any data is read."""
	if (filters or {}).get("stamp") in STAMP_MODES and not may_stamp(company):
		frappe.throw(_("You are not permitted to put the company stamp on a print."), frappe.PermissionError)


def stamp_for(filters, company, key, lang) -> dict | None:
	"""The stamp of this print, or None when none is asked for. Refused on the server for every user
	but the authorized one: hiding the option in the page is not the control."""
	from card.settings import company_setting

	mode = (filters or {}).get("stamp")
	if mode not in STAMP_MODES:
		return None
	check_stamp_request(filters, company)
	src = data_uri(_file_content(company_setting(company, "stamp_image")) or b"")
	if not src:
		frappe.throw(_("Card Settings for company {0} has no stamp image.").format(company))
	stamp = {"src": src, "placement": stamp_placement(key, lang)}
	if mode == "stamp_signature":
		stamp["signature_src"] = data_uri(_file_content(company_setting(company, "signature_image")) or b"")
		if not stamp["signature_src"]:
			frappe.throw(_("Card Settings for company {0} has no signature image.").format(company))
	return stamp


# ---- customer statement ---------------------------------------------------------------------------------


def card_customer_statement(filters=None) -> str:
	"""Jinja method of the "Equipment Customer Statement A4" print format: the statement body."""
	filters = clean_filters(filters)
	lang = statement_language(filters)
	return statement_style() + customer_statement_body(filters, lang)


def customer_statement_body(filters, lang) -> str:
	data = customer_statement_data(filters, lang)
	texts, second = labels_in(lang), labels_in(other_language(lang))
	model = statement_customer.build(data, texts, second)
	model["stamp"] = stamp_for(filters, data["company"], data["statement_no"], lang)
	model["attachments"] = [
		{"caption": statement_customer.attachment_caption(texts, number, card), "src": card["image"]}
		for number, card in enumerate((c for c in data["cards"] if c.get("image")), start=1)
	]
	return statement_render.render(model)


def customer_statement_data(filters, lang) -> dict:
	"""The facts of one customer statement. Only approved (submitted) cards count: a draft never prints
	as dues, whatever the report filter or the site default says."""
	from frappe.desk.query_report import run

	from card.report_access import can_view_ledger, resolve_company

	filters = frappe._dict(filters)
	company = resolve_company(filters)
	check_stamp_request(filters, company)
	run_filters = dict(report_filters(filters), company=company, include_draft=0)
	result = run(
		CUSTOMER_REPORT,
		filters=frappe.as_json(run_filters),
		ignore_prepared_report=True,
		js_filters=CUSTOMER_LINK_FILTERS,
	)
	columns = {c.get("fieldname") for c in result.get("columns") or [] if c}
	rows = [r for r in result.get("result") or [] if r and r.get("card")]
	show_money = "net" in columns
	show_ledger = show_money and can_view_ledger(company) and bool(filters.get("customer"))

	start = getdate(f"{cint(filters.get('from_year'))}-{cint(filters.get('from_month')):02d}-01")
	end_month = cint(filters.get("to_month")) or start.month
	end_year = cint(filters.get("to_year")) or start.year
	end = getdate(get_last_day(getdate(f"{end_year}-{end_month:02d}-01")))

	cards = _customer_cards(rows, lang, show_money)
	customer = filters.get("customer") or ""
	data = {
		"lang": lang,
		"company": company,
		"start": start,
		"end": end,
		"issue_date": getdate(today()),
		"currency": frappe.get_cached_value("Company", company, "default_currency") or "",
		"statement_no": statement_number("CST", customer, company, start, end),
		"cards": cards,
		"show_money": show_money,
		"show_ledger": show_ledger,
		"vat_rate": sales_vat_rate(company) if show_money and cards else None,
		**_customer_identity(customer, cards, lang),
	}
	if show_ledger:
		data.update(_customer_ledger(company, customer, start, end, cards))
		data["words"] = functools.partial(_words, company=company, lang=lang)
	if filters.get("include_attachments") not in NO_ATTACHMENTS and cards:
		data["attachments"] = _attach_images(cards)
	return data


def statement_number(prefix, party, company, start, end=None) -> str:
	"""A stable number for the statement of one party and month: the same print always carries the same
	number. The last part is a check value of the party and the company, not a stored code."""
	# a statement of several months does not share the number of the statement of its first month
	one_month = end is None or (end.year, end.month) == (start.year, start.month)
	span = "" if one_month else f"|{end.isoformat()}"
	check = zlib.crc32(f"{company}|{party}{span}".encode()) % 10000
	return f"{prefix}-{start.year}-{start.month:02d}-{check:04d}"


def sales_vat_rate(company):
	"""The VAT rate of the sales tax template of the company (Card Settings). Never a fixed number: a
	template with no positive rate is 0%, and with no template the statement prints no VAT line (None)."""
	from card.gl.masters import _single_template_rate
	from card.settings import company_setting

	template = company_setting(company, "sales_tax_template")
	if not template:
		return None
	return flt(_single_template_rate(template, "Sales Taxes and Charges"))


def _words(value, company, lang):
	from card.print_utils import card_amount_in_words

	with print_language(lang):
		return card_amount_in_words(value, company)


def _customer_cards(rows, lang, show_money):
	"""The approved cards of the period, by equipment name then shift, as the statement lists them."""
	from card.card_value import PER_DAY

	names = [r.get("card") for r in rows]
	facts = {
		c.name: c
		for c in frappe.get_all(
			"Card Monthly Card",
			filters={"name": ["in", names or [""]], "docstatus": 1},
			fields=[
				"name",
				"equipment",
				"equipment_name",
				"project",
				"project_name",
				"month",
				"year",
				"to_date",
			],
			limit_page_length=0,
		)
	}
	shifts = [
		option
		for option in (frappe.get_meta("Card Monthly Card").get_field("shift").options or "").split("\n")
		if option
	]
	cards = []
	for row in rows:
		fact = facts.get(row.get("card"))
		if not fact:
			continue
		shift = row.get("shift") or ""
		card = {
			"name": fact.name,
			"equipment": fact.equipment,
			"equipment_name": name_in(fact.equipment_name or fact.equipment, lang),
			"project": fact.project,
			"project_name": fact.project_name or fact.project or "",
			"shift": name_in(shift, lang),
			"shift_order": shifts.index(shift) if shift in shifts else len(shifts),
			"year": cint(fact.year),
			"month": cint(fact.month),
			"end": getdate(fact.to_date),
			"days": cint(row.get("working_days")),
			"hours": flt(row.get("hours")),
			"stopped": flt(row.get("stopped_hours")),
			"loads": cint(row.get("total_loads")),
			"volume": flt(row.get("total_volume_m3")),
		}
		if show_money:
			card.update(
				per_day=row.get("customer_rate_type") == PER_DAY,
				rate=flt(row.get("customer_rate")),
				amount=flt(row.get("customer_amount")),
				additions=flt(row.get("additions")),
				deductions=flt(row.get("deductions")),
				net=flt(row.get("net")),
			)
		cards.append(card)
	cards.sort(key=lambda c: (c["equipment_name"], c["year"], c["month"], c["shift_order"], c["name"]))
	return cards


def _customer_identity(customer, cards, lang):
	"""Who the statement is for, from stored values only; a value with no source is left out."""
	party = frappe.db.get_value(
		"Card Equipment Customer", customer, ["customer", "customer_name"], as_dict=True
	)
	party = party or frappe._dict()
	tax_id = frappe.db.get_value("Customer", party.customer, "tax_id") if party.customer else None
	projects = list(dict.fromkeys(c["project_name"] for c in cards if c["project_name"]))
	equipment = list(dict.fromkeys(c["equipment"] for c in cards if c["equipment"]))
	# the contract number prints only when every equipment of the statement carries the same one
	contracts = (
		set(
			frappe.get_all(
				"Card Equipment",
				filters={"name": ["in", equipment]},
				pluck="contract_no",
				limit_page_length=0,
			)
		)
		if equipment
		else set()
	)
	contract = next(iter(contracts)) if len(contracts) == 1 else None
	return {
		"customer_name": name_in(party.customer_name or customer, lang),
		"customer_tax_id": tax_id or "",
		"project_name": (" / " if lang == "en" else " ، ").join(name_in(p, lang) for p in projects),
		"contract_no": contract or "",
	}


def _customer_ledger(company, customer, start, end, cards):
	"""The customer's official ledger for the statement: opening balance, the vouchers of the period, the
	approved cards no submitted invoice covers yet, and the documents still open at the period end."""
	party = {"company": company, "party_type": "Customer", "party": customer}
	opening = 0.0
	for entry in frappe.get_all(
		"GL Entry",
		filters=dict(party, is_cancelled=0, posting_date=["<", start]),
		fields=["debit", "credit"],
		limit_page_length=0,
	):
		opening += flt(entry.debit) - flt(entry.credit)

	vouchers = {}
	for entry in frappe.get_all(
		"GL Entry",
		filters=dict(party, is_cancelled=0, posting_date=["between", [start, end]]),
		fields=["posting_date", "voucher_type", "voucher_no", "debit", "credit", "creation"],
		order_by="posting_date asc, creation asc",
		limit_page_length=0,
	):
		key = (entry.voucher_type, entry.voucher_no)
		voucher = vouchers.setdefault(
			key,
			{
				"date": getdate(entry.posting_date),
				"doctype": key[0],
				"doc_no": key[1],
				"debit": 0.0,
				"credit": 0.0,
			},
		)
		voucher["debit"] += flt(entry.debit)
		voucher["credit"] += flt(entry.credit)

	invoice_cards, card_invoice = _invoiced_cards(company, customer, end)
	payment_journals = _payment_journals([key[1] for key in vouchers if key[0] == "Journal Entry"])
	invoices = _invoice_facts([key[1] for key in vouchers if key[0] == "Sales Invoice"])
	movements = []
	for voucher in vouchers.values():
		# one voucher prints once, with its net effect on the customer
		net = flt(voucher["debit"] - voucher["credit"], 2)
		if not net:
			continue
		invoice = invoices.get(voucher["doc_no"]) if voucher["doctype"] == "Sales Invoice" else None
		movements.append(
			{
				"date": voucher["date"],
				"type": _movement_type(
					voucher["doctype"], net, invoice, voucher["doc_no"] in payment_journals
				),
				"doc_no": voucher["doc_no"],
				"against": invoice.return_against if invoice else None,
				"period": _service_period(invoice_cards.get(voucher["doc_no"])),
				"debit": net if net > 0 else 0,
				"credit": -net if net < 0 else 0,
			}
		)

	dues = {}
	for card in cards:
		if card["name"] in card_invoice:
			continue
		due = dues.setdefault(
			(card["year"], card["month"]),
			{"year": card["year"], "month": card["month"], "end": card["end"], "net": 0.0},
		)
		due["net"] += flt(card.get("net"))
		due["end"] = max(due["end"], card["end"])

	return {
		"opening": flt(opening, 2),
		"movements": movements,
		"dues": [dues[key] for key in sorted(dues)],
		"open_items": _open_items(party, end, invoice_cards),
	}


def _movement_type(doctype, net, invoice, payment=False):
	"""What a voucher is for the customer. A Journal Entry that credits the customer is a receipt only
	when it settles money (``payment``, see ``_payment_journals``); a write-off or a correction stays a
	journal entry."""
	if doctype == "Sales Invoice":
		if invoice and invoice.is_return:
			return "credit_note"
		if invoice and invoice.is_debit_note:
			return "debit_note"
		return "invoice"
	if doctype == "Payment Entry":
		return "receipt" if net < 0 else "refund"
	return "receipt" if net < 0 and payment else "journal"


def _invoice_facts(names):
	if not names:
		return {}
	return {
		i.name: i
		for i in frappe.get_all(
			"Sales Invoice",
			filters={"name": ["in", names]},
			fields=["name", "is_return", "is_debit_note", "return_against", "posting_date"],
			limit_page_length=0,
		)
	}


def _payment_journals(names) -> set:
	"""The Journal Entries among ``names`` that settle money: no row of theirs is on an income or expense
	account. Cash, a bank or a current account took the money; a write-off, a discount or a correction
	posts to income or expense and is not a payment by the customer."""
	if not names:
		return set()
	rows = frappe.get_all(
		"Journal Entry Account",
		filters={"parent": ["in", names], "parenttype": "Journal Entry"},
		fields=["parent", "account"],
		limit_page_length=0,
	)
	result_accounts = set(
		frappe.get_all(
			"Account",
			filters={
				"name": ["in", list({r.account for r in rows}) or [""]],
				"root_type": ["in", ["Income", "Expense"]],
			},
			pluck="name",
			limit_page_length=0,
		)
	)
	not_payments = {r.parent for r in rows if r.account in result_accounts}
	return {r.parent for r in rows} - not_payments


def _invoiced_cards(company, customer, end):
	"""``({invoice: [cards]}, {card: invoice})`` for the customer's SUBMITTED Sales Invoices that Card built
	or that were linked to cards (GL Posting Log). A card in a draft invoice is not invoiced yet."""
	logs = frappe.get_all(
		"GL Posting Log",
		filters={
			"company": company,
			"party_type": "Customer",
			"party": customer,
			"status": "Submitted",
			"posting_doctype": "Sales Invoice",
		},
		fields=["name", "posting_doc"],
		limit_page_length=0,
	)
	invoice_of = {log.name: log.posting_doc for log in logs}
	if not invoice_of:
		return {}, {}
	sources = frappe.get_all(
		"GL Posting Source",
		filters={
			"parent": ["in", list(invoice_of)],
			"parenttype": "GL Posting Log",
			"source_doctype": "Card Monthly Card",
		},
		fields=["parent", "source_name"],
		limit_page_length=0,
	)
	ends = {
		c.name: getdate(c.to_date)
		for c in frappe.get_all(
			"Card Monthly Card",
			filters={"name": ["in", list({s.source_name for s in sources}) or [""]]},
			fields=["name", "to_date"],
			limit_page_length=0,
		)
	}
	posted = {
		i.name: getdate(i.posting_date)
		for i in frappe.get_all(
			"Sales Invoice",
			filters={"name": ["in", list(set(invoice_of.values()))]},
			fields=["name", "posting_date"],
			limit_page_length=0,
		)
	}
	invoice_cards, card_invoice = {}, {}
	for source in sources:
		invoice = invoice_of[source.parent]
		# an invoice posted after the period is not among the movements of this statement yet:
		# its cards stay dues
		if invoice in posted and posted[invoice] <= end:
			card_invoice[source.source_name] = invoice
		if source.source_name in ends:
			invoice_cards.setdefault(invoice, []).append(ends[source.source_name])
	return invoice_cards, card_invoice


def _service_period(card_ends):
	"""(year, month) of the latest card an invoice bills, or None when it bills no card."""
	if not card_ends:
		return None
	last = max(card_ends)
	return (last.year, last.month)


def _open_items(party, end, invoice_cards):
	"""What the customer still owes per document at the period end, from the Payment Ledger. The age base
	of an invoice is the end of the service period it bills when Card knows it, else its posting date."""
	open_by_doc = {}
	for entry in frappe.get_all(
		"Payment Ledger Entry",
		filters=dict(party, delinked=0, posting_date=["<=", end]),
		fields=["against_voucher_type", "against_voucher_no", "voucher_no", "posting_date", "amount"],
		order_by="posting_date asc, creation asc",
		limit_page_length=0,
	):
		key = (entry.against_voucher_type, entry.against_voucher_no)
		item = open_by_doc.setdefault(key, {"doc_no": key[1], "amount": 0.0, "posted": None})
		item["amount"] += flt(entry.amount)
		if entry.voucher_no == entry.against_voucher_no and item["posted"] is None:
			item["posted"] = getdate(entry.posting_date)
		item.setdefault("first", getdate(entry.posting_date))
	items = []
	for (doctype, doc_no), item in open_by_doc.items():
		amount = flt(item["amount"], 2)
		if not amount:
			continue
		card_ends = invoice_cards.get(doc_no) if doctype == "Sales Invoice" else None
		base = max(card_ends) if card_ends else (item["posted"] or item["first"])
		items.append(
			{"doc_no": doc_no, "amount": amount, "base_date": base, "period": (base.year, base.month)}
		)
	items.sort(key=lambda i: (i["base_date"], i["doc_no"]))
	return items


def _attach_images(cards) -> int:
	"""Put on each card the latest image attached to it (the client-signed reference timesheet), for the
	cards the user may read. Returns the number of images. Order and count follow the cards table."""
	count = 0
	size = 0
	for card in cards:
		if count >= MAX_ATTACHMENTS or size >= MAX_ATTACHMENT_BYTES:
			break
		if not frappe.has_permission("Card Monthly Card", "read", doc=card["name"]):
			continue
		for file in frappe.get_all(
			"File",
			filters={
				"attached_to_doctype": "Card Monthly Card",
				"attached_to_name": card["name"],
				"is_folder": 0,
			},
			fields=["name", "file_name"],
			order_by="creation desc",
			limit_page_length=0,
		):
			if not (file.file_name or "").lower().endswith(IMAGE_SUFFIXES):
				continue
			content = _raw_content(file.name) or b""
			src = data_uri(content)
			if src:
				card["image"] = src
				count += 1
				size += len(content)
				break
	return count


def card_supplier_statement(filters=None) -> str:
	"""Jinja method of the "Equipment Supplier Statement A4" print format: the statement body."""
	from card.card.report.equipment_supplier_statement.statement_pdf import supplier_statement_body

	filters = clean_filters(filters)
	return statement_style() + supplier_statement_body(filters, statement_language(filters))


def download(report_name, body, lang, company, filters, letterhead=None, no_letterhead=0):
	"""Answer the request with the statement PDF and record the print in the Access Log."""
	from frappe.core.doctype.access_log.access_log import make_access_log

	pdf = statement_pdf(report_name, statement_style() + body, lang, company, letterhead, no_letterhead)
	make_access_log(report_name=report_name, file_type="PDF", method="PDF", filters=frappe.as_json(filters))
	with print_language(lang):
		frappe.local.response.filename = _(report_name) + ".pdf"
	frappe.local.response.filecontent = pdf
	frappe.local.response.type = "pdf"


# ---- PDF page -------------------------------------------------------------------------------------------


def statement_pdf(report_name, body, lang, company, letterhead=None, no_letterhead=0):
	"""The statement as PDF bytes (Chrome generator, which shapes Arabic), on the standard report print
	page: the Letter Head at the top and the bottom of every page and "Page n of N", in the print language."""
	from frappe.utils.pdf import get_chrome_pdf
	from frappe.utils.print_format import render_letterhead_for_print
	from frappe.www.printview import get_print_style

	with print_language(lang):
		letter_head = None
		if not cint(no_letterhead):
			name = letterhead or frappe.get_cached_value("Company", company, "default_letter_head")
			letter_head = render_letterhead_for_print(letterhead=name, doc={"company": company}) or None
		print_settings = frappe.get_single("Print Settings")
		html = frappe.get_template("templates/print_formats/report_print_template.html").render(
			{
				"title": _(report_name),
				"lang": lang,
				"landscape": False,
				"print_css": get_print_style(print_settings.print_style or "Redesign", for_legacy=True),
				"use_smaller_font": False,
				"letter_head": letter_head,
				"repeat_header_footer": 1,
				"content": body,
			}
		)
		options = {"page-size": "A4", "margin-left": "0mm", "margin-right": "0mm"}
		if not (letter_head and letter_head.get("header")):
			options["margin-top"] = "10mm"
		pdf = get_chrome_pdf(None, html, options, None, pdf_generator="chrome")
	if not pdf:
		frappe.throw(_("The PDF could not be created. Check the Chrome PDF generator."))
	return pdf
