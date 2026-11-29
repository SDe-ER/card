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

from card import daily_log
from card.materials import ENDED_STATUS
from card.mobile import daily_log_review_scopes
from card.mobile_management import MAX_ROWS, _capped, _require_reviewer
from card.mobile_scope import scoped_rows

# the picker shows a short list; the reviewer types to narrow it (server-side search)
SEARCH_LIMIT = 30
LOG_FIELDS = ["name", "project", "log_date", "approval_status", "docstatus", "company", "modified"]
MACHINE_FIELDS = ["name", "equipment_name", "current_project", "company"]


@frappe.whitelist(methods=["GET"])
def list_entry_projects():
	"""The projects a reviewer can register a daily log for: those with equipment on them, in his permitted
	companies and projects, each with its company (a log takes the project's company)."""
	_require_reviewer()
	rows = scoped_rows(
		"Card Equipment",
		["current_project", "company"],
		{"status": ["!=", ENDED_STATUS]},
		project_field="current_project",
	)
	found = {(r.current_project, r.company) for r in rows if r.current_project}
	return [{"project": project, "company": company} for project, company in sorted(found)]


@frappe.whitelist(methods=["GET"])
def list_entry_equipment(project: str | None = None, txt: str | None = None):
	"""Machines a reviewer may put on a daily log: any machine of his permitted scope that is not ended,
	whoever operates it. ``project`` lists the machines now on it; ``txt`` searches name and code (at most
	SEARCH_LIMIT rows)."""
	_require_reviewer()
	filters = {"status": ["!=", ENDED_STATUS]}
	if project:
		filters["current_project"] = project
	options = {"project_field": "current_project", "order_by": "equipment_name asc, name asc"}
	if not txt:
		limit = MAX_ROWS if project else SEARCH_LIMIT
		return scoped_rows("Card Equipment", MACHINE_FIELDS, filters, limit=limit, **options)
	like = f"%{txt.strip()}%"
	found = {}
	for field in ("equipment_name", "name"):
		rows = scoped_rows(
			"Card Equipment",
			MACHINE_FIELDS,
			{**filters, field: ["like", like]},
			limit=SEARCH_LIMIT,
			**options,
		)
		for row in rows:
			found.setdefault(row.name, row)
	return sorted(found.values(), key=lambda r: (r.equipment_name or "", r.name))[:SEARCH_LIMIT]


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
	rows.sort(key=lambda r: (str(r.log_date), str(r.modified)), reverse=True)
	return _capped(rows)


@frappe.whitelist(methods=["GET"])
def get_review_actions(name: str):
	"""What the signed-in user may offer on one daily log: a subset of ``verify``, ``approve``, ``return``. A hint
	for the buttons only: the same rules run again when the approval is saved (``card.daily_log.check_transition``)."""
	_require_reviewer()
	doc = frappe.get_doc(daily_log.DOCTYPE, name)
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
