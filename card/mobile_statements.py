# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""CARD Mobile customer and supplier statements (issues #365 and #369, FR-211; Owner decision DEC-20261130-002
phase (e)).

The phone shows the Equipment Customer Statement and the Equipment Supplier Statement with the SAME server logic
and the SAME server PDF as Desk. Nothing here calculates: the rows come from ``frappe.desk.query_report.run`` on the
standard report (the call Desk's report view and the Desk PDF make), and the PDF is the Desk ``download_pdf``
function of the report, called by its public entry point. A change of the PDF layout therefore reaches the phone
without a change here.

Access is the Desk rule and nothing more: ``get_report_doc`` refuses a user who may not run the report (report roles,
"Role Permission for Page and Report" override, ``report`` right on the reference DocType). The report itself checks
the company (``resolve_company``), the Link filter values and the money level. Read only: no write action, no
``ignore_permissions``; the PDF action writes the one Access Log row Desk's PDF writes."""

import frappe
from frappe import _
from frappe.desk.query_report import get_report_doc, run
from frappe.utils import cint

from card.api import card_customers_query, card_suppliers_query
from card.card.report.equipment_customer_statement import statement_pdf as customer_pdf
from card.card.report.equipment_supplier_statement import statement_pdf as supplier_pdf
from card.report_access import permitted_companies, resolve_company
from card.settings import setting

CUSTOMER = "customer"
SUPPLIER = "supplier"
KINDS = (CUSTOMER, SUPPLIER)
PAGE_MAX = 50
# the filters the phone sends: the report's own filter names; anything else is refused
FILTER_KEYS = frozenset(
	{
		"company",
		"customer",
		"supplier",
		"statement_type",
		"from_month",
		"from_year",
		"to_month",
		"to_year",
		"from_date",
		"to_date",
		"include_draft",
	}
)
SCALARS = (str, int, float, bool)
# these filters name a record or a date: a number or a flag there is never valid
TEXT_KEYS = frozenset({"company", "customer", "supplier", "statement_type", "from_date", "to_date"})


def _refuse():
	frappe.throw(_("Not permitted"), frappe.PermissionError)


def _module(kind):
	if kind not in KINDS:
		_refuse()
	return customer_pdf if kind == CUSTOMER else supplier_pdf


def _may_run(kind):
	"""The Desk rule for running the report, as ``frappe.desk.query_report.run`` applies it."""
	logged = len(frappe.local.message_log)
	try:
		get_report_doc(_module(kind).REPORT)
	except (frappe.PermissionError, frappe.ValidationError, frappe.DoesNotExistError):
		# the refusal is an answer here, not a message for the user's screen; messages queued earlier stay
		del frappe.local.message_log[logged:]
		return False
	return True


def statement_access():
	"""``{customer, supplier}``: which statements the user may run on Desk (and so on the phone)."""
	if frappe.session.user == "Guest":
		return {CUSTOMER: False, SUPPLIER: False}
	return {kind: _may_run(kind) for kind in KINDS}


def _require(kind):
	module = _module(kind)
	if not _may_run(kind):
		_refuse()
	return module


def _filters(raw):
	"""The filters as plain values of the report's own filter names; a list, an object or an unknown name is refused."""
	value = frappe.parse_json(raw) if isinstance(raw, str) else raw
	if not isinstance(value, dict) or set(value) - FILTER_KEYS:
		frappe.throw(_("Invalid filters"))
	if any(v is not None and not isinstance(v, SCALARS) for v in value.values()):
		frappe.throw(_("Invalid filters"))
	if any(v is not None and not isinstance(v, str) for k, v in value.items() if k in TEXT_KEYS):
		frappe.throw(_("Invalid filters"))
	return {key: v for key, v in value.items() if v not in (None, "")}


@frappe.whitelist(methods=["GET"])
def get_statement_access():
	"""What the Statements screen needs: which statements the user may run, the companies he may see and the Desk
	defaults of the report filters. A user who may run neither is refused (no menu entry either)."""
	access = statement_access()
	if not any(access.values()):
		_refuse()
	companies = permitted_companies()
	default = next(
		(
			c
			for c in (
				frappe.defaults.get_user_default("Company"),
				frappe.defaults.get_global_default("company"),
			)
			if c in companies
		),
		companies[0] if len(companies) == 1 else None,
	)
	return {
		**access,
		"companies": companies,
		"company": default,
		"include_draft": cint(setting("include_draft_in_reports")),
		"statement_type": setting("default_statement_type"),
	}


@frappe.whitelist(methods=["GET"])
def search_parties(kind: str, txt: str | None = None, company: str | None = None, start: int = 0):
	"""One page of customers or suppliers for the picker: the Desk link query of the report (``card.api``), so a party
	shows only when it has a card in a company the user may see. Server search, ``PAGE_MAX`` rows a page; ``more``
	says there is a next page."""
	_require(kind)
	query = card_customers_query if kind == CUSTOMER else card_suppliers_query
	doctype = "Card Equipment Customer" if kind == CUSTOMER else "Card Equipment Supplier"
	rows = query(
		doctype=doctype,
		txt=txt or "",
		searchfield="name",
		start=max(cint(start), 0),
		page_len=PAGE_MAX + 1,
		filters={"company": company} if company else {},
	)
	return {
		"rows": [{"value": row[0], "label": row[1] or row[0]} for row in rows[:PAGE_MAX]],
		"more": len(rows) > PAGE_MAX,
	}


@frappe.whitelist(methods=["GET"])
def get_statement(kind: str, filters: str | dict | None = None):
	"""The statement as the report returns it (columns, rows, summary tiles, message), from the standard report run
	with the user's permissions, as the Desk PDF runs it."""
	module = _require(kind)
	filters = _filters(filters or {})
	# the company check first, as Desk's download_pdf does it: a refusal never enters the report run
	filters["company"] = resolve_company(filters)
	result = run(
		module.REPORT,
		filters=frappe.as_json(filters),
		ignore_prepared_report=True,
		js_filters=module.LINK_FILTERS,
	)
	return {
		"kind": kind,
		"report": module.REPORT,
		"columns": result.get("columns") or [],
		"rows": result.get("result") or [],
		"summary": result.get("report_summary") or [],
		"message": result.get("message"),
	}


@frappe.whitelist(methods=["POST"])
def download_statement_pdf(kind: str, filters: str | dict | None = None):
	"""The statement PDF: the Desk ``download_pdf`` of the report, called as Desk calls it (the server builds the page
	and renders it; the response is the PDF file)."""
	module = _require(kind)
	module.download_pdf(frappe.as_json(_filters(filters or {})))
