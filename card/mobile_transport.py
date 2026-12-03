# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""CARD Mobile parity phase (c): equipment transport (Owner decision DEC-20261130-002 item 3c, FR-207).

The transport is listed, opened, created and edited through the generic endpoints of ``card.mobile_docs`` (the form is
the DocType's own meta cut to the user's read levels; the price, ``amount``, is permlevel 0 on this DocType, so it
reaches every reader, as on Desk; the financial decision fields are permlevel 1 and read only). This module adds the
transitions of a submittable transport, each through the document's own paths, so every controller rule runs
unchanged: the second person for a transport entered from evidence (``card.intake.check_second_person``), the
transport price editor role, the move-day rule, the equipment status guard, the cancel guards (no later transfer, no
card day on the new project), the cost responsibility rules and the company isolation hook:

- ``get_transport_actions``: what the signed-in user may do with this stored transport (Desk's buttons);
- ``submit_transport``: Desk's Submit (the transport's approval) when no Workflow is active;
- ``run_transport_workflow_action``: Desk's Workflow action button (Send for Review, Approve, Return for Correction);
- ``amend_transport``: Desk's Amend of a cancelled transport.

Cancel with a reason (``card.cancel_reason.cancel_with_reason``) and the Accounts Manager's financial decision
(``card.card.doctype.equipment_transport.equipment_transport.record_financial_decision`` and ``billing_customer``) are
the existing Desk methods; the app calls them as they are. Nothing here posts anything: the accounting postings of a
transport stay on hold and in Desk (AGENTS.md section 6); approving or submitting is the user's own action through
the permission checks above. No ``ignore_permissions`` anywhere."""

import frappe
from frappe import _
from frappe.model.workflow import (
	WorkflowStateError,
	apply_workflow,
	get_transitions,
	get_workflow_name,
	has_approval_access,
)
from frappe.utils import cint

from card.card.doctype.equipment_transport.equipment_transport import (
	DECISIONS,
	FINANCIAL_FIELDS,
	_transport_authors,
)
from card.governance_workflows import ACTION_RETURN, return_for_correction
from card.mobile_docs import (
	_check_modified,
	_has,
	_load,
	_messages,
	_require,
	workflow_allows_edit,
)

DOCTYPE = "Equipment Transport"
PRINT_FORMAT = "Equipment Transport Print"
ACCOUNTS_ROLE = "Accounts Manager"
# what the submit wrote on a transport and what the cancel undid: links to assignments the cancel removed, which the
# link check of ``insert`` runs on before ``validate`` could clear them
ASSIGNMENT_LINKS = ("previous_assignment", "created_assignment")
# server-written state that an amended draft starts without (Desk's amend also drops these by name or by the
# server's own recomputation on save)
# (an amended draft is a new, unposted source: the posting links are cleared too)
NOT_CARRIED = (
	*FINANCIAL_FIELDS,
	"cancel_reason",
	"workflow_state",
	"return_reason",
	"submitted_by",
	"purchase_invoice",
	"gl_posting",
	"posted",
)


def _workflow_info(doc):
	if not get_workflow_name(DOCTYPE):
		return {"active": False, "state": doc.get("workflow_state"), "actions": []}
	seen, actions = set(), []
	try:
		offered = get_transitions(doc)
	except WorkflowStateError:
		# a record without a state of this Workflow (before the backfill): nothing to offer, the rest still works
		offered = []
	for transition in offered:
		# Desk hides an action the user may not take on their own record (no self approval)
		if transition.action in seen or not has_approval_access(frappe.session.user, doc, transition):
			continue
		seen.add(transition.action)
		actions.append({"action": transition.action, "next_state": transition.next_state})
	return {"active": True, "state": doc.get("workflow_state"), "actions": actions}


def _financial(doc):
	"""Desk's "Record financial decision" button: an Accounts Manager, a submitted transport with a pending decision.
	The method checks again (company, separation of duties, the decision against the cost bearer)."""
	user = frappe.session.user
	pending = cint(doc.docstatus) == 1 and doc.get("financial_status") == "Pending"
	allowed = pending and ACCOUNTS_ROLE in frappe.get_roles(user)
	return {
		"available": bool(allowed and user not in _transport_authors(doc)),
		# the person who created, edited or submitted the transport cannot decide it (the method refuses)
		"author_blocked": bool(allowed and user in _transport_authors(doc)),
		"decisions": list(DECISIONS.get(doc.get("cost_bearer"), ())) if allowed else [],
	}


@frappe.whitelist(methods=["GET"])
def get_transport_actions(name: str):
	"""What the signed-in user may do with this stored transport (each flag is checked again on its own call).
	Reads only."""
	_require(DOCTYPE)
	doc = _load(DOCTYPE, name)
	doc.check_permission("read")
	docstatus = cint(doc.docstatus)
	workflow = _workflow_info(doc)
	amended = bool(
		docstatus == 2 and frappe.db.exists(DOCTYPE, {"amended_from": doc.name, "docstatus": ["<", 2]})
	)
	return {
		"docstatus": docstatus,
		"modified": str(doc.modified),
		"edit": docstatus == 0 and _has("write", doc) and workflow_allows_edit(doc),
		# without an active Workflow the form's Submit; with one the Workflow actions replace it
		"submit": docstatus == 0 and not workflow["active"] and _has("submit", doc),
		"cancel": docstatus == 1 and _has("cancel", doc),
		"amend": docstatus == 2 and not amended and _has("amend", doc),
		"delete": docstatus == 0 and _has("delete", doc),
		"print": _has("print", doc),
		"workflow": workflow,
		"financial": _financial(doc),
		"financial_status": doc.get("financial_status"),
		"cost_bearer": doc.get("cost_bearer"),
		"return_reason": doc.get("return_reason") if docstatus == 0 else None,
	}


@frappe.whitelist(methods=["POST"])
def submit_transport(name: str, modified: str | None = None):
	"""Desk's Submit (the approval of the transport) of a draft, when no Workflow is active. The second-person rule, the
	equipment status guard and the transfer of the machines are the controller's, run by ``submit``."""
	_require(DOCTYPE)
	doc = _load(DOCTYPE, name)
	doc.check_permission("submit")
	_check_modified(doc, modified)
	if get_workflow_name(DOCTYPE):
		# defense in depth: Frappe's own guard also refuses a direct submit under an active Workflow
		frappe.throw(
			_("Transport {0} is approved through its workflow action, not by a direct submit.").format(
				doc.name
			),
			frappe.ValidationError,
		)
	doc.submit()
	doc.reload()
	return {
		"name": doc.name,
		"modified": str(doc.modified),
		"docstatus": cint(doc.docstatus),
		"messages": _messages(),
	}


@frappe.whitelist(methods=["POST"])
def run_transport_workflow_action(
	name: str, action: str, reason: str | None = None, modified: str | None = None
):
	"""Desk's Workflow action button when a Workflow is active. Return for Correction goes through the DocType's own
	method with its mandatory reason; the others through Frappe's ``apply_workflow`` (transition, role and document
	permission; the native rule that the creator cannot approve)."""
	_require(DOCTYPE)
	doc = _load(DOCTYPE, name)
	doc.check_permission("read")
	_check_modified(doc, modified)
	if not get_workflow_name(DOCTYPE):
		frappe.throw(_("No workflow is active for transports."), frappe.ValidationError)
	if action == ACTION_RETURN:
		return_for_correction(DOCTYPE, name, reason)
	else:
		apply_workflow(doc, action)
	done = _load(DOCTYPE, name)
	return {
		"name": done.name,
		"modified": str(done.modified),
		"docstatus": cint(done.docstatus),
		"messages": _messages(),
	}


@frappe.whitelist(methods=["POST"])
def amend_transport(name: str):
	"""Desk's Amend of a cancelled transport: a new draft that copies it (``amended_from`` = the cancelled transport,
	the server-kept and approval fields not copied), saved at once; edit it as any draft. Needs the amend right on the
	cancelled transport and create (the insert checks it); a transport is amended once."""
	_require(DOCTYPE)
	origin = _load(DOCTYPE, name)
	origin.check_permission("read")
	# the right first: a user without it learns nothing about the transport's state
	frappe.has_permission(DOCTYPE, "amend", doc=origin, throw=True)
	# two amends at once: the second waits on this row lock, then the locking read below sees what the first
	# committed (a plain read would use the snapshot of this transaction, taken before the first one committed)
	frappe.db.get_value(DOCTYPE, origin.name, "name", for_update=True)
	if cint(origin.docstatus) != 2:
		frappe.throw(_("Only a cancelled transport is amended."), frappe.ValidationError)
	if frappe.db.get_value(
		DOCTYPE, {"amended_from": origin.name, "docstatus": ["<", 2]}, "name", for_update=True
	):
		frappe.throw(_("Transport {0} was already amended.").format(origin.name), frappe.ValidationError)
	# as Desk's amend: the no_copy fields travel too (the intake source key, channel, time and evidence stay, so the
	# same sheet cannot be entered again); then what the cancel undid and the approval data are cleared by name
	doc = frappe.copy_doc(origin)
	doc.docstatus = 0
	doc.amended_from = origin.name
	for row in (doc, *(doc.get("items") or [])):
		for fieldname in ASSIGNMENT_LINKS:
			row.set(fieldname, None)
	for fieldname in NOT_CARRIED:
		doc.set(fieldname, None)
	doc.insert()
	doc.reload()
	return {"name": doc.name, "modified": str(doc.modified), "docstatus": 0, "messages": _messages()}
