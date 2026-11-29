# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""CARD Mobile daily logs for a review role (issue #359).

Card Supervisor, Card Manager and System Manager register a daily log for any equipment and project of their
permitted scope, and approve or return the logs of every operator. The log itself is saved, submitted and
approved through Frappe's standard document routes, so the Card Daily Log DocPerms, the company scope and the
approval rules of ``card.daily_log`` stay the only enforcement. This module adds reads and no write. The reads
use the scope helpers of ``card.mobile_scope``. A daily log has no amount, and nothing here returns one
(DEC-20261128-004). The client only hides: the server checks every action again when the log is saved.
"""

import frappe
from frappe import _

from card import daily_log
from card.materials import ENDED_STATUS
from card.mobile import daily_log_review_scopes
from card.mobile_management import MAX_ROWS, _capped, _require_reviewer
from card.mobile_scope import scoped_rows
from card.report_access import permitted_companies

# the picker shows a short list; the reviewer types to narrow it (server-side search)
SEARCH_LIMIT = 30
LOG_FIELDS = [
	"name",
	"project",
	"log_date",
	"approval_status",
	"docstatus",
	"company",
	"modified",
	"creation",
]
# no permlevel 1 field of Card Equipment (its company): a daily log takes the company of its project
MACHINE_FIELDS = ["name", "equipment_name", "current_project"]


def _like(txt):
	"""A LIKE pattern for ``txt`` with its own %, _ and backslash taken literally (MariaDB's escape character)."""
	escaped = txt.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
	return f"%{escaped}%"


@frappe.whitelist(methods=["GET"])
def list_entry_projects():
	"""The projects a reviewer can register a daily log for, as ``{"rows", "truncated"}``: those with equipment on
	them, in his permitted companies and projects, each with the company of the Project (a log takes the project's
	company). ``truncated`` is true when the read of the equipment was cut at MAX_ROWS."""
	_require_reviewer()
	machines = scoped_rows(
		"Card Equipment",
		["current_project"],
		{"status": ["!=", ENDED_STATUS], "current_project": ["is", "set"]},
		project_field="current_project",
		limit=MAX_ROWS + 1,
	)
	names = sorted({m.current_project for m in machines[:MAX_ROWS]})
	companies = permitted_companies("Card Daily Log")
	projects = frappe.get_all("Project", filters={"name": ["in", names]}, fields=["name", "company"])
	rows = [
		{"project": p.name, "company": p.company}
		for p in sorted(projects, key=lambda p: p.name)
		if p.company in companies
	]
	return {"rows": rows, "truncated": len(machines) > MAX_ROWS}


@frappe.whitelist(methods=["GET"])
def list_entry_equipment(project: str | None = None, txt: str | None = None):
	"""Machines a reviewer may put on a daily log, as ``{"rows", "truncated"}``: any machine of his permitted scope
	that is not ended, whoever operates it. ``project`` lists the machines now on it (at most MAX_ROWS); ``txt``
	searches name and code; without a project at most SEARCH_LIMIT rows come back."""
	_require_reviewer()
	filters = {"status": ["!=", ENDED_STATUS]}
	if project:
		filters["current_project"] = project
	limit = MAX_ROWS if project else SEARCH_LIMIT
	options = {"project_field": "current_project", "order_by": "equipment_name asc, name asc"}
	if not (txt or "").strip():
		rows = scoped_rows("Card Equipment", MACHINE_FIELDS, filters, limit=limit + 1, **options)
		return {"rows": rows[:limit], "truncated": len(rows) > limit}
	like = _like(txt)
	found = {}
	for field in ("equipment_name", "name"):
		rows = scoped_rows(
			"Card Equipment", MACHINE_FIELDS, {**filters, field: ["like", like]}, limit=limit + 1, **options
		)
		for row in rows:
			found.setdefault(row.name, row)
	ordered = sorted(found.values(), key=lambda r: (r.equipment_name or "", r.name))
	return {"rows": ordered[:limit], "truncated": len(ordered) > limit}


@frappe.whitelist(methods=["GET"])
def list_logs_to_review():
	"""The submitted daily logs waiting for the signed-in reviewer's own action, newest first: the same sets as
	the home count (``card.mobile.daily_log_review_scopes``). The hours are not listed; the log opens on its own."""
	_require_reviewer()
	rows = []
	for filters, only, other in daily_log_review_scopes():
		rows += scoped_rows(
			"Card Daily Log",
			LOG_FIELDS,
			filters,
			project_field="project",
			order_by="log_date desc, creation desc",
			limit=MAX_ROWS + 1,
			only_companies=only,
			except_companies=other,
		)
	# the same key as the queries (log_date desc, creation desc), also after the sets are merged
	rows.sort(key=lambda r: (str(r.log_date), str(r.creation)), reverse=True)
	return _capped(rows)


@frappe.whitelist(methods=["GET"])
def get_review_actions(name: str):
	"""What the signed-in user may offer on one daily log: a subset of ``verify``, ``approve``, ``return``. A hint
	for the buttons only: the same rules run again when the approval is saved (``card.daily_log.check_transition``)."""
	_require_reviewer()
	try:
		doc = frappe.get_doc(daily_log.DOCTYPE, name)
	except frappe.DoesNotExistError:
		# an unknown name answers like another company's log, so the answer does not say which exist
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	doc.check_permission("read")
	return {"actions": _actions(doc)}


def _actions(doc):
	if doc.docstatus != 1 or doc.approval_status not in (daily_log.PENDING, daily_log.VERIFIED):
		return []
	user = frappe.session.user
	pending = doc.approval_status == daily_log.PENDING
	verification = daily_log.requires_supervisor_verification(doc.company)
	manager = daily_log._has_any_role(daily_log.APPROVER_ROLES, user)
	supervisor = daily_log._has_any_role((daily_log.SUPERVISOR_ROLE,), user)
	preparer = user in daily_log.log_preparers(doc) or user == doc.get("verified_by")
	actions = []
	if verification and pending and supervisor and not preparer:
		actions.append("verify")
	refused = preparer and daily_log.self_approval_rule(doc.company) == daily_log.RULE_REFUSE
	if manager and (not verification or not pending) and not refused:
		actions.append("approve")
	if manager or (verification and pending and supervisor):
		actions.append("return")
	return actions
