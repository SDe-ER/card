# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""CARD Mobile reports (issue #369, FR-213; Owner decision DEC-20261130-002 phase (g)).

The phone runs the Card reports with the filters and the permissions of Desk. Nothing here calculates: the rows come
from ``frappe.desk.query_report.run`` on the standard report (the call Desk's report view makes), so every column,
amount and money-level reduction is the Desk answer.

- Which reports the user sees: the Report documents of module Card that ``get_report_doc`` lets him run (report
  roles, "Role Permission for Page and Report" override, ``report`` right on the reference DocType), and that
  ``card.mobile_report_specs`` can draw a filter form for. No role list is written here.
- The filters: ``card.mobile_report_specs`` (the same field names as the report's Desk JavaScript; a test compares
  them). A filter value is checked for its type; the report itself checks the company (``resolve_company``) and the
  Link values (``run`` with the Link filters, as the Desk statements do).
- Export: CSV only through the Desk function ``frappe.desk.query_report.export_query``, which the phone posts to
  directly; the catalog says per report whether the user holds the export right on the reference DocType. No PDF
  here: the Desk has no server PDF for these reports (the two statements have theirs, in ``card.mobile_statements``).

Read only: no write action, no ``ignore_permissions``."""

import re

import frappe
import frappe.permissions  # not loaded by `import frappe` alone
from frappe import _
from frappe.desk.query_report import get_report_doc, run
from frappe.desk.search import search_link
from frappe.utils import cint, cstr, get_first_day, get_last_day, getdate, nowdate

from card.api import card_project_options
from card.mobile_report_specs import (
	CHECK,
	COMPANY,
	DATE,
	FLOAT,
	INT,
	LINK,
	PROJECT,
	SELECT,
	SPECS,
)
from card.report_access import permitted_companies

# the most rows one answer carries; the screen shows how many there are in all and shows them page by page
ROW_CAP = 300
SEARCH_PAGE = 20
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
COLUMN_KEYS = ("fieldname", "label", "fieldtype", "options", "hidden", "width")


def _refuse():
	frappe.throw(_("Not permitted"), frappe.PermissionError)


def _invalid():
	frappe.throw(_("Invalid filters"))


def _may_run(report_name):
	"""The Desk rule for running the report, as ``frappe.desk.query_report.run`` applies it."""
	logged = len(frappe.local.message_log)
	try:
		get_report_doc(report_name)
	except (frappe.PermissionError, frappe.ValidationError, frappe.DoesNotExistError):
		# the refusal is an answer here, not a message for the user's screen; messages queued earlier stay
		del frappe.local.message_log[logged:]
		return False
	return True


def _card_reports():
	"""The enabled standard Card reports that exist on this site, in the order of the specs."""
	existing = set(
		frappe.get_all(
			"Report", filters={"module": "Card", "is_standard": "Yes", "disabled": 0}, pluck="name"
		)
	)
	return [name for name in SPECS if name in existing]


def runnable_reports():
	"""The Card reports the user may run on Desk and the phone can draw a form for."""
	if frappe.session.user == "Guest":
		return []
	return [name for name in _card_reports() if _may_run(name)]


def reports_available():
	"""True when the user may run at least one report here (the menu entry of the phone follows it)."""
	if frappe.session.user == "Guest":
		return False
	return any(_may_run(name) for name in _card_reports())


def _require(report):
	if not isinstance(report, str) or report not in SPECS or report not in _card_reports():
		_refuse()
	if not _may_run(report):
		_refuse()
	return SPECS[report]


def _default_company(companies):
	return next(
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


def _default(token, company):
	"""A default of the specs as the Desk JavaScript computes it, from the server's date."""
	if token is None:
		return None
	if token == "$company":
		return company
	today = getdate(nowdate())
	previous = get_first_day(today, 0, -1)
	computed = {
		"today": today.isoformat(),
		"month_start": get_first_day(today).isoformat(),
		"month_end": get_last_day(today).isoformat(),
		"year_start": today.replace(month=1, day=1).isoformat(),
		"year_end": today.replace(month=12, day=31).isoformat(),
		"prev_month": f"{previous.month:02d}",
		"prev_year": previous.year,
		"this_month": f"{today.month:02d}",
		"this_year": today.year,
	}
	return computed.get(token, token) if isinstance(token, str) else token


def _describe(report, spec, company, user_can_export):
	filters = []
	for field in spec:
		options = field["options"]
		if field["fieldtype"] == SELECT:
			options = [{"value": v, "label": _(label) if label else ""} for v, label in options]
		filters.append(
			{
				"fieldname": field["fieldname"],
				"label": _(field["label"]),
				"fieldtype": field["fieldtype"],
				"reqd": field["reqd"],
				"default": _default(field["default"], company),
				"options": options,
			}
		)
	return {
		"name": report,
		"label": _(report),
		"ref_doctype": frappe.get_cached_value("Report", report, "ref_doctype"),
		"can_export": user_can_export(report),
		"filters": filters,
	}


def _can_export(report):
	ref = frappe.get_cached_value("Report", report, "ref_doctype")
	return bool(ref and frappe.permissions.can_export(ref, raise_exception=False))


@frappe.whitelist(methods=["GET"])
def list_reports():
	"""What the Reports screen needs: the reports the user may run on Desk with the filter form of each, the companies
	he may see and the company Desk would preselect. A user who may run none is refused (no menu entry either)."""
	names = runnable_reports()
	if not names:
		_refuse()
	companies = permitted_companies()
	company = _default_company(companies)
	return {
		"reports": [_describe(name, SPECS[name], company, _can_export) for name in names],
		"companies": companies,
		"company": company,
	}


def _typed(field, value):
	"""One filter value as its type allows; anything else is refused."""
	kind = field["fieldtype"]
	if kind in (COMPANY, PROJECT, LINK):
		if not isinstance(value, str):
			_invalid()
		return value
	if kind == DATE:
		if not isinstance(value, str) or not DATE_RE.match(value):
			_invalid()
		try:
			getdate(value)
		except Exception:
			_invalid()
		return value
	if kind == INT:
		if isinstance(value, bool) or not isinstance(value, int | str):
			_invalid()
		try:
			return int(value)
		except ValueError:
			_invalid()
	if kind == FLOAT:
		if isinstance(value, bool) or not isinstance(value, int | float | str):
			_invalid()
		try:
			return float(value)
		except ValueError:
			_invalid()
	if kind == CHECK:
		if value not in (0, 1, True, False, "0", "1"):
			_invalid()
		return cint(value)
	if kind == SELECT:
		if not isinstance(value, str) or value not in [v for v, _label in field["options"]]:
			_invalid()
		return value
	_invalid()


def _filters(spec, raw):
	"""The filters as plain typed values of the report's own filter names; an unknown name, a list or an object is
	refused. An empty value is not sent to the report (as the Desk filter bar does)."""
	value = frappe.parse_json(raw) if isinstance(raw, str) else raw
	if value is None:
		value = {}
	if not isinstance(value, dict):
		_invalid()
	fields = {f["fieldname"]: f for f in spec}
	if set(value) - set(fields):
		_invalid()
	clean = {}
	for key, item in value.items():
		if item is None or item == "":
			continue
		clean[key] = _typed(fields[key], item)
	return clean


def _refuse_foreign_company(company):
	"""A company that no Company User Permission of the user names (or that does not exist) is refused before the
	report run, as Desk's own PDF functions do: a refusal inside the run writes an Error Log row, and a read never
	writes. A company the user may see for some DocTypes only is left to the report (``resolve_company``)."""
	if not company:
		return
	entries = frappe.permissions.get_user_permissions(frappe.session.user).get("Company") or []
	allowed = (
		{entry.get("doc") for entry in entries} if entries else set(frappe.get_all("Company", pluck="name"))
	)
	if company not in allowed:
		frappe.throw(
			_("You are not permitted to view data of company {0}").format(company), frappe.PermissionError
		)


def _link_filters(spec):
	return [
		{"fieldname": f["fieldname"], "fieldtype": "Link", "options": f["options"]}
		for f in spec
		if f["fieldtype"] == LINK
	]


def _column(column):
	out = {key: column.get(key) for key in COLUMN_KEYS if column.get(key) is not None}
	out["fieldtype"] = out.get("fieldtype") or "Data"
	if isinstance(out.get("label"), str) and out["label"]:
		out["label"] = _(out["label"])
	return out


def _total_dict(total, columns):
	if isinstance(total, dict):
		return total
	return {c["fieldname"]: v for c, v in zip(columns, total, strict=False) if v not in (None, "")}


@frappe.whitelist(methods=["GET"])
def get_report(report: str, filters: str | dict | None = None):
	"""The report as the Desk returns it (columns, rows, summary tiles, message), run with the user's permissions.
	At most ``ROW_CAP`` rows; ``total`` is the number of rows the report returned and ``total_row`` the Desk total
	row of a report that has one."""
	spec = _require(report)
	clean = _filters(spec, filters)
	_refuse_foreign_company(clean.get("company"))
	result = run(
		report,
		filters=frappe.as_json(clean),
		ignore_prepared_report=True,
		js_filters=_link_filters(spec),
	)
	columns = result.get("columns") or []
	rows = list(result.get("result") or [])
	total_row = None
	if result.get("add_total_row") and rows:
		total_row = _total_dict(rows.pop(), columns)
	total = len(rows)
	return {
		"report": report,
		"label": _(report),
		"columns": [_column(c) for c in columns],
		"rows": rows[:ROW_CAP],
		"total": total,
		"capped": total > ROW_CAP,
		"row_cap": ROW_CAP,
		"total_row": total_row,
		"summary": result.get("report_summary") or [],
		"message": result.get("message"),
	}


@frappe.whitelist(methods=["GET"])
def search_filter_values(
	report: str, fieldname: str, txt: str | None = None, company: str | None = None, start: int = 0
):
	"""One page of the values a filter may take, as the Desk filter of the same field offers them: the company list,
	the Desk project query (``card.api.card_project_options``) or the Desk link search of the DocType under the
	user's own read right and User Permissions (``frappe.desk.search.search_link``). ``more`` says there is a next
	page. Reads only."""
	spec = _require(report)
	field = next((f for f in spec if f["fieldname"] == fieldname), None)
	if not field or field["fieldtype"] not in (COMPANY, PROJECT, LINK):
		_refuse()
	text = cstr(txt).strip()[:140]
	company = company if isinstance(company, str) and company else None
	if company and company not in permitted_companies():
		return {"rows": [], "more": False}
	if field["fieldtype"] == COMPANY:
		needle = text.lower()
		return {
			"rows": [{"value": c, "label": c} for c in permitted_companies() if needle in c.lower()][
				:SEARCH_PAGE
			],
			"more": False,
		}
	if field["fieldtype"] == PROJECT:
		return {"rows": card_project_options(text, company), "more": False}
	narrow = {}
	for key, value in (field.get("link_filters") or {}).items():
		if value == "$company":
			if not company:
				continue
			value = company
		narrow[key] = value
	found = search_link(
		field["options"],
		text,
		filters=narrow or None,
		page_length=SEARCH_PAGE + 1,
		start=max(cint(start), 0),
	)
	return {
		"rows": [
			{
				"value": row["value"],
				"label": row.get("label") or row["value"],
				"description": row.get("description") or "",
			}
			for row in found[:SEARCH_PAGE]
		],
		"more": len(found) > SEARCH_PAGE,
	}
