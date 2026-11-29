# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""CARD Mobile per-equipment diesel screen (issue #361; Owner decisions DEC-20261129-003 item 5).

Who sees what, enforced here on the server:

- Card Manager and System Manager: the measured litres, hours and actual litres per hour, the standard rate with its
  source, the deviation and the warning state, the fill log, and they alone record a fill from the phone
  (``register_diesel_fill``: a DRAFT Project Diesel Fill, never submitted).
- Card Supervisor: the machine's tank, the fill log and the measured figures of any machine of his permitted scope,
  without the standard rate, the deviation or the warning. The fill log is a mobile-only read through the fixed
  allowlist of ``card.mobile_scope`` (no DocPerm on Project Diesel Fill).
- Card Operator: the same figures for the machines he operates only (``card.materials.operator_equipment``).

No role gets a price, an amount, a supplier, an invoice or a ledger field here (DEC-20261128-004). The reads write
nothing. The figures come from ``card.diesel_burn``, the rule of the Diesel Variance Anomaly report."""

import frappe
from frappe import _
from frappe.utils import add_to_date, flt, getdate, now_datetime, nowdate

from card import diesel_burn
from card.field_privacy import can_view_money
from card.materials import (
	APPROVER_ROLES,
	OPERATOR_ROLE,
	REVIEW_ROLES,
	equipment_project,
	has_any_role,
	operator_equipment,
	session_employee,
)
from card.mobile import has_app_permission
from card.mobile_management import MAX_ROWS, _require_reviewer
from card.mobile_scope import scoped_rows
from card.report_access import permitted_companies
from card.settings import setting

FILL = "Project Diesel Fill"
FILL_FIELDS = ["name", "date", "litres", "docstatus", "project"]
MAX_PAGE = 50
# a retry of the same entry inside this window returns the draft it already made
RETRY_MINUTES = 10
STATE_MEASURED = "measured"

# the answer of ``get_equipment_diesel``; a manager adds MANAGER_KEYS, nobody gets another key
BASE_KEYS = (
	"equipment",
	"equipment_name",
	"tank_capacity",
	"days",
	"start",
	"end",
	"measured_litres",
	"hours",
	"actual_lph",
	"hours_basis",
	"state",
	"can_register",
)
MANAGER_KEYS = ("standard_lph", "standard_source", "deviation_pct", "threshold_pct")


def _refuse():
	frappe.throw(_("Not permitted"), frappe.PermissionError)


def _is_manager():
	"""A role that sees the standard rate, the deviation and the warning, and records fills: Card Manager or System
	Manager who also read the level of the rates (permlevel 1 of Card Equipment)."""
	return has_any_role(APPROVER_ROLES) and can_view_money("Card Equipment", level=1)


def _machine(equipment):
	"""``(row, kind)`` of the machine the user may read: ``reviewer`` (any machine of his permitted companies and
	projects) or ``operator`` (his own machine only). An unknown name and another company's machine answer alike."""
	if not equipment or not isinstance(equipment, str) or frappe.session.user == "Guest":
		_refuse()
	fields = ["name", "equipment_name", "tank_capacity", "company"]
	if has_any_role(REVIEW_ROLES):
		_require_reviewer()
		rows = scoped_rows("Card Equipment", fields, {"name": equipment}, project_field="current_project")
		if not rows:
			_refuse()
		return rows[0], "reviewer"
	if has_any_role((OPERATOR_ROLE,)) and has_app_permission():
		if equipment not in operator_equipment(session_employee()):
			_refuse()
		row = frappe.db.get_value("Card Equipment", equipment, fields, as_dict=True)
		if not row or row.company not in permitted_companies("Card Equipment"):
			_refuse()
		return row, "operator"
	_refuse()


@frappe.whitelist(methods=["GET"])
def get_equipment_diesel(equipment: str, days: int = diesel_burn.DEFAULT_DAYS):
	"""The diesel figures of one machine over a rolling window of 7 to 90 days. Everyone gets ``BASE_KEYS``; only a
	Card Manager or System Manager also gets the standard rate, the deviation and the threshold (``MANAGER_KEYS``)
	and the warning state. A role without them gets ``state`` ``measured`` or ``not_enough_data`` only. No money."""
	row, _kind = _machine(equipment)
	start, end = diesel_burn.window(days)
	figures = diesel_burn.burn(row.name, start, end)
	manager = _is_manager()
	state = figures["state"]
	if not manager:
		state = state if state == diesel_burn.STATE_NOT_ENOUGH else STATE_MEASURED
	out = {
		"equipment": row.name,
		"equipment_name": row.equipment_name,
		"tank_capacity": flt(row.tank_capacity),
		"days": (end - start).days + 1,
		"start": str(start),
		"end": str(end),
		"measured_litres": figures["measured_litres"],
		"hours": figures["hours"],
		"actual_lph": figures["actual_lph"],
		# card hours stand in for engine hours (the report's proxy)
		"hours_basis": "card_hours",
		"state": state,
		"can_register": manager,
	}
	if manager:
		for key in MANAGER_KEYS:
			out[key] = figures[key]
	return out


@frappe.whitelist(methods=["GET"])
def list_equipment_fills(equipment: str, start: int = 0, page_length: int = 20):
	"""The fill log of one machine, newest first, as ``{"rows", "has_more"}``: ``name``, ``date``, ``litres``,
	``docstatus`` (0 is a draft waiting for approval in Desk, 1 is submitted) and ``project``. Cancelled fills are
	left out. Never a price, an amount, a supplier or an invoice."""
	row, kind = _machine(equipment)
	try:
		start, page_length = int(start), int(page_length)
	except (TypeError, ValueError):
		frappe.throw(_("Invalid page"), frappe.ValidationError)
	if start < 0 or start > MAX_ROWS or not 1 <= page_length <= MAX_PAGE:
		frappe.throw(_("Invalid page"), frappe.ValidationError)
	filters = {"card_equipment": row.name, "docstatus": ["<", 2]}
	order_by = "date desc, name desc"
	limit = start + page_length + 1
	if kind == "reviewer":
		rows = scoped_rows(
			FILL, FILL_FIELDS, filters, project_field="project", order_by=order_by, limit=limit
		)
	else:
		rows = frappe.get_all(
			FILL,
			filters={**filters, "company": row.company},
			fields=FILL_FIELDS,
			order_by=order_by,
			limit_page_length=limit,
		)
	page = rows[start : start + page_length]
	return {
		"rows": [{key: r[key] for key in FILL_FIELDS} for r in page],
		"has_more": len(rows) > start + page_length,
	}


@frappe.whitelist(methods=["POST"])
def register_diesel_fill(equipment: str, litres: float, date: str | None = None, remarks: str | None = None):
	"""Record a diesel fill of one machine as a DRAFT Project Diesel Fill, for a Card Manager or System Manager only.
	Nothing is submitted or approved: the operations review and the submit stay in CARD Desk. The draft is saved with
	the normal permissions and rules of the Desk form (company, project and equipment checks); the price is set by
	the server from the company price and never returned. The same user, machine, date and litres inside ten
	minutes return the draft already made. Answers ``{"name", "status"}``."""
	if not has_any_role(APPROVER_ROLES):
		_refuse()
	row, _kind = _machine(equipment)
	frappe.has_permission(FILL, "create", throw=True)
	litres = flt(litres)
	if litres <= 0:
		frappe.throw(_("Litres must be more than zero."), frappe.ValidationError)
	day = getdate(date or nowdate())
	if day > getdate(nowdate()):
		frappe.throw(_("The fill date cannot be in the future."), frappe.ValidationError)
	if not setting("diesel_supplier"):
		frappe.throw(_("The diesel supplier is not set in Card Settings."), frappe.ValidationError)
	project = equipment_project(row.name)
	if not project:
		frappe.throw(_("The equipment is not on a project."), frappe.ValidationError)
	existing = frappe.get_all(
		FILL,
		filters={
			"card_equipment": row.name,
			"date": day,
			"litres": litres,
			"docstatus": 0,
			"owner": frappe.session.user,
			"creation": [">", add_to_date(now_datetime(), minutes=-RETRY_MINUTES)],
		},
		pluck="name",
		limit=1,
	)
	if existing:
		return {"name": existing[0], "status": "draft"}
	doc = frappe.get_doc(
		{
			"doctype": FILL,
			"card_equipment": row.name,
			"company": row.company,
			"project": project,
			"date": day,
			"litres": litres,
			"remarks": (remarks or "").strip()[:500] or None,
		}
	)
	doc.insert()
	# the save may leave notices about the price; none leaves the server on mobile
	frappe.clear_messages()
	return {"name": doc.name, "status": "draft"}
