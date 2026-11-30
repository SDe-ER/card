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
- Card Operator: the same figures for the machines he operates only (``card.materials.operator_equipment``), from
  the day he was put on the machine (see ``_operator_floor``).

Every figure and every fill of the log respects the user's Project User Permissions, for every role. No role gets a
price, an amount, a supplier, an invoice or a ledger field here (DEC-20261128-004). The reads write nothing. The
figures come from ``card.diesel_burn``, the rule of the Diesel Variance Anomaly report."""

import json
import math
import re
from datetime import date as date_type

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate, strip_html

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
from card.mobile_scope import permitted_projects, scoped_rows, strict_user_permissions
from card.report_access import permitted_companies
from card.settings import setting

FILL = "Project Diesel Fill"
FILL_FIELDS = ["name", "date", "litres", "docstatus", "project"]
MAX_PAGE = 50
# one fill of a machine tank: a larger number is a typing mistake (the tank of the biggest machines holds less)
MAX_LITRES = 5000
REQUEST_ID = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
STATE_MEASURED = "measured"

# the answer of ``get_equipment_diesel``; a manager adds MANAGER_KEYS, nobody gets another key
BASE_KEYS = (
	"equipment",
	"equipment_name",
	"tank_capacity",
	"days",
	"start",
	"end",
	"today",
	"max_litres",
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
	Manager who also read the level of the rates (permlevel 1 of Card Equipment). ``can_register`` and
	``register_diesel_fill`` use this one rule."""
	return has_any_role(APPROVER_ROLES) and can_view_money("Card Equipment", level=1)


def _scope(doctype):
	"""The user's Project User Permissions for ``doctype`` as ``(project names, allow an empty project)`` (an empty
	project passes only while System Settings "Apply Strict User Permissions" is off, as in Frappe's list filter),
	or None when no project limit applies."""
	projects = permitted_projects(doctype)
	if projects is None:
		return None
	return sorted(projects), not strict_user_permissions()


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


def _operator_floor(equipment):
	"""The first day an operator may see of a machine: the machine's ``assignment_date`` (the day it went to its
	project, which is not the day this operator was named: no dated operator history exists) while he is its named
	operator, or the first day of the earliest month whose monthly card names him on it, whichever is earlier. The
	month-level rule of the daily log back-fill (#384); it can reach back before his start. A machine he operates by
	neither (not possible for ``operator_equipment``) opens from today."""
	employee = session_employee()
	today = getdate(nowdate())
	days = []
	values = frappe.db.get_value("Card Equipment", equipment, ["operator", "assignment_date"], as_dict=True)
	if values and values.operator == employee:
		days.append(getdate(values.assignment_date) if values.assignment_date else today)
	for card in frappe.get_all(
		"Card Monthly Card",
		filters={"equipment": equipment, "operator": employee, "docstatus": ["<", 2]},
		fields=["year", "month"],
	):
		if cint(card.year) and 1 <= cint(card.month) <= 12:
			days.append(date_type(cint(card.year), cint(card.month), 1))
	return min(days) if days else today


@frappe.whitelist(methods=["GET"])
def get_equipment_diesel(equipment: str, days: int = diesel_burn.DEFAULT_DAYS):
	"""The diesel figures of one machine over a rolling window of 7 to 90 days. Everyone gets ``BASE_KEYS``; only a
	Card Manager or System Manager also gets the standard rate, the deviation and the threshold (``MANAGER_KEYS``)
	and the warning state. A role without them gets ``state`` ``measured`` or ``not_enough_data`` only. No money.
	``today`` is the server date (the form's latest date) and ``max_litres`` the limit of one fill."""
	row, kind = _machine(equipment)
	start, end = diesel_burn.window(days)
	if kind == "operator":
		start = max(start, _operator_floor(row.name))
	figures = diesel_burn.burn(row.name, start, end, _scope(FILL), _scope("Card Monthly Card"))
	manager = _is_manager()
	state = figures["state"]
	if not manager:
		state = state if state == diesel_burn.STATE_NOT_ENOUGH else STATE_MEASURED
	out = {
		"equipment": row.name,
		"equipment_name": row.equipment_name,
		"tank_capacity": flt(row.tank_capacity),
		"days": cint(days),
		"start": str(start),
		"end": str(end),
		"today": str(getdate(nowdate())),
		"max_litres": MAX_LITRES,
		"measured_litres": figures["measured_litres"],
		"hours": figures["hours"],
		"actual_lph": figures["actual_lph"],
		"hours_basis": figures["hours_basis"],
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
	left out, and the user's Project User Permissions apply. Never a price, an amount, a supplier or an invoice."""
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
		scope = _scope(FILL)
		or_filters = None
		if scope:
			or_filters = [["project", "in", scope[0]]] + ([["project", "is", "not set"]] if scope[1] else [])
		rows = frappe.get_all(
			FILL,
			filters={
				**filters,
				"company": row.company,
				"date": [">=", _operator_floor(row.name)],
			},
			or_filters=or_filters,
			fields=FILL_FIELDS,
			order_by=order_by,
			limit_page_length=limit,
		)
	page = rows[start : start + page_length]
	return {
		"rows": [{key: r[key] for key in FILL_FIELDS} for r in page],
		"has_more": len(rows) > start + page_length,
	}


def _project_on(equipment, day):
	"""The project the machine was on that day, from its assignments (the rule of ``card.transfer._in_force``), or
	the one it is on now when no single assignment covers the day (the Desk check then warns)."""
	from card.transfer import _in_force

	rows = frappe.get_all(
		"Card Equipment Assignment",
		filters={"equipment": equipment},
		fields=["project", "from_date", "to_date"],
	)
	projects = {a.project for a in _in_force(rows, day) if a.project}
	if len(projects) == 1:
		return projects.pop()
	return equipment_project(equipment)


def _project_check_warnings():
	"""The text of the "equipment is not assigned to the project on that date" notices of the save, taken from the
	message log before it is cleared. Other notices (they may name a price) never leave the server."""
	out = []
	for entry in getattr(frappe.local, "message_log", None) or []:
		if isinstance(entry, str):
			try:
				entry = json.loads(entry)
			except ValueError:
				continue
		if isinstance(entry, dict) and entry.get("title") == _("Diesel fill project check"):
			out.append(strip_html(str(entry.get("message") or "")))
	return out


@frappe.whitelist(methods=["POST"])
def register_diesel_fill(
	equipment: str,
	litres: float,
	date: str | None = None,
	remarks: str | None = None,
	request_id: str | None = None,
):
	"""Record a diesel fill of one machine as a DRAFT Project Diesel Fill, for a Card Manager or System Manager only.
	Nothing is submitted or approved: the operations review and the submit stay in CARD Desk. The draft is saved with
	the normal permissions and rules of the Desk form; the price is set by the server from the company price and
	never returned. The fill goes to the project the machine was on that day, which must be one of the user's
	permitted projects. ``request_id`` is the key the form made when it opened: the same key for the same machine
	returns the draft already made (``status`` ``existing``) when litres and date are the same, and is refused when
	they differ, checked with locking reads under a lock on the machine; a second fill with the same litres but another key is a
	new fill. Answers ``{"name", "status", "warnings"}``, ``warnings`` being the project-assignment notices of the
	save."""
	if not _is_manager():
		_refuse()
	row, _kind = _machine(equipment)
	frappe.has_permission(FILL, "create", throw=True)
	litres = flt(litres)
	if not math.isfinite(litres) or litres <= 0:
		frappe.throw(_("Litres must be more than zero."), frappe.ValidationError)
	if litres > MAX_LITRES:
		frappe.throw(_("A fill cannot be more than {0} litres.").format(MAX_LITRES), frappe.ValidationError)
	day = getdate(date or nowdate())
	if day > getdate(nowdate()):
		frappe.throw(_("The fill date cannot be in the future."), frappe.ValidationError)
	if request_id is not None and not REQUEST_ID.fullmatch(str(request_id)):
		frappe.throw(_("Invalid request key."), frappe.ValidationError)
	if not setting("diesel_supplier"):
		frappe.throw(_("The diesel supplier is not set in Card Settings."), frappe.ValidationError)
	project = _project_on(row.name, day)
	if not project:
		frappe.throw(_("The equipment is not on a project."), frappe.ValidationError)
	# the project of a back-dated day can differ from the one the machine is on now (the one `_machine` checked):
	# it must be one of the user's own permitted projects too, so the refusal does not wait for the Link check of the save
	allowed = permitted_projects(FILL)
	if allowed is not None and project not in allowed:
		_refuse()
	if request_id:
		# serialise the same machine's registrations until the request commits, then look the key up with a locking
		# read: under REPEATABLE READ a plain read would still show the snapshot taken before the wait, and a
		# concurrent request with the same key would insert a second draft
		frappe.db.get_value("Card Equipment", row.name, "name", for_update=True)
		existing = frappe.db.get_value(
			FILL,
			{"card_equipment": row.name, "client_request_id": request_id, "owner": frappe.session.user},
			["name", "litres", "date"],
			as_dict=True,
			for_update=True,
		)
		if existing:
			if flt(existing.litres) != litres or getdate(existing.date) != day:
				frappe.throw(
					_(
						"This form was already saved as fill {0} with other values. Open it in Card Desk to change it."
					).format(existing.name),
					frappe.ValidationError,
				)
			return {"name": existing.name, "status": "existing", "warnings": []}
	doc = frappe.get_doc(
		{
			"doctype": FILL,
			"card_equipment": row.name,
			"company": row.company,
			"project": project,
			"date": day,
			"litres": litres,
			"remarks": (remarks or "").strip()[:500] or None,
			"client_request_id": request_id or None,
		}
	)
	doc.insert()
	warnings = _project_check_warnings()
	# the save may leave other notices (the price); none of them leaves the server on mobile
	frappe.clear_messages()
	return {"name": doc.name, "status": "draft", "warnings": warnings}
