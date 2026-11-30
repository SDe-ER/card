# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""CARD Mobile maintenance reports (issue #362, FR-202; Owner decision DEC-20261129-003 item 6).

A Card Operator reports a problem on a machine he operates and reads that machine's history. A Card Supervisor
sets a report under repair, a Card Manager (or System Manager) closes it; reviewers reach the machines of their
permitted companies and projects (``card.mobile_scope``). Nothing here returns money: no cost, amount or price
exists on the DocType (DEC-20261128-004). Nothing here reads, creates or writes an Asset, Asset Repair, Asset
Maintenance or Asset Maintenance Log, and no stock or GL is touched.

The reads (GET) write nothing. Each write (POST) goes through the DocType controller (``card_maintenance_report``),
which owns the status transitions, the server-written fields and the company check, so the phone and REST obey the
same rules. The equipment scope is checked first; a machine outside it answers like one that does not exist.
The derived next-service block (``card.maintenance_hours``) never carries a meter reading row."""

import frappe
from frappe import _
from frappe.utils import add_to_date, cint, get_fullname, now_datetime

from card import maintenance_hours
from card.card.doctype.card_maintenance_report.card_maintenance_report import (
	CLOSED,
	DOCTYPE,
	MANAGER_ROLES,
	MAX_TEXT,
	OPEN_STATUSES,
	REPORTED,
	SUPERVISOR_ROLES,
	TYPES,
	UNDER_REPAIR,
	operator_machines,
)
from card.materials import ENDED_STATUS, OPERATOR_ROLE, REVIEW_ROLES, has_any_role
from card.mobile_management import MAX_ROWS, _capped
from card.mobile_scope import scoped_rows

STATUSES = (REPORTED, UNDER_REPAIR, CLOSED)
PAGE_MAX = 50
DUPLICATE_MINUTES = 10
LIST_FIELDS = [
	"name",
	"maintenance_type",
	"status",
	"machine_stopped",
	"description",
	"reported_on",
	"reported_by",
	"hours_at_report",
	"closed_on",
	"hours_at_close",
]


def _refuse():
	frappe.throw(_("Not permitted"), frappe.PermissionError)


def _mode():
	"""``reviewer`` (Card Supervisor, Card Manager, System Manager) or ``operator`` (Card Operator with an Active
	Employee); everyone else, Guest and Card User included, is refused."""
	from card.mobile import has_app_permission

	if frappe.session.user == "Guest":
		_refuse()
	if has_any_role(REVIEW_ROLES):
		if not has_app_permission(require_employee=False):
			_refuse()
		return "reviewer"
	if OPERATOR_ROLE in frappe.get_roles() and has_app_permission():
		return "operator"
	_refuse()


def _machine(equipment, mode):
	"""The machine row when it is in the caller's scope; otherwise PermissionError, the same for a machine of
	another company and for a name that does not exist."""
	if not equipment or not isinstance(equipment, str):
		_refuse()
	fields = ["name", "equipment_name", "status"]
	if mode == "operator":
		if equipment not in operator_machines():
			_refuse()
		row = frappe.db.get_value("Card Equipment", equipment, fields, as_dict=True)
	else:
		rows = scoped_rows(
			"Card Equipment",
			fields,
			{"name": equipment},
			project_field="current_project",
			limit=1,
		)
		row = rows[0] if rows else None
	if not row:
		_refuse()
	return row


def _names(users):
	return {user: get_fullname(user) for user in {u for u in users if u}}


def _page(start, page_length):
	return max(cint(start), 0), min(max(cint(page_length) or 20, 1), PAGE_MAX)


def _grouped(filters, field):
	"""``{value of field: number of reports}`` counted by the database under the caller's own permissions."""
	rows = frappe.get_list(
		DOCTYPE,
		filters=filters,
		fields=[field, {"COUNT": "name", "as": "n"}],
		group_by=field,
		limit_page_length=0,
	)
	return {row[field]: row.n for row in rows}


def _open_counts(names):
	if not names:
		return {}
	return _grouped({"equipment": ["in", list(names)], "status": ["in", list(OPEN_STATUSES)]}, "equipment")


@frappe.whitelist(methods=["GET"])
def list_maintenance_equipment():
	"""The machines the caller can open the maintenance view of, as ``{"rows", "truncated"}``: an operator's own
	machines, a reviewer's fleet (not ended). Each row carries the number of open (not closed) reports."""
	mode = _mode()
	fields = ["name", "equipment_name", "status"]
	if mode == "operator":
		names = sorted(operator_machines())
		rows = (
			frappe.get_all(
				"Card Equipment",
				filters={"name": ["in", names], "status": ["!=", ENDED_STATUS]},
				fields=fields,
				order_by="equipment_name asc, name asc",
			)
			if names
			else []
		)
		result = {"rows": rows, "truncated": False}
	else:
		result = _capped(
			scoped_rows(
				"Card Equipment",
				fields,
				{"status": ["!=", ENDED_STATUS]},
				project_field="current_project",
				order_by="equipment_name asc, name asc",
				limit=MAX_ROWS + 1,
			)
		)
	counts = _open_counts([row.name for row in result["rows"]])
	for row in result["rows"]:
		row["open_reports"] = counts.get(row.name, 0)
	return result


@frappe.whitelist(methods=["GET"])
def get_maintenance_summary(equipment: str):
	"""One machine's maintenance view: the next-service block (derived hours, see ``card.maintenance_hours``),
	the counts of its reports by status and type, and what the caller may do. No money."""
	mode = _mode()
	machine = _machine(equipment, mode)
	counts = {
		**_grouped({"equipment": machine.name}, "status"),
		**_grouped({"equipment": machine.name}, "maintenance_type"),
	}
	reviewer = mode == "reviewer"
	return {
		"equipment": machine.name,
		"equipment_name": machine.equipment_name,
		"equipment_status": machine.status,
		"next_service": maintenance_hours.next_service(machine.name),
		"counts": {key: counts.get(key, 0) for key in (*STATUSES, *TYPES)},
		"can": {
			"report": machine.status != ENDED_STATUS,
			"set_under_repair": reviewer and has_any_role(SUPERVISOR_ROLES),
			"close": reviewer and has_any_role(MANAGER_ROLES),
		},
	}


@frappe.whitelist(methods=["GET"])
def list_maintenance(
	equipment: str,
	maintenance_type: str | None = None,
	status: str | None = None,
	start: int = 0,
	page_length: int = 20,
):
	"""The reports of one machine, newest first, paged on the server, as ``{"rows", "start", "page_length",
	"has_more"}``. The DocType permissions and row rules apply (``frappe.get_list``). No money."""
	mode = _mode()
	machine = _machine(equipment, mode)
	filters = {"equipment": machine.name}
	for key, value, allowed in (
		("maintenance_type", maintenance_type, TYPES),
		("status", status, STATUSES),
	):
		if value:
			if value not in allowed:
				frappe.throw(_("Unsupported filter value"), frappe.ValidationError)
			filters[key] = value
	start, page_length = _page(start, page_length)
	rows = frappe.get_list(
		DOCTYPE,
		filters=filters,
		fields=LIST_FIELDS,
		order_by="creation desc, name desc",
		limit_start=start,
		limit_page_length=page_length + 1,
	)
	names = _names(row.reported_by for row in rows)
	for row in rows:
		row["reported_by_name"] = names.get(row.pop("reported_by"))
		row["hours_at_report"] = row.hours_at_report or None
		row["hours_at_close"] = row.hours_at_close or None
	return {
		"rows": rows[:page_length],
		"start": start,
		"page_length": page_length,
		"has_more": len(rows) > page_length,
	}


def _doc(name):
	"""The report when the caller may read it; a name that does not exist answers like another company's."""
	if not name or not isinstance(name, str):
		_refuse()
	try:
		doc = frappe.get_doc(DOCTYPE, name)
	except frappe.DoesNotExistError:
		_refuse()
	doc.check_permission("read")
	return doc


def _actions(doc):
	"""The statuses the caller may move this report to (a hint for the buttons: the controller checks again)."""
	if not has_any_role(REVIEW_ROLES) or not doc.has_permission("write"):
		return []
	user = frappe.session.user
	if doc.status == REPORTED and has_any_role(SUPERVISOR_ROLES):
		return [UNDER_REPAIR]
	# the person who reported a report never closes it (the controller refuses it as well)
	if (
		doc.status == UNDER_REPAIR
		and has_any_role(MANAGER_ROLES)
		and user not in (doc.reported_by, doc.owner)
	):
		return [CLOSED]
	return []


@frappe.whitelist(methods=["GET"])
def get_maintenance(name: str):
	"""One report with who and when of each step and the actions the caller may take. No money."""
	_mode()
	doc = _doc(name)
	users = _names([doc.reported_by, doc.repair_started_by, doc.closed_by])
	return {
		"name": doc.name,
		"equipment": doc.equipment,
		"equipment_name": doc.equipment_name,
		"maintenance_type": doc.maintenance_type,
		"status": doc.status,
		"machine_stopped": doc.machine_stopped,
		"description": doc.description,
		"closing_notes": doc.closing_notes,
		"hours_at_report": doc.hours_at_report or None,
		"hours_at_close": doc.hours_at_close or None,
		"reported_on": doc.reported_on,
		"reported_by_name": users.get(doc.reported_by),
		"repair_started_on": doc.repair_started_on,
		"repair_started_by_name": users.get(doc.repair_started_by),
		"closed_on": doc.closed_on,
		"closed_by_name": users.get(doc.closed_by),
		"actions": _actions(doc),
	}


@frappe.whitelist(methods=["POST"])
def report_maintenance(equipment: str, maintenance_type: str, description: str, machine_stopped: int = 0):
	"""Report a problem on one machine. Everything else (company, project, reporter, time, hours) is set by the
	server. The same user repeating the same open report within ten minutes gets the existing one back."""
	mode = _mode()
	machine = _machine(equipment, mode)
	if maintenance_type not in TYPES:
		frappe.throw(_("Choose the maintenance type."), frappe.ValidationError)
	text = (description or "").strip() if isinstance(description, str) else ""
	if not text or len(text) > MAX_TEXT:
		frappe.throw(_("Describe what happened."), frappe.ValidationError)
	# serialise the check and the insert of one machine, so two parallel taps create one report
	frappe.db.get_value("Card Equipment", machine.name, "name", for_update=True)
	same = frappe.get_all(
		DOCTYPE,
		filters={
			"equipment": machine.name,
			"maintenance_type": maintenance_type,
			"description": text,
			"machine_stopped": 1 if cint(machine_stopped) else 0,
			"status": ["in", list(OPEN_STATUSES)],
			"owner": frappe.session.user,
			"creation": [">", add_to_date(now_datetime(), minutes=-DUPLICATE_MINUTES)],
		},
		fields=["name", "status"],
		limit=1,
	)
	if same:
		return {"name": same[0].name, "status": same[0].status, "duplicate": True}
	doc = frappe.get_doc(
		{
			"doctype": DOCTYPE,
			"equipment": machine.name,
			"maintenance_type": maintenance_type,
			"description": text,
			"machine_stopped": 1 if cint(machine_stopped) else 0,
		}
	)
	doc.insert()
	return {"name": doc.name, "status": doc.status, "duplicate": False}


@frappe.whitelist(methods=["POST"])
def set_maintenance_status(name: str, status: str, closing_notes: str | None = None):
	"""Move a report one step: Reported to Under repair (Card Supervisor, Card Manager) or Under repair to Closed
	(Card Manager only). The controller enforces the order and the role; this call only asks."""
	if _mode() != "reviewer":
		_refuse()
	doc = _doc(name)
	doc.check_permission("write")
	if status not in (UNDER_REPAIR, CLOSED):
		frappe.throw(_("Choose a valid status."), frappe.ValidationError)
	doc.status = status
	if status == CLOSED and closing_notes is not None:
		doc.closing_notes = closing_notes
	doc.save()
	return {"name": doc.name, "status": doc.status}
