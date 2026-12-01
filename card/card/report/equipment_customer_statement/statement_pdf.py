# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""PDF of the Equipment Customer Statement with the Frappe Chrome PDF generator.

The standard report PDF uses wkhtmltopdf, which breaks Arabic letter joins (issue #324), so the
report's PDF action posts only the filters to this endpoint. The server runs the report with the
user's permissions, builds the statement itself (``card.statement_print``: the same body as the
"Equipment Customer Statement A4" print format) in the print language of the request, puts it on
the standard report print page with the Letter Head, and renders it with Chrome.

The endpoint never accepts HTML from the browser: the Chrome generator runs the page's JavaScript
and lets requests to other hosts through, so client HTML could make the server fetch internal
addresses."""

import frappe
from frappe import _
from frappe.desk.query_report import get_report_doc

from card import statement_print
from card.report_access import resolve_company

REPORT = statement_print.CUSTOMER_REPORT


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
	body = statement_print.customer_statement_body(filters, lang)
	statement_print.download(REPORT, body, lang, filters.company, filters, letterhead, no_letterhead)
