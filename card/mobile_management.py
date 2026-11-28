# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""CARD Mobile management view (issue #358): all equipment, projects and monthly cards for a review role.

Card Supervisor, Card Manager and System Manager see every machine, project and card of their permitted
companies and projects, whoever operates it. A Card Operator or Card User never passes the role check. No role
receives any money here, Card Manager and System Manager included: nothing in this module reads or computes an
amount, revenue, cost or result (DEC-20261128-004). A Card Supervisor reads monthly cards on mobile only,
through the fixed allowlist of ``card.mobile_scope`` (Owner decision 2026-11-28 19:10 item 4, DEC-20261128-003).
Reads only."""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

from card.field_privacy import can_view_money
from card.materials import ENDED_STATUS, REVIEW_ROLES, has_any_role
from card.mobile_scope import can_read, scoped_rows

# a fleet or a month of cards is hundreds of rows; the cap only protects the phone from a runaway list
MAX_ROWS = 2000


def _require_reviewer():
	from card.mobile import has_app_permission

	if (
		frappe.session.user == "Guest"
		or not has_any_role(REVIEW_ROLES)
		or not has_app_permission(require_employee=False)
	):
		frappe.throw(_("Not permitted"), frappe.PermissionError)


def sees_terms():
	"""Read on permlevel 1 of Card Equipment: the level of the ownership field, which a Card Supervisor does not read."""
	return can_view_money("Card Equipment", level=1)


def _select_options(doctype, fieldname):
	field = frappe.get_meta(doctype).get_field(fieldname)
	return [o for o in (field.options or "").split("\n") if o] if field else []


def _capped(rows):
	"""The rows cut at MAX_ROWS, and whether any were left out (the query asked for one row more)."""
	return {"rows": rows[:MAX_ROWS], "truncated": len(rows) > MAX_ROWS}


@frappe.whitelist(methods=["GET"])
def get_management_context():
	"""The ownership and status choices of the fleet filters. The ownership
	choices are empty for a user who does not read the permlevel 1 ownership field."""
	_require_reviewer()
	return {
		"ownership": _select_options("Card Equipment", "ownership") if sees_terms() else [],
		"status": _select_options("Card Equipment", "status"),
		# False only for a role that has neither a DocPerm nor the mobile-only grant: the cards screen says so
		"cards": can_read("Card Monthly Card"),
	}


@frappe.whitelist(methods=["GET"])
def list_all_equipment(ownership: str | None = None, project: str | None = None, status: str | None = None):
	"""Every machine that is not ended (stopped and in-maintenance machines stay in the fleet) in the user's permitted
	companies and projects, whoever operates it, with optional filters, as ``{"rows", "truncated"}``
	(``truncated`` is true when more than MAX_ROWS machines matched). No money. ``ownership`` (permlevel 1) is
	returned, offered and accepted only for a user who reads that level."""
	_require_reviewer()
	terms = sees_terms()
	filters = {"status": ["!=", ENDED_STATUS]}
	if ownership:
		if not terms:
			frappe.throw(_("Not permitted"), frappe.PermissionError)
		if ownership not in _select_options("Card Equipment", "ownership"):
			frappe.throw(_("Unsupported filter value"), frappe.ValidationError)
		filters["ownership"] = ownership
	if status:
		if status == ENDED_STATUS or status not in _select_options("Card Equipment", "status"):
			frappe.throw(_("Unsupported filter value"), frappe.ValidationError)
		filters["status"] = status
	if project:
		filters["current_project"] = project
	fields = ["name", "equipment_name", "status", "operator_name", "plate_no"]
	return _capped(
		scoped_rows(
			"Card Equipment",
			[*fields, *(["ownership"] if terms else [])],
			filters,
			project_field="current_project",
			order_by="current_project asc, equipment_name asc, name asc",
			limit=MAX_ROWS + 1,
		)
	)


def _period(year, month):
	today = getdate(nowdate())
	try:
		year = today.year if year in (None, "") else int(year)
		month = today.month if month in (None, "") else int(month)
	except (TypeError, ValueError):
		frappe.throw(_("Invalid period"), frappe.ValidationError)
	if not (1 <= month <= 12 and 2000 <= year <= 2100):
		frappe.throw(_("Invalid period"), frappe.ValidationError)
	return year, f"{month:02d}"


def _card_fields():
	return [
		"name",
		"equipment",
		"equipment_name",
		"project",
		"docstatus",
		"working_days",
		"total_working_hours",
		"company",
	]


@frappe.whitelist(methods=["GET"])
def list_monthly_cards(year: int | None = None, month: int | None = None):
	"""Monthly cards of a period (default: the current month), draft and submitted, as ``{"rows", "truncated"}``
	(``truncated`` is true when more than MAX_ROWS cards matched). No amount for any role (DEC-20261128-004);
	a Card Supervisor gets only the allowlisted fields (DEC-20261128-003)."""
	_require_reviewer()
	year, month = _period(year, month)
	return _capped(
		scoped_rows(
			"Card Monthly Card",
			_card_fields(),
			{"docstatus": ["<", 2], "year": year, "month": month},
			project_field="project",
			order_by="project asc, equipment_name asc, name asc",
			limit=MAX_ROWS + 1,
		)
	)


@frappe.whitelist(methods=["GET"])
def list_projects(year: int | None = None, month: int | None = None):
	"""One row per project of the permitted scope: machines now on it and the period's working hours
	and cards. No revenue, cost or result for any role (DEC-20261128-004)."""
	_require_reviewer()
	year, month = _period(year, month)
	fleet = scoped_rows(
		"Card Equipment",
		["name"],
		{"status": ["!=", ENDED_STATUS]},
		project_field="current_project",
	)
	projects = {}
	for row in fleet:
		entry = projects.setdefault(row.current_project or "", _empty_project())
		entry["equipment"] += 1
	for card in scoped_rows(
		"Card Monthly Card",
		["project", "total_working_hours"],
		{"docstatus": ["<", 2], "year": year, "month": month},
		project_field="project",
	):
		entry = projects.setdefault(card.project or "", _empty_project())
		entry["cards"] += 1
		entry["hours"] += flt(card.total_working_hours)
	return [
		{"project": project or None, **entry, "hours": flt(entry["hours"], 2)}
		for project, entry in sorted(projects.items())
	]


def _empty_project():
	return {"equipment": 0, "cards": 0, "hours": 0.0}
