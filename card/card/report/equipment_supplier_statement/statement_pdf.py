# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""PDF and print body of the Equipment Supplier Statement.

The standard report PDF uses wkhtmltopdf, which breaks Arabic letter joins, so the report's PDF action
posts only the filters to ``download_pdf``. The server runs the report with the user's permissions, in
the print language of the request, and builds the statement itself: the supplier's own rows, totals and
payments (this module) in the visual system shared with the customer statement
(``card.statement_render``). The "Equipment Supplier Statement A4" print format prints the same body.

The endpoint never accepts HTML from the browser: the Chrome generator runs the page's JavaScript and
lets requests to other hosts through, so client HTML could make the server fetch internal addresses."""

import calendar
import math

import frappe
from frappe import _
from frappe.desk.query_report import get_report_doc, run
from frappe.translate import print_language
from frappe.utils import cint, flt, fmt_money, formatdate, getdate, today

from card import statement_print, statement_render
from card.report_access import resolve_company
from card.settings import setting
from card.statement_customer import iso, period_name
from card.statement_render import CENTER, NUM, TEXT

REPORT = statement_print.SUPPLIER_REPORT

MONEY_FIELDS = (
	("label", 25, "text"),
	("first_date", 9, "date"),
	("last_date", 9, "date"),
	("working_days", 6, "int"),
	("hours", 8, "num"),
	("hourly_rate", 8, "num"),
	("amount", 9, "num"),
	("additions", 7.5, "num"),
	("deductions", 7.5, "num"),
	("net", 8, "num"),
)
OWNED_FIELDS = (
	("label", 46, "text"),
	("first_date", 13, "date"),
	("last_date", 13, "date"),
	("working_days", 11, "int"),
	("hours", 14, "num"),
)
OPTIONAL_FIELDS = ("additions", "deductions")
# date-range statement (Owner 2026-11-22): the balance lines, in print order; VAT and other credits print
# only when not zero
RANGE_KEYS = ("previous_due", "period_net", "period_vat", "period_other", "period_paid", "current_due")
RANGE_OPTIONAL = ("period_vat", "period_other")
# FR-176: information lines (not part of the balance), printed as notes under the totals
RANGE_INFO = ("unallocated_paid", "unallocated_other", "unallocated_vat")
STOPPED_HOURS_WIDTH = 7
KEY_ORDER = {
	11: (
		"equipment",
		"days",
		"hours",
		"net_cards",
		"accrued",
		"invoiced",
		"not_invoiced",
		"outside",
		"opening",
		"paid",
		"closing",
	),
	4: ("equipment", "days", "hours", "net_cards"),
}
# cell kinds of the shared renderer for the supplier's column kinds
KIND = {"num": NUM, "int": CENTER, "date": CENTER, "text": TEXT}


@frappe.whitelist(methods=["POST"])
def download_pdf(
	filters: str | dict | None = None, letterhead: str | None = None, no_letterhead: int | str = 0
):
	"""Send the statement as a PDF file (Chrome generator). Same permissions as running and printing
	the report; the company is checked by the report. ``letterhead`` is the Letter Head chosen on the
	print page (the company's default when empty); ``no_letterhead`` prints without one."""
	filters = statement_print.clean_filters(filters)
	report = get_report_doc(REPORT)
	if not frappe.has_permission(report.ref_doctype, "print"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	filters.company = resolve_company(filters)
	lang = statement_print.statement_language(filters)
	body = supplier_statement_body(filters, lang)
	statement_print.download(REPORT, body, lang, filters.company, filters, letterhead, no_letterhead)


def _run(filters, lang):
	"""The standard report run in one language: report and filter-value permissions, rows filtered by
	the user's permissions, labels in that language."""
	with print_language(lang):
		return run(
			REPORT,
			filters=frappe.as_json(statement_print.report_filters(filters)),
			ignore_prepared_report=True,
			js_filters=statement_print.SUPPLIER_LINK_FILTERS,
		)


def supplier_statement_body(filters, lang) -> str:
	filters = frappe._dict(filters)
	filters.company = resolve_company(filters)
	statement_print.check_stamp_request(filters, filters.company)
	result = _run(filters, lang)
	# the second-language labels of the totals come from the same report in the other language
	other = _run(filters, statement_print.other_language(lang))
	if filters.get("include_draft") is None:
		# the same fallback as the report, so the print says when draft cards are included
		filters.include_draft = setting("include_draft_in_reports")
	with print_language(lang):
		model = build_model(
			filters,
			result.get("columns"),
			result.get("result"),
			result.get("message"),
			result.get("report_summary"),
			lang,
			second_summary=other.get("report_summary"),
		)
	model["stamp"] = statement_print.stamp_for(filters, filters.company, model["statement_no"], lang)
	return statement_render.render(model)


def build_html(filters, columns, data, message, summary) -> str:
	"""The statement body for a finished report run, in the print language of ``filters`` (the user's
	language when none is chosen). The print paths use ``supplier_statement_body``, which also runs
	the report."""
	filters = frappe._dict(filters)
	lang = statement_print.statement_language(filters)
	with print_language(lang):
		model = build_model(filters, columns, data, message, summary, lang)
	return statement_print.statement_style() + statement_render.render(model)


def build_model(filters, columns, data, message, summary, lang, second_summary=None) -> dict:
	"""The page model of the supplier statement (see ``card.statement_render``). Call it in the print
	language: the supplier's own texts are translated here."""
	texts = statement_print.labels_in(lang)
	second_texts = statement_print.labels_in(statement_print.other_language(lang))
	label_of = {c.get("fieldname"): c.get("label") for c in columns or [] if c and c.get("fieldname")}
	money = bool(label_of.get("net"))
	rows = [r for r in data or [] if r and not r.get("payment")]
	payments = [r for r in data or [] if r and r.get("payment") and r.get("parent_row")]
	fields = _shown_fields(MONEY_FIELDS if money else OWNED_FIELDS, rows)

	stype = filters.get("statement_type") or ("مورد" if money else "معدات ملك")
	stype = {"مورد": _("Supplier"), "معدات ملك": _("Owned equipment")}.get(stype, stype)
	period_from, period_to, period_title, second_title, start, end = _period_texts(
		filters, texts, second_texts
	)
	supplier = filters.get("supplier") or ""
	statement_no = statement_print.statement_number("SST", supplier, filters.get("company") or "", start, end)

	notes_top = []
	if filters.get("include_draft"):
		notes_top.append(_("Includes draft cards"))
	# #295: also without the money level (no current_due), whenever payments are listed
	if payments or any(s and s.get("key") == "current_due" for s in summary or []):
		notes_top.append(
			_("Payments are submitted accounting entries only; draft journal entries are not counted.")
		)
	if message and len(rows) < 2:
		notes_top.append(frappe.utils.strip_html(str(message)))

	totals = _totals(summary or [], money)
	second_totals = _totals(second_summary or [], money)
	due = next((s for s in summary or [] if s and s.get("key") == "current_due"), None)
	grid = [
		(texts["supplier"], statement_print.name_in(supplier, lang), texts["statement_no"], statement_no),
		(texts["statement_type"], stype, texts["issue_date"], iso(getdate(today()))),
		("", "", texts["period"], texts["date_range"].format(period_from, period_to)),
	]
	if due:
		currency = frappe.db.get_value("Company", filters.get("company"), "default_currency") or ""
		grid.append(("", "", texts["balance_due"].format(currency), _num(due.get("value")), 2))

	heading = texts["section_supplier_cards" if money else "section_owned_cards"]
	sections = [
		{
			"heading": heading.format(period_title),
			"columns": [("#", CENTER, 3)]
			+ [(label_of.get(f[0]) or "", KIND.get(f[2], TEXT), f[1]) for f in fields],
			"rows": _model_rows(rows, fields),
			"totals": [
				(
					item.get("label") or "",
					_total_value(item),
					(second_totals[index].get("label") or "") if index < len(second_totals) else "",
					index == len(totals) - 1,
				)
				for index, item in enumerate(totals)
			],
			"notes": [
				f"{item.get('label') or ''}: {_num(item.get('value'))}"
				for item in summary or []
				if item and item.get("key") in RANGE_INFO and flt(item.get("value"))
			],
		}
	]
	if payments:
		sections.append(_payments_section(payments, texts))

	signs = [texts["sign_accountant"], texts["sign_finance"]]
	if money:
		signs.append(texts["sign_supplier"])
	return {
		"lang": lang,
		"statement_no": statement_no,
		"title": texts["supplier_title"].format(period_title),
		"subtitle": second_texts["supplier_title"].format(second_title),
		"grid": grid,
		"notes_top": notes_top,
		"sections": sections,
		"signs": signs,
	}


def _period_texts(filters, texts, second_texts):
	"""The period as printed dates, its name for the title in both languages, and its first and last day.
	First day of the start month to the last day of the end month; a date range prints its own dates."""
	if filters.get("from_date") and filters.get("to_date"):
		start, end = getdate(filters.get("from_date")), getdate(filters.get("to_date"))
		title = texts["date_range"].format(iso(start), iso(end))
		return (
			iso(start),
			iso(end),
			title,
			second_texts["date_range"].format(iso(start), iso(end)),
			start,
			end,
		)
	month, year = cint(filters.get("from_month")), cint(filters.get("from_year"))
	if not month or not year:
		return "", "", "", "", getdate(today()), None
	to_month = cint(filters.get("to_month")) or month
	to_year = cint(filters.get("to_year")) or year
	start = getdate(f"{year}-{month:02d}-01")
	end = getdate(f"{to_year}-{to_month:02d}-{calendar.monthrange(to_year, to_month)[1]:02d}")
	return (
		iso(start),
		iso(end),
		period_name(texts, start, end),
		period_name(second_texts, start, end),
		start,
		end,
	)


def _model_rows(rows, fields):
	"""Projects, equipment, every card, then the grand total: the supplier statement's own row order."""
	out = []
	n = 0
	parents = {r.get("parent_row") for r in rows}
	for row in rows:
		is_total = row.get("row_id") == "TOTAL"
		is_group = not is_total and not row.get("indent")
		is_eq = not is_total and row.get("indent") == 1 and row.get("row_id") in parents
		numbered = not is_total and not is_group and not is_eq
		if numbered:
			n += 1
		kind = "total" if is_total else ("group" if is_group else ("sub" if is_eq else "plain"))
		out.append({"kind": kind, "cells": [n if numbered else "", *[_cell(row, field) for field in fields]]})
	return out


def _total_value(item):
	value = item.get("value")
	if item.get("datatype") == "Int":
		return "" if value is None else str(value)
	return _num(value)


def _payments_section(payments, texts):
	"""The supplier debits of the range (date, voucher, remark, amount) — submitted entries only."""
	return {
		"heading": texts["section_payments"],
		"columns": [
			("#", CENTER, 3),
			(_("Payment date"), CENTER, 12),
			(_("Voucher"), CENTER, 20),
			(_("Remarks"), TEXT, 50),
			(_("Payment amount"), NUM, 15),
		],
		"rows": [
			{
				"cells": [
					n,
					formatdate(p.get("posting_date")) if p.get("posting_date") else "",
					p.get("voucher_no") or "",
					p.get("remarks") or "",
					_num(p.get("net")),
				]
			}
			for n, p in enumerate(payments, start=1)
		],
	}


def _with_stopped_hours(fields, rows):
	"""FR-118: billable stopped hours print right after the hours, only when a row has them; the
	approved column set and widths are unchanged otherwise (the widths are re-spread below)."""
	if not any(flt(r.get("stopped_hours")) for r in rows):
		return list(fields)
	result = []
	for field in fields:
		result.append(field)
		if field[0] == "hours":
			result.append(("stopped_hours", STOPPED_HOURS_WIDTH, "num"))
	return result


def _shown_fields(fields, rows):
	"""Additions and deductions print only when a row has a value; the other
	columns share the freed width (97% of the table; '#' takes 3%)."""
	fields = _with_stopped_hours(fields, rows)
	shown = [f for f in fields if f[0] not in OPTIONAL_FIELDS or any(flt(r.get(f[0])) for r in rows)]
	total = sum(f[1] for f in shown)
	return [(f[0], math.floor(f[1] * 9700 / total + 0.5) / 100, f[2]) for f in shown]


def _totals(summary, money):
	by_key = {s["key"]: s for s in summary if s and s.get("key")}
	if money and "period_net" in by_key:
		return [
			{"label": by_key[k].get("label"), "value": by_key[k].get("value"), "datatype": "Currency"}
			for k in RANGE_KEYS
			if k in by_key and (k not in RANGE_OPTIONAL or flt(by_key[k].get("value")))
		]
	order = KEY_ORDER.get(len(summary), ("equipment", "days", "hours"))
	for item, key in zip(summary, order, strict=False):
		if item and not item.get("key") and key not in by_key:
			by_key[key] = item
	labels = {
		"net_cards": _("Cards net for the period"),
		"not_invoiced": _("Work done not yet invoiced (before VAT)"),
	}
	totals = []
	for key in ("net_cards", "not_invoiced") if money else ("equipment", "days", "hours"):
		item = by_key.get(key)
		if not item:
			continue
		if key == "not_invoiced" and not flt(item.get("value")) > 0:
			continue
		totals.append(
			{
				"label": labels.get(key) or item.get("label"),
				"value": item.get("value"),
				"datatype": item.get("datatype"),
			}
		)
	return totals or [s for s in summary if s]


def _cell(row, field):
	"""The printed text of one cell (the renderer escapes it)."""
	fieldname, _width, kind = field
	value = row.get(fieldname)
	if kind == "date":
		return formatdate(value) if value else ""
	if kind == "num":
		return _num(value)
	if kind == "int":
		return "" if value is None else str(value)
	if fieldname == "label" and row.get("card") and row.get("shift"):
		value = (value or "") + " — " + _(row.get("shift"))
	return "" if value is None else str(value)


def _num(value):
	return "" if value is None or value == "" else fmt_money(flt(value), precision=2)
