# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""CARD Mobile period close with Desk parity (issue #367, FR-210): the Card Period Run on the phone.

A user who can work on a Card Period Run in Desk can do the same here, under that user's own roles and permissions,
and sees what Desk shows. Nothing here has a rule of its own:

- reads go through ``frappe.get_list`` / ``frappe.get_doc`` + ``check_permission("read")`` (Desk's list and form):
  the DocType role permissions, the Company scope (``card.company_scope``) and the field levels apply as on Desk.
  The totals and the amounts of the rows (permlevel 1) are returned only to a user whose roles read that level;
- every action calls the controller path Desk calls, so its rules run unchanged: ``card.gl.period_run.build_run``
  (the prepare), ``doc.submit()`` (the close), a save of ``approval_status`` (approve / return, checked by
  ``check_transition``), ``doc.cancel()`` (``check_cancel``), Desk's Amend copy and Delete of a draft. The roles,
  the preparer rule (creator-never-approves, the run's and the company's self-approval rule), the stale-run check and
  the month-end rule (``card.approval_period.check_period_close_allowed``, enforced in the controller for Desk and
  phone alike, no role exempt; it also holds against a server caller's ``flags.ignore_validate``) are the server's,
  never copied;
- a Card Period Run is a review record: it writes no accounting document and no GL entry, and neither does any
  endpoint here. Posting the month stays in Desk (``Card Monthly Posting``).

No ``ignore_permissions`` anywhere. A role without read on the run (Card Operator, Card Supervisor, Card User,
Accounts User) is refused by every endpoint and has no entry point."""

import frappe
from frappe import _
from frappe.model import no_value_fields, table_fields
from frappe.utils import cint, cstr

from card.approval_period import eligibility, period_close_refused_message
from card.gl import period_run
from card.mobile import has_app_permission
from card.mobile_monthly_cards import _bounded, _check_modified, _messages
from card.report_access import permitted_companies, role_reads

DOCTYPE = period_run.DOCTYPE
ROW_DOCTYPE = period_run.ROW_DOCTYPE
FILTER_FIELDS = ("company", "year", "month", "docstatus", "approval_status")
LIST_FIELDS = (
	"name",
	"company",
	"month",
	"year",
	"version",
	"docstatus",
	"approval_status",
	"source_count",
	"supplier_source_count",
	"customer_source_count",
	"self_approved",
	"built_on",
	"modified",
)
LIST_MONEY_FIELDS = ("supplier_total", "customer_total", "currency")
DEFAULT_PAGE = 20
MAX_SOURCES = 500
_BOOKKEEPING = {"doctype", "idx", "parent", "parenttype", "parentfield"}


# ---------- who is asking ----------
def _level_access(ptype, level):
	"""True when the user may ``ptype`` at the given permlevel: the framework's own reading of the field levels, the
	one Desk's ``period_run_status`` uses (``Meta.get_permlevel_access``)."""
	return level in frappe.get_meta(DOCTYPE).get_permlevel_access(ptype)


def _role_can(ptype):
	if frappe.session.user == "Administrator":
		return True
	return bool(frappe.permissions.get_role_permissions(frappe.get_meta(DOCTYPE)).get(ptype))


def _require_access():
	if not has_app_permission(require_employee=False) or not role_reads(DOCTYPE):
		frappe.throw(_("Not permitted"), frappe.PermissionError)


def _can_prepare():
	"""The roles of ``build_run`` (Desk's New period run: Card Manager, System Manager) with the create right."""
	return period_run._has_any_role(period_run.PREPARER_ROLES) and _role_can("create")


def _can_decide():
	"""The roles of the approval buttons of the Desk form (and of ``check_transition``)."""
	return period_run._has_any_role(period_run.APPROVER_ROLES)


def capabilities():
	return {
		"prepare": _can_prepare(),
		"submit": _role_can("submit"),
		"approve": _can_decide(),
		"cancel": _role_can("cancel"),
		"amend": _role_can("amend"),
		"delete": _role_can("delete"),
		"view_money": _level_access("read", 1),
		# the companies ``build_run`` accepts (the list of the prepare form)
		"companies": permitted_companies("Card Monthly Card", DOCTYPE),
	}


# ---------- reading ----------
def _has(ptype, doc):
	return bool(frappe.has_permission(DOCTYPE, ptype, doc=doc))


def _actions(doc, current=True):
	"""What the signed-in user may do with this stored run. Every one is checked again by the server on the call.
	``current``: the run's source documents are unchanged (a stale run is never approved)."""
	docstatus = cint(doc.docstatus)
	info = eligibility(doc.year, doc.month)
	if not info["eligible"]:
		info["message"] = period_close_refused_message(doc.year, doc.month)
	pending = docstatus == 1 and (doc.approval_status or period_run.PENDING) == period_run.PENDING
	# the controller allows one active run per company-month, so a cancelled run is amended while none is active
	amended = bool(docstatus == 2 and period_run.active_run(doc.company, doc.month, doc.year))
	return {
		# Desk's draft Save: the snapshot is built again from the live source documents
		"rebuild": docstatus == 0 and _has("write", doc) and _can_prepare(),
		"submit": docstatus == 0 and info["eligible"] and _has("submit", doc),
		"approve": pending and current and info["eligible"] and _can_decide() and _has("write", doc),
		"return": pending and _can_decide() and _has("write", doc),
		"cancel": docstatus == 1 and _has("cancel", doc),
		"amend": docstatus == 2 and not amended and _has("amend", doc),
		"delete": docstatus == 0 and _has("delete", doc),
		"eligibility": info,
	}


def _doc_payload(doc):
	"""The run as Desk shows it to this user: the values above the user's read levels are dropped, and so are the
	source rows' (the rows are listed apart, capped)."""
	doc.apply_fieldlevel_read_permissions()
	levels = {0, *(lvl for lvl in (1, 2, 3) if _level_access("read", lvl))}
	out = {}
	for df in frappe.get_meta(DOCTYPE).fields:
		if df.fieldtype in no_value_fields or df.fieldtype in table_fields:
			continue
		if cint(df.permlevel) not in levels or df.hidden:
			continue
		value = doc.get(df.fieldname)
		out[df.fieldname] = frappe.as_unicode(value) if hasattr(value, "isoformat") else value
	for key in ("name", "modified"):
		out[key] = cstr(doc.get(key))
	out["docstatus"] = cint(doc.docstatus)
	rows = doc.get("sources") or []
	meta = frappe.get_meta(ROW_DOCTYPE)
	out["sources_total"] = len(rows)
	out["sources"] = [
		{
			df.fieldname: (
				frappe.as_unicode(row.get(df.fieldname))
				if hasattr(row.get(df.fieldname), "isoformat")
				else row.get(df.fieldname)
			)
			for df in meta.fields
			if df.fieldtype not in no_value_fields
			and cint(df.permlevel) in levels
			and df.fieldname not in _BOOKKEEPING
			and df.fieldname != "content_hash"
		}
		for row in rows[:MAX_SOURCES]
	]
	return out


def _load(name):
	if not isinstance(name, str) or not name:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	try:
		return frappe.get_doc(DOCTYPE, name)
	except frappe.DoesNotExistError:
		# an unknown name and a run of another company answer alike (no list of the other companies' numbers)
		frappe.throw(_("Not permitted"), frappe.PermissionError)


@frappe.whitelist(methods=["GET"])
def get_run_access():
	"""Whether the signed-in user gets the period close screens and what the roles allow (the screen only draws it;
	every write endpoint checks again). Reads only."""
	_require_access()
	return capabilities()


@frappe.whitelist(methods=["GET"])
def list_runs(
	company: str | None = None,
	year: int | None = None,
	month: str | None = None,
	docstatus: int | None = None,
	approval_status: str | None = None,
	start: int | None = None,
	page_length: int | None = None,
):
	"""The period runs the user may read, newest period first, as Desk's list shows them
	(``{"rows", "start", "page_length", "has_more"}``). The totals are in a row only for a user who reads
	permlevel 1. Reads only."""
	_require_access()
	given = {
		"company": company,
		"year": year,
		"month": month,
		"docstatus": docstatus,
		"approval_status": approval_status,
	}
	filters = {}
	for key in FILTER_FIELDS:
		value = given[key]
		if value in (None, ""):
			continue
		if key in ("year", "docstatus"):
			try:
				value = int(value)
			except (TypeError, ValueError):
				frappe.throw(_("Unsupported filter value"), frappe.ValidationError)
			if key == "docstatus" and value not in (0, 1, 2):
				frappe.throw(_("Unsupported filter value"), frappe.ValidationError)
		elif not isinstance(value, str):
			frappe.throw(_("Unsupported filter value"), frappe.ValidationError)
		elif key == "month":
			value = period_run._month(value)  # runs store "09", never "9"
		filters[key] = value
	size = _bounded(page_length, DEFAULT_PAGE, 1, 100)
	offset = _bounded(start, 0, 0, 1_000_000)
	fields = [*LIST_FIELDS, *(LIST_MONEY_FIELDS if _level_access("read", 1) else ())]
	rows = frappe.get_list(
		DOCTYPE,
		fields=fields,
		filters=filters,
		order_by="year desc, month desc, version desc, name desc",
		limit_start=offset,
		limit_page_length=size + 1,
	)
	return {"rows": rows[:size], "start": offset, "page_length": size, "has_more": len(rows) > size}


@frappe.whitelist(methods=["GET"])
def get_run(name: str):
	"""One period run as Desk's form loads it for this user, whether its source documents changed since it was
	built (``period_run.run_state``, what the form's headline shows), and the actions the user may take. Reads
	only."""
	_require_access()
	doc = _load(name)
	doc.check_permission("read")
	state = period_run.run_state(doc, with_amounts=_level_access("read", 1))
	actions = _actions(doc, current=state.current)
	return {"doc": _doc_payload(doc), "state": state, "actions": actions}


# ---------- writing ----------
def _result(doc):
	doc.reload()
	return {
		"name": doc.name,
		"modified": cstr(doc.modified),
		"docstatus": cint(doc.docstatus),
		"approval_status": doc.approval_status,
		"messages": _messages(),
	}


@frappe.whitelist(methods=["POST"])
def prepare_run(company: str, month: str, year: str):
	"""Desk's New period run and its draft Save: ``card.gl.period_run.build_run`` (Card Manager or System Manager;
	create or write on the run and the company scope as Desk). Builds the draft run of the company-month, or builds
	the existing draft again, from the live source documents."""
	_require_access()
	name = period_run.build_run(company, month, year)
	return _result(_load(name))


@frappe.whitelist(methods=["POST"])
def submit_run(name: str, modified: str | None = None):
	"""Desk's Submit, the period close: the controller refuses it before the month ends (``card.approval_period``),
	records the submitter as a preparer and keeps the snapshot."""
	_require_access()
	doc = _load(name)
	doc.check_permission("submit")
	_check_modified(doc, modified)
	doc.submit()
	return _result(doc)


def _decide(name, status, modified, reason=None):
	"""The approval buttons of the Desk form: set ``approval_status`` (and the return reason) and save the submitted
	run; ``check_transition`` decides who may, refuses a stale run and a self-approval under Refuse, and writes every
	approval field."""
	_require_access()
	doc = _load(name)
	doc.check_permission("read")
	if not _can_decide():
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if cint(doc.docstatus) != 1:
		# on a draft the save would be a draft rebuild, not an approval
		frappe.throw(_("Only a submitted period run is approved or returned."), frappe.ValidationError)
	_check_modified(doc, modified)
	doc.approval_status = status
	if reason is not None:
		doc.return_reason = reason
	doc.save()
	return _result(doc)


@frappe.whitelist(methods=["POST"])
def approve_run(name: str, modified: str | None = None):
	"""Desk's "Approve period run" (Accounts Manager, System Manager): refused before the month ends, for a stale
	run, and for a preparer when the self-approval rule is Refuse (a warning when it is Warn only)."""
	return _decide(name, period_run.APPROVED, modified)


@frappe.whitelist(methods=["POST"])
def return_run(name: str, reason: str, modified: str | None = None):
	"""Desk's "Return period run" (Accounts Manager, System Manager) with its mandatory reason."""
	return _decide(name, period_run.RETURNED, modified, cstr(reason))


@frappe.whitelist(methods=["POST"])
def cancel_run(name: str, modified: str | None = None):
	"""Desk's Cancel: Frappe's cancel right on the run; ``check_cancel`` keeps the approval and refuses a cancel of a
	still valid approval by anyone but an approver."""
	_require_access()
	doc = _load(name)
	doc.check_permission("cancel")
	_check_modified(doc, modified)
	doc.cancel()
	return _result(doc)


@frappe.whitelist(methods=["POST"])
def amend_run(name: str):
	"""Desk's Amend of a cancelled run: a new draft that copies it (``amended_from`` = the cancelled run); the server
	builds its snapshot, version and chain on insert as for any new run. Needs the amend right on the cancelled run
	and create (the insert checks it)."""
	_require_access()
	origin = _load(name)
	origin.check_permission("read")
	frappe.has_permission(DOCTYPE, "amend", doc=origin, throw=True)
	if cint(origin.docstatus) != 2:
		frappe.throw(_("Only a cancelled period run is amended."), frappe.ValidationError)
	if period_run.active_run(origin.company, origin.month, origin.year):
		frappe.throw(
			_("Period run {0} was already amended.").format(origin.name),
			frappe.ValidationError,
		)
	doc = frappe.copy_doc(origin, ignore_no_copy=False)
	doc.docstatus = 0
	doc.amended_from = origin.name
	doc.insert()
	return _result(doc)


@frappe.whitelist(methods=["POST"])
def delete_run(name: str, modified: str | None = None):
	"""Desk's Delete of a draft run (the right is the DocType's: System Manager); the version the user saw is
	required, so a draft rebuilt since is not deleted unseen."""
	_require_access()
	doc = _load(name)
	doc.check_permission("delete")
	_check_modified(doc, modified)
	if cint(doc.docstatus) != 0:
		frappe.throw(_("Only a draft period run is deleted."), frappe.ValidationError)
	frappe.delete_doc(DOCTYPE, name)
	return {"name": name, "deleted": True}
