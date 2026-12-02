# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""PDF of the Equipment Supplier Statement with the Frappe Chrome PDF generator.

The report's PDF action posts only the filters. The server runs the report with
the user's permissions, builds the statement HTML itself (the same markup as the
browser print template, with the CSS read from that template) and renders it with
``frappe.utils.pdf.get_chrome_pdf`` — the generator the CARD print formats use,
which shapes Arabic correctly (the standard report PDF uses wkhtmltopdf).

The endpoint never accepts HTML from the browser: the Chrome generator runs the
page's JavaScript and lets requests to other hosts through, so client HTML could
make the server fetch internal addresses."""

import calendar
import functools
import math
import re

import frappe
from frappe import _
from frappe.core.doctype.access_log.access_log import make_access_log
from frappe.desk.query_report import get_report_doc, run
from frappe.utils import cint, flt, fmt_money, formatdate, getdate, today
from frappe.utils.jinja_globals import is_rtl

from card.report_access import resolve_company
from card.settings import setting
from card.statement_print import (
	chosen_format,
	letter_head_parts,
	pdf_options,
	print_choices,
	template_page,
	with_letter_head,
)

REPORT = "Equipment Supplier Statement"
PRINT_FORMAT = "Equipment Supplier Statement A4"
TEMPLATE = ("card", "card", "report", "equipment_supplier_statement", "equipment_supplier_statement.html")

MONEY_FIELDS = (
	("label", 19, "text"),
	("shift", 6.5, "shift"),
	("first_date", 9, "date"),
	("last_date", 9, "date"),
	("working_days", 6, "int"),
	("hours", 7.5, "num"),
	("hourly_rate", 8, "num"),
	("amount", 9, "num"),
	("additions", 7.5, "num"),
	("deductions", 7.5, "num"),
	("net", 8, "num"),
)
OWNED_FIELDS = (
	("label", 36, "text"),
	("shift", 10, "shift"),
	("first_date", 13, "date"),
	("last_date", 13, "date"),
	("working_days", 11, "int"),
	("hours", 14, "num"),
)
# owner 2026-12-02: printed only when a row has a value (not empty, not zero); the description, the dates, the
# working days, the hours, the amount and the net always print
OPTIONAL_FIELDS = ("shift", "hourly_rate", "additions", "deductions")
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
# the report's Link filters (script report filters live in its JS): frappe checks the user may read each value
LINK_FILTERS = [
	{"fieldname": "supplier", "fieldtype": "Link", "options": "Card Equipment Supplier"},
	{"fieldname": "equipment", "fieldtype": "Link", "options": "Card Equipment"},
	{"fieldname": "equipment_type", "fieldtype": "Link", "options": "Card Equipment Type"},
]
PAGE_MARGINS = {"margin-top": "10mm", "margin-bottom": "10mm", "margin-left": "10mm", "margin-right": "10mm"}


@frappe.whitelist(methods=["POST"])
def download_pdf(
	filters: str | dict | None = None,
	print_format: str | None = None,
	letter_head: str | None = None,
	orientation: str | None = None,
):
	"""Send the statement as a PDF file (Chrome generator). Same permissions as
	running and printing the report; the company is checked by the report."""
	filters = frappe._dict(frappe.parse_json(filters) if isinstance(filters, str) else (filters or {}))
	# filter values are plain values only: a list or object never reaches the page given to Chrome
	if any(isinstance(value, list | dict) for value in filters.values()):
		frappe.throw(_("Invalid filters"))
	report = get_report_doc(REPORT)
	if not frappe.has_permission(report.ref_doctype, "print"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	filters.company = resolve_company(filters)
	# owner 2026-12-02: the print format, letter head and orientation chosen on the report print page
	choices = print_choices(print_format, letter_head, orientation)
	fmt = chosen_format(REPORT, PRINT_FORMAT, choices.print_format)

	# the standard report run: report and filter-value permissions, rows filtered by the user's permissions
	result = run(
		REPORT, filters=frappe.as_json(filters), ignore_prepared_report=True, js_filters=LINK_FILTERS
	)
	if filters.get("include_draft") is None:
		# the same fallback as the report, so the print says when draft cards are included
		filters.include_draft = setting("include_draft_in_reports")
	parts = letter_head_parts(choices.letter_head, filters)
	if fmt:
		html = template_page(
			REPORT,
			fmt,
			filters,
			result.get("columns"),
			result.get("result"),
			result.get("report_summary"),
			parts,
			choices.orientation,
		)
	else:
		html = build_html(
			filters,
			result.get("columns"),
			result.get("result"),
			result.get("message"),
			result.get("report_summary"),
		)
		html = with_letter_head(html, parts)
	make_access_log(report_name=REPORT, file_type="PDF", method="PDF", filters=frappe.as_json(filters))

	from frappe.utils.pdf import get_chrome_pdf

	pdf = get_chrome_pdf(
		None, html, pdf_options(PAGE_MARGINS, choices.orientation), None, pdf_generator="chrome"
	)
	if not pdf:
		frappe.throw(_("The PDF could not be created. Check the Chrome PDF generator."))
	frappe.local.response.filename = _(REPORT) + ".pdf"
	frappe.local.response.filecontent = pdf
	frappe.local.response.type = "pdf"


@functools.cache
def template_style():
	"""The <style> block of the browser print template (one source for both paths)."""
	template = frappe.read_file(frappe.get_app_path(*TEMPLATE)) or ""
	match = re.search(r"<style>.*?</style>", template, flags=re.S)
	if not match:
		frappe.throw(_("The statement print template has no style block."))
	return match.group(0)


def build_html(filters, columns, data, message, summary):
	esc = frappe.utils.escape_html
	label_of = {c.get("fieldname"): c.get("label") for c in columns or [] if c and c.get("fieldname")}
	money = bool(label_of.get("net"))
	rows = [r for r in data or [] if r and not r.get("payment")]
	payments = [r for r in data or [] if r and r.get("payment") and r.get("parent_row")]

	fields = _shown_fields(MONEY_FIELDS if money else OWNED_FIELDS, rows)
	totals_width = _totals_width(fields, *(("hourly_rate", "amount") if money else ("last_date",)))
	totals = _totals(summary or [], money)

	stype = filters.get("statement_type") or ("مورد" if money else "معدات ملك")
	stype = {"مورد": _("Supplier"), "معدات ملك": _("Owned equipment")}.get(stype, stype)
	company = filters.get("company") or ""
	direction = "rtl" if is_rtl() else "ltr"

	out = [f'<div class="ess" dir="{direction}">']
	out.append(f'<div class="ess-co">{esc(company)}</div>')
	out.append(f'<div class="ess-title"><h2>{esc(_(REPORT))}</h2></div>')
	out.append('<table class="ess-meta">')
	out.append(_meta_row(_("Company"), company, _("Statement type"), stype))
	out.append(_meta_row(_("Supplier"), filters.get("supplier") or "", _("Issue date"), formatdate(today())))
	period_from, period_to = _period(filters)
	out.append(_meta_row(_("From"), period_from, _("To"), period_to))
	out.append("</table>")
	if filters.get("include_draft"):
		out.append(f'<p class="ess-note"><b>{esc(_("Includes draft cards"))}</b></p>')
	# #295: also without the money level (no current_due), whenever payments are listed
	if payments or any(s and s.get("key") == "current_due" for s in summary or []):
		note = _("Payments are submitted accounting entries only; draft journal entries are not counted.")
		out.append(f'<p class="ess-note">{esc(note)}</p>')
	if message and len(rows) < 2:
		out.append(f'<p class="ess-note">{esc(str(message))}</p>')

	out.append('<table class="ess-rows"><thead><tr><th style="width: 3%">#</th>')
	for fieldname, width, _kind in fields:
		out.append(f'<th style="width: {_num_css(width)}%">{esc(label_of.get(fieldname) or "")}</th>')
	out.append("</tr></thead><tbody>")
	n = 0
	parents = {r.get("parent_row") for r in rows}
	for row in rows:
		is_total = row.get("row_id") == "TOTAL"
		is_group = not is_total and not row.get("indent")
		is_eq = not is_total and row.get("indent") == 1 and row.get("row_id") in parents
		numbered = not is_total and not is_group and not is_eq
		if numbered:
			n += 1
		css = "ess-total" if is_total else ("ess-group" if is_group else ("ess-eq" if is_eq else "ess-card"))
		out.append(f'<tr class="{css}"><td class="ess-c">{n if numbered else ""}</td>')
		for field in fields:
			kind = field[2]
			cell_css = {"num": "ess-num", "int": "ess-c", "date": "ess-c", "shift": "ess-s"}.get(
				kind, "ess-t"
			)
			out.append(f'<td class="{cell_css}">{_cell(row, field)}</td>')
		out.append("</tr>")
	out.append("</tbody></table>")

	if totals:
		out.append(f'<table class="ess-totals" style="width: {_num_css(totals_width)}%">')
		out.append(f'<thead><tr><th colspan="2">{esc(_("Statement totals"))}</th></tr></thead><tbody>')
		for item in totals:
			value = item.get("value")
			if item.get("datatype") == "Int":
				shown = esc("" if value is None else str(value))
			else:
				shown = _num(value)
			out.append(
				f'<tr><td class="ess-k">{esc(item.get("label") or "")}</td><td class="ess-v">{shown}</td></tr>'
			)
		out.append("</tbody></table>")

	for item in summary or []:
		if item and item.get("key") in RANGE_INFO and flt(item.get("value")):
			out.append(
				f'<p class="ess-note"><b>{esc(item.get("label") or "")}: {_num(item.get("value"))}</b></p>'
			)
	if payments:
		out.append(_payments_table(payments))

	signs = [_("Accountant signature"), _("Reviewer signature")]
	if money:
		signs.append(_("Supplier signature"))
	out.append('<div class="ess-end"><table class="ess-signs"><tr>')
	for sign in signs:
		out.append(f'<td><span class="ess-line"></span>{esc(sign)}</td>')
	out.append("</tr></table>")
	issued = _("Issued by the electronic system of {0}").format(company)
	out.append(f'<p class="ess-issued">{esc(issued)}</p></div></div>')

	lang = esc(frappe.local.lang or "en")
	return (
		f'<!DOCTYPE html><html lang="{lang}" dir="{direction}"><head><meta charset="utf-8">'
		f"<title>{esc(_(REPORT))}</title>{template_style()}</head><body>{''.join(out)}</body></html>"
	)


def _with_stopped_hours(fields, rows):
	"""FR-118: billable stopped hours print right after the hours, only when a row has them; the
	approved column set and widths are unchanged otherwise (the widths are re-spread below)."""
	if not _has_value(rows, "stopped_hours"):
		return list(fields)
	result = []
	for field in fields:
		result.append(field)
		if field[0] == "hours":
			result.append(("stopped_hours", STOPPED_HOURS_WIDTH, "num"))
	return result


def _filled(value):
	"""A value counts when it is not empty and not zero (a text such as the shift counts as it is)."""
	if value is None or value == "":
		return False
	try:
		return float(value) != 0
	except (TypeError, ValueError):
		return True


def _has_value(rows, fieldname):
	return any(_filled(r.get(fieldname)) for r in rows)


def _shown_fields(fields, rows):
	"""An optional column prints only when a row has a value; the other columns
	share the freed width (97% of the table; '#' takes 3%)."""
	fields = _with_stopped_hours(fields, rows)
	shown = [f for f in fields if f[0] not in OPTIONAL_FIELDS or _has_value(rows, f[0])]
	total = sum(f[1] for f in shown)
	return [(f[0], math.floor(f[1] * 9700 / total + 0.5) / 100, f[2]) for f in shown]


def _totals_width(fields, *starts):
	"""The width from the first shown column of ``starts`` to the end (a rate column may be hidden)."""
	width = 0
	counting = False
	for fieldname, field_width, _kind in fields:
		if fieldname in starts:
			counting = True
		if counting:
			width += field_width
	return max(35, min(60, math.floor(width + 0.5)))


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


def _payments_table(payments):
	"""The supplier debits of the range (date, voucher, remark, amount) — submitted entries only."""
	esc = frappe.utils.escape_html
	out = ['<table class="ess-rows ess-pay"><thead><tr><th style="width: 3%">#</th>']
	for label, width in (
		(_("Payment date"), 12),
		(_("Voucher"), 20),
		(_("Remarks"), 50),
		(_("Payment amount"), 15),
	):
		out.append(f'<th style="width: {width}%">{esc(label)}</th>')
	out.append("</tr></thead><tbody>")
	for n, p in enumerate(payments, start=1):
		out.append(
			f'<tr class="ess-card"><td class="ess-c">{n}</td>'
			f'<td class="ess-c">{esc(formatdate(p.get("posting_date")) if p.get("posting_date") else "")}</td>'
			f'<td class="ess-t">{esc(p.get("voucher_no") or "")}</td>'
			f'<td class="ess-t">{esc(p.get("remarks") or "")}</td>'
			f'<td class="ess-num">{_num(p.get("net"))}</td></tr>'
		)
	out.append("</tbody></table>")
	return f'<p class="ess-sub">{esc(_("Payments in the period"))}</p>' + "".join(out)


def _period(filters):
	"""First day of the start month to the last day of the end month; a date range prints its own dates."""
	if filters.get("from_date") and filters.get("to_date"):
		return formatdate(getdate(filters.get("from_date"))), formatdate(getdate(filters.get("to_date")))

	def day(month, year, last):
		month, year = cint(month), cint(year)
		if not month or not year:
			return ""
		d = calendar.monthrange(year, month)[1] if last else 1
		return formatdate(getdate(f"{year}-{month:02d}-{d:02d}"))

	to_month = filters.get("to_month") or filters.get("from_month")
	to_year = filters.get("to_year") or filters.get("from_year")
	return day(filters.get("from_month"), filters.get("from_year"), False), day(to_month, to_year, True)


def _meta_row(label1, value1, label2, value2):
	esc = frappe.utils.escape_html
	return (
		f'<tr><td class="ess-ml">{esc(label1)}</td><td>{esc(value1)}</td>'
		f'<td class="ess-ml">{esc(label2)}</td><td>{esc(value2)}</td></tr>'
	)


def _cell(row, field):
	fieldname, _width, kind = field
	value = row.get(fieldname)
	if kind == "date":
		return frappe.utils.escape_html(formatdate(value)) if value else ""
	if kind == "num":
		return _num(value)
	if kind == "int":
		return "" if value is None else frappe.utils.escape_html(str(value))
	if kind == "shift":
		# stored as the Arabic option value ("نهاري + ليلي" on a row above the cards); shown in the user's language
		return (
			frappe.utils.escape_html(" + ".join(_(part) for part in str(value).split(" + "))) if value else ""
		)
	return frappe.utils.escape_html("" if value is None else str(value))


def _num(value):
	return "" if value is None or value == "" else fmt_money(flt(value), precision=2)


def _num_css(value):
	return f"{value:g}"
