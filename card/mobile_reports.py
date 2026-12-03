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
- Export: CSV through ``export_report`` (POST), which runs the same allow-list, filter typing, company and Link-value
  checks as ``get_report`` and then hands the checked filters to the Desk function
  ``frappe.desk.query_report.export_query`` (which checks the user's export right on the reference DocType). The
  catalog says per report whether the user holds that right. No PDF here: the Desk has no server PDF for these
  reports (the two statements have theirs, in ``card.mobile_statements``).

Read only: no write action, no ``ignore_permissions``."""

import math
import re

import frappe
import frappe.permissions  # not loaded by `import frappe` alone
from frappe import _
from frappe.desk.query_report import export_query, get_report_doc, run, validate_filters_permissions
from frappe.desk.search import search_link
from frappe.utils import add_days, cint, cstr, date_diff, get_first_day, get_last_day, getdate, nowdate

from card.api import card_project_options
from card.mobile_report_specs import (
	CHECK,
	COMPANY,
	COMPANY_DOCTYPES,
	DATE,
	FLOAT,
	INT,
	LINK,
	PROJECT,
	SELECT,
	SPECS,
)
from card.report_access import permitted_companies

# the most rows one answer carries (a page); ``start`` asks the next page of the same report
ROW_CAP = 300
SEARCH_PAGE = 20
# the longest period one request may cover: a full fiscal year and the year it is compared with
MAX_SPAN_DAYS = 732
MAX_SPAN_MONTHS = 24
YEAR_MIN, YEAR_MAX = 2000, 2100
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


def _candidates(names):
	"""The reports the user's roles can open, from two queries and no document load: a report with no role (Frappe opens
	it to everyone), one that names a role the user holds, or one with a "Role Permission for Page and Report"
	override. ``_may_run`` (the Desk rule) then decides each. A user with none of these (Card Operator) costs two
	queries."""
	if not names:
		return []
	roles = set(frappe.get_roles())
	named = {}
	for row in frappe.get_all(
		"Has Role", filters={"parenttype": "Report", "parent": ["in", names]}, fields=["parent", "role"]
	):
		named.setdefault(row.parent, set()).add(row.role)
	overridden = set(frappe.get_all("Custom Role", filters={"report": ["in", names]}, pluck="report"))
	return [n for n in names if not named.get(n) or named[n] & roles or n in overridden]


def runnable_reports():
	"""The Card reports the user may run on Desk and the phone can draw a form for."""
	if frappe.session.user == "Guest":
		return []
	return [name for name in _candidates(_card_reports()) if _may_run(name)]


def reports_available():
	"""True when the user may run at least one report here (the menu entry of the phone follows it)."""
	if frappe.session.user == "Guest":
		return False
	return any(_may_run(name) for name in _candidates(_card_reports()))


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
			day = getdate(value)
		except Exception:
			_invalid()
		if not YEAR_MIN <= day.year <= YEAR_MAX:
			_invalid()
		return value
	if kind == INT:
		if isinstance(value, bool) or not isinstance(value, int | str):
			_invalid()
		try:
			number = int(value)
		except ValueError:
			_invalid()
		if field["fieldname"].endswith("year") and not YEAR_MIN <= number <= YEAR_MAX:
			_invalid()
		return number
	if kind == FLOAT:
		if isinstance(value, bool) or not isinstance(value, int | float | str):
			_invalid()
		try:
			number = float(value)
		except ValueError:
			_invalid()
		if not math.isfinite(number):
			_invalid()
		return number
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
	try:
		value = frappe.parse_json(raw) if isinstance(raw, str) else raw
	except ValueError:
		_invalid()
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
	# a field the report requires is required here too: the report must never be the one that refuses an absent value
	if any(f["reqd"] and f["fieldtype"] != CHECK and f["fieldname"] not in clean for f in spec):
		_invalid()
	_check_period(spec, clean)
	return clean


def _check_period(spec, clean):
	"""A period runs forwards and is no longer than a fiscal year plus the year it is compared with, whatever the
	request leaves out: with no dates at all the last ``MAX_SPAN_DAYS`` days up to today are used (the screen has no
	"all history" run); one end alone is refused (the other end is the user's to say). A month range without its end
	is one month, as the reports read it."""
	names = {f["fieldname"] for f in spec}
	if {"from_date", "to_date"} <= names:
		start, end = clean.get("from_date"), clean.get("to_date")
		if start and end:
			if not 0 <= date_diff(end, start) < MAX_SPAN_DAYS:
				_invalid()
		elif start or end:
			_invalid()
		else:
			clean["to_date"] = nowdate()
			clean["from_date"] = add_days(clean["to_date"], 1 - MAX_SPAN_DAYS)
	if {"from_month", "from_year"} <= names and clean.get("from_month") and clean.get("from_year"):
		first = clean["from_year"] * 12 + int(clean["from_month"])
		last = (clean.get("to_year") or clean["from_year"]) * 12 + int(
			clean.get("to_month") or clean["from_month"]
		)
		if not 0 <= last - first < MAX_SPAN_MONTHS:
			_invalid()


def _refuse_foreign_company(report, company):
	"""A company the user may not see for the report's DocType is refused before the report run, as Desk's own PDF
	functions do: a refusal inside the run writes an Error Log row, and a read never writes. The rule is the one the
	reports apply (``card.report_access.permitted_companies``: a Company User Permission counts for the DocType when
	it applies to every DocType or to that one), over every DocType the report scopes the company by
	(``COMPANY_DOCTYPES``, the arguments of its own ``resolve_company``)."""
	if not company:
		return
	doctypes = COMPANY_DOCTYPES.get(report) or (frappe.get_cached_value("Report", report, "ref_doctype"),)
	if company not in permitted_companies(*doctypes):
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


def _checked(report, filters):
	"""The allow-listed report with its filters typed and checked: the report is one the user may run, the values are
	of the report's own filter names and types, the period is bounded, the company is one the user may see and every
	Link value is one he may read (the check ``run`` makes for ``js_filters``, made here so that an export has it too)."""
	spec = _require(report)
	clean = _filters(spec, filters)
	_refuse_foreign_company(report, clean.get("company"))
	validate_filters_permissions(report, frappe.as_json(clean), js_filters=_link_filters(spec))
	return spec, clean


@frappe.whitelist(methods=["GET"])
def get_report(report: str, filters: str | dict | None = None, start: int = 0):
	"""The report as the Desk returns it (columns, rows, summary tiles, message), run with the user's permissions.
	At most ``ROW_CAP`` rows from row ``start`` on: ``total`` is the number of rows the report returned (the whole
	report, whatever the page), ``more`` says rows follow this page, and ``total_row`` is the Desk total row of a
	report that has one, the total of ALL rows. Each page runs the report again (the Desk has no paging either)."""
	spec, clean = _checked(report, filters)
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
	start = min(max(cint(start), 0), total)
	return {
		"report": report,
		"label": _(report),
		"columns": [_column(c) for c in columns],
		"rows": rows[start : start + ROW_CAP],
		"total": total,
		"start": start,
		"more": start + ROW_CAP < total,
		"row_cap": ROW_CAP,
		"total_row": total_row,
		"summary": result.get("report_summary") or [],
		"message": result.get("message"),
	}


@frappe.whitelist(methods=["POST"])
def export_report(report: str, filters: str | dict | None = None):
	"""The CSV of the report, all its rows, as the Desk exports it. The checks are those of ``get_report``; the file
	is then made by ``frappe.desk.query_report.export_query`` with the checked filters, and that function refuses a
	user who lacks the export right on the report's DocType. Nothing is written."""
	_spec, clean = _checked(report, filters)
	frappe.permissions.can_export(
		frappe.get_cached_value("Report", report, "ref_doctype"), raise_exception=True
	)
	saved = frappe.local.form_dict
	frappe.local.form_dict = frappe._dict(
		report_name=report, file_format_type="CSV", filters=frappe.as_json(clean)
	)
	try:
		export_query()
	finally:
		frappe.local.form_dict = saved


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
