# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""CARD Mobile monthly cards with Desk parity (Owner decision DEC-20261130-002, phase a; FR-205).

A user who can work on Card Monthly Card in Desk can do the same in Card Mobile, under that user's own roles and
permissions, and sees exactly what Desk shows: no more, no less. Nothing here has a rule of its own:

- reads go through ``frappe.get_list`` / ``frappe.get_doc`` + ``check_permission("read")`` (Desk's list and form);
  the DocType role permissions, User Permissions (company, project), the ``has_card_permission`` hook and the field
  levels (permlevel) apply as on Desk. A field above the user's read level is never returned: the amounts are
  returned only to a user whose roles read permlevel 1 of the DocType (``card.field_privacy.can_view_money``);
- writes load the stored document, set only the fields the Desk form lets a user type, and call the document's own
  ``insert`` / ``save`` / ``submit`` / ``delete``. So every controller rule runs unchanged: the calculation, the
  month-end approval (``card.approval_period``), creator-never-approves (``card.governance``), the approval tier,
  the open-month edit rules (``card.open_month``), the workflow guards and the document permission checks;
- the transitions that Desk makes through its own whitelisted methods are not copied: the app calls the same
  methods (``card.cancel_reason.cancel_with_reason``, ``card.open_month.approve_open_month_card`` / ``reopen_card``,
  ``card.governance_workflows.return_for_correction``, ``card.approval_period.get_approval_eligibility``,
  ``card.card.doctype.card_monthly_card.card_monthly_card.get_card_context``).

No ``ignore_permissions`` anywhere. A Card Operator (no DocPerm on the card) and a Card Supervisor (read grant of
``card.mobile_scope``, hours only) keep their own read-only endpoints (``card.mobile_my_cards``,
``card.mobile_management``); ``get_card_access`` tells the app which screen a user gets. Cash payments of a row
(``card.cash_disbursement``) are a later phase: a cash row is shown and kept as it is, never edited here."""

import json

import frappe
from frappe import _
from frappe.model import no_value_fields, table_fields
from frappe.model.workflow import apply_workflow, get_transitions, get_workflow_name
from frappe.utils import cint, cstr, getdate, strip_html_tags

from card.approval_period import eligibility
from card.card.doctype.card_monthly_card.card_monthly_card import (
	configured_adjustment_types,
	get_card_context,
)
from card.daily_log_generation import DAY_NAMES
from card.field_privacy import can_view_money
from card.governance_workflows import ACTION_RETURN, return_for_correction
from card.materials import PORTAL_ROLES, has_any_role
from card.mobile import has_app_permission
from card.mobile_scope import _mobile_grant
from card.open_month import REOPENABLE_STATES, STATE_OPEN_MONTH, reopen_blockers
from card.report_access import permitted_companies, role_reads

DOCTYPE = "Card Monthly Card"
DAY_DOCTYPE = "Card Monthly Card Day"
ADJUSTMENT_DOCTYPE = "Card Monthly Card Adjustment"

MODE_FULL = "full"  # reads cards by DocPerm: the editor of this module
MODE_REVIEW = "review"  # Card Supervisor: the read-only hours list of card.mobile_management
MODE_OPERATOR = "operator"  # Card Operator: own cards, hours only (card.mobile_my_cards)
MODE_NONE = "none"

DEFAULT_PAGE = 20
MAX_PAGE = 100
MAX_DAY_ROWS = 62
MAX_ADJUSTMENT_ROWS = 200

# the filters of the list (Desk's list view filters on the same fields); none is a money field
FILTER_FIELDS = ("company", "project", "equipment", "year", "month", "shift", "docstatus", "workflow_state")
LIST_FIELDS = (
	"name",
	"equipment",
	"equipment_name",
	"project",
	"company",
	"year",
	"month",
	"shift",
	"docstatus",
	"workflow_state",
	"operator_name",
	"card_direction",
	"working_days",
	"total_working_hours",
)
# shown on the list only to a user who reads permlevel 1 (as the Desk list)
LIST_MONEY_FIELDS = ("net_amount", "customer_net_amount")

# the parent fields a user types on the Desk form (all other fields are computed or fetched by the controller)
HEADER_FIELDS = (
	"equipment",
	"project",
	"month",
	"year",
	"shift",
	"operator",
	"site_location",
)
# the only parent fields Frappe lets an open-month (submitted) card change: the ``allow_on_submit`` fields
OPEN_MONTH_HEADER_FIELDS = ("site_location",)
DAY_FIELDS = (
	"operation_date",
	"day_status",
	"working_hours",
	"loads_count",
	"idle_reason",
	"stop_reason",
	"stopped_hours",
	"responsible_party_type",
	"responsible_party",
	"responsible_party_name",
	"notes",
)
ADJUSTMENT_FIELDS = (
	"adjustment_date",
	"adjustment_type",
	"description",
	"amount",
	"adjustment_type_ref",
	"side",
	"stop_reason",
	"agreement_reference",
	"responsible_party_type",
	"responsible_party",
	"responsible_party_name",
)
# a cash row (a payment from the owner's cash) belongs to the cash disbursement phase: kept as stored, never edited
CASH_FLAG = "is_cash_disbursement"
SELECT_FIELDS = (
	("month", DOCTYPE),
	("shift", DOCTYPE),
	("day_status", DAY_DOCTYPE),
	("adjustment_type", ADJUSTMENT_DOCTYPE),
	("side", ADJUSTMENT_DOCTYPE),
	("responsible_party_type", DAY_DOCTYPE),
)
# keys of a stored document that are bookkeeping, never part of the payload
_BOOKKEEPING = {"doctype", "idx", "parent", "parenttype", "parentfield", "docstatus"}


# ---------- who is asking ----------
def _role_can(ptype):
	"""True when the user's ROLES grant ``ptype`` on the DocType at level 0 (a hint for the screen; the record-level
	check is ``frappe.has_permission(..., doc=...)``)."""
	if frappe.session.user == "Administrator":
		return True
	perms = frappe.permissions.get_role_permissions(frappe.get_meta(DOCTYPE))
	return bool(perms.get(ptype))


def _level_access(ptype, level):
	"""True when the user's roles grant ``ptype`` at the given permlevel (the same roles-only reading as
	``card.field_privacy.can_view_money``)."""
	if frappe.session.user == "Administrator":
		return True
	roles = set(frappe.get_roles())
	return any(
		cint(p.permlevel) == level and p.get(ptype) and p.role in roles
		for p in frappe.get_meta(DOCTYPE).permissions
	)


def _access_mode():
	if role_reads(DOCTYPE):
		return MODE_FULL
	if _mobile_grant(DOCTYPE) is not None:
		return MODE_REVIEW
	if has_any_role(PORTAL_ROLES):
		return MODE_OPERATOR
	return MODE_NONE


def _require_full():
	if not has_app_permission(require_employee=False) or _access_mode() != MODE_FULL:
		frappe.throw(_("Not permitted"), frappe.PermissionError)


def _capabilities():
	money = can_view_money()
	return {
		"mode": _access_mode(),
		"create": _role_can("create"),
		"write": _role_can("write"),
		"submit": _role_can("submit"),
		"cancel": _role_can("cancel"),
		"amend": _role_can("amend"),
		"delete": _role_can("delete"),
		"print": _role_can("print"),
		"view_money": money,
		# writing an adjustment amount needs write on permlevel 1 (Card Manager, System Manager)
		"write_money": money and _level_access("write", 1),
		"reopen": "System Manager" in frappe.get_roles() or frappe.session.user == "Administrator",
	}


# ---------- reading ----------
def _readable_levels():
	"""The permlevels the user's roles read on the card (level 0 always: the document was checked for read)."""
	return {0, *(lvl for lvl in (1, 2, 3) if _level_access("read", lvl))}


def _select_options(doctype, fieldname):
	field = frappe.get_meta(doctype).get_field(fieldname)
	return [o for o in cstr(field.options if field else "").split("\n") if o]


def _row_payload(row, meta, levels):
	out = {}
	for df in meta.fields:
		if df.fieldtype in no_value_fields or cint(df.permlevel) not in levels:
			continue
		value = row.get(df.fieldname)
		out[df.fieldname] = frappe.as_unicode(value) if hasattr(value, "isoformat") else value
	out["name"] = row.name
	return out


def _doc_payload(doc):
	"""The stored document as Desk shows it to this user: the values above the user's read levels are dropped."""
	doc.apply_fieldlevel_read_permissions()
	levels = _readable_levels()
	meta = frappe.get_meta(DOCTYPE)
	out = {}
	for df in meta.fields:
		if df.fieldtype in no_value_fields or df.fieldtype in table_fields:
			continue
		if cint(df.permlevel) not in levels:
			continue
		value = doc.get(df.fieldname)
		out[df.fieldname] = frappe.as_unicode(value) if hasattr(value, "isoformat") else value
	for key in ("name", "owner", "creation", "modified"):
		out[key] = cstr(doc.get(key))
	out["docstatus"] = cint(doc.docstatus)
	for table, doctype in (("days", DAY_DOCTYPE), ("adjustments", ADJUSTMENT_DOCTYPE)):
		child_meta = frappe.get_meta(doctype)
		out[table] = [_row_payload(row, child_meta, levels) for row in doc.get(table) or []]
	return out


def _editable_state(doc):
	"""``draft`` (a draft card), ``open_month`` (a submitted card of a month that has not ended and was reopened) or
	None (read only), as Desk's form decides."""
	if cint(doc.docstatus) == 0:
		return "draft"
	if cint(doc.docstatus) == 1 and doc.get("workflow_state") == STATE_OPEN_MONTH:
		return "open_month"
	return None


def _workflow_info(doc):
	name = get_workflow_name(DOCTYPE)
	if not name:
		return {"active": False, "state": doc.get("workflow_state"), "actions": []}
	seen, actions = set(), []
	for transition in get_transitions(doc):
		if transition.action in seen:
			continue
		seen.add(transition.action)
		actions.append({"action": transition.action, "next_state": transition.next_state})
	return {"active": True, "state": doc.get("workflow_state"), "actions": actions}


def _has(ptype, doc):
	return bool(frappe.has_permission(DOCTYPE, ptype, doc=doc))


def _actions(doc):
	"""What the signed-in user may do with this stored card. Every one is checked again by the server on the call."""
	state = _editable_state(doc)
	info = eligibility(doc.year, doc.month)
	workflow = _workflow_info(doc)
	docstatus = cint(doc.docstatus)
	amended = bool(
		docstatus == 2 and frappe.db.exists(DOCTYPE, {"amended_from": doc.name, "docstatus": ["<", 2]})
	)
	return {
		# what Frappe will accept: an update after submit (an open-month card) also needs the submit right
		"edit": state is not None and _has("write", doc) and (state == "draft" or _has("submit", doc)),
		"edit_state": state,
		# without an active Workflow the form's Submit; with one the Workflow actions replace it
		"submit": docstatus == 0 and not workflow["active"] and info["eligible"] and _has("submit", doc),
		"approve_open_month": state == "open_month" and info["eligible"] and _has("submit", doc),
		"cancel": docstatus == 1 and _has("cancel", doc),
		"amend": docstatus == 2 and not amended and _has("amend", doc),
		"delete": docstatus == 0 and _has("delete", doc),
		"reopen": bool(
			_capabilities()["reopen"]
			and docstatus == 1
			and doc.get("workflow_state") in REOPENABLE_STATES
			and not info["eligible"]
			and not reopen_blockers(doc)
		),
		"print": _has("print", doc),
		"eligibility": info,
		"workflow": workflow,
	}


@frappe.whitelist(methods=["GET"])
def get_card_access():
	"""Which Monthly Cards screen the signed-in user gets and what the roles allow (the screen only draws it; every
	write endpoint checks again). Reads only."""
	if not has_app_permission(require_employee=False):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	caps = _capabilities()
	caps["options"] = {fieldname: _select_options(doctype, fieldname) for fieldname, doctype in SELECT_FIELDS}
	return caps


@frappe.whitelist(methods=["GET"])
def list_cards(
	company: str | None = None,
	project: str | None = None,
	equipment: str | None = None,
	year: int | None = None,
	month: str | None = None,
	shift: str | None = None,
	docstatus: int | None = None,
	workflow_state: str | None = None,
	txt: str | None = None,
	start: int | None = None,
	page_length: int | None = None,
):
	"""The monthly cards the user may read, newest period first, as Desk's list shows them
	(``{"rows", "start", "page_length", "has_more"}``). The amounts are in a row only for a user who reads
	permlevel 1."""
	_require_full()
	given = {
		"company": company,
		"project": project,
		"equipment": equipment,
		"year": year,
		"month": month,
		"shift": shift,
		"docstatus": docstatus,
		"workflow_state": workflow_state,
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
		filters[key] = value
	or_filters = None
	text = cstr(txt).strip()
	if text:
		or_filters = [
			["name", "like", f"%{text}%"],
			["equipment_name", "like", f"%{text}%"],
			["equipment", "like", f"%{text}%"],
		]
	size = _bounded(page_length, DEFAULT_PAGE, 1, MAX_PAGE)
	offset = _bounded(start, 0, 0, 1_000_000)
	fields = [*LIST_FIELDS, *(LIST_MONEY_FIELDS if can_view_money() else ())]
	rows = frappe.get_list(
		DOCTYPE,
		fields=fields,
		filters=filters,
		or_filters=or_filters,
		order_by="year desc, month desc, modified desc, name desc",
		limit_start=offset,
		limit_page_length=size + 1,
	)
	return {"rows": rows[:size], "start": offset, "page_length": size, "has_more": len(rows) > size}


def _bounded(value, default, low, high):
	try:
		number = default if value in (None, "") else int(value)
	except (TypeError, ValueError):
		frappe.throw(_("Invalid period"), frappe.ValidationError)
	if not low <= number <= high:
		frappe.throw(_("Invalid period"), frappe.ValidationError)
	return number


@frappe.whitelist(methods=["GET"])
def get_card(name: str):
	"""One monthly card with its day rows and additions/deductions, as Desk's form loads it for this user, and the
	actions the user may take on it. Reads only."""
	_require_full()
	doc = _load(name)
	doc.check_permission("read")
	# the flags are computed on the document as stored (a Workflow condition may read an amount); the payload then
	# strips what the user may not read, in place
	actions = _actions(doc)
	payload = _doc_payload(doc)
	company = doc.get("company")
	return {
		"doc": payload,
		"actions": actions,
		"adjustment_types": configured_adjustment_types(company),
		"stop_reasons": _stop_reasons(company),
	}


def _load(name):
	if not isinstance(name, str) or not name:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return frappe.get_doc(DOCTYPE, name)


def _stop_reasons(company):
	"""The enabled stop reasons of the card's company (the Desk row link's filter), or None for a user who cannot
	read Card Stop Reason."""
	if not company or not frappe.has_permission("Card Stop Reason", "read"):
		return None
	return frappe.get_list(
		"Card Stop Reason",
		fields=["name", "reason_name", "billable", "default_responsible_party_type"],
		filters={"company": company, "enabled": 1},
		order_by="reason_name asc",
		limit_page_length=200,
	)


# the links the form types into: Desk's link search of the field, under the same permissions
SEARCH_TITLES = {"Card Equipment": "equipment_name", "Employee": "employee_name"}
SEARCH_PAGE = 20


@frappe.whitelist(methods=["GET"])
def search_options(doctype: str, txt: str | None = None):
	"""Desk's link search of the equipment and operator fields (``frappe.get_list``: the user's own read right,
	Company and Employee User Permissions), as ``[{"value", "label"}]``. Reads only."""
	_require_full()
	if doctype not in SEARCH_TITLES:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	frappe.has_permission(doctype, "read", throw=True)
	title = SEARCH_TITLES[doctype]
	text = cstr(txt).strip()
	rows = frappe.get_list(
		doctype,
		fields=["name", title],
		or_filters=[["name", "like", f"%{text}%"], [title, "like", f"%{text}%"]] if text else None,
		order_by=f"{title} asc, name asc",
		limit_page_length=SEARCH_PAGE,
	)
	return [{"value": row.name, "label": row.get(title) or row.name} for row in rows]


@frappe.whitelist(methods=["GET"])
def get_new_card_defaults(equipment: str, month: str, year: int, project: str | None = None):
	"""For a new card: what Desk's form fills in once the equipment, month and year are chosen: the projects the
	approved transports put the machine on, the days it was on the project, the machine's own location and operator
	(fields the user may read), the cards that already exist for the same period, and the stop reasons and
	addition/deduction types of the machine's company. Reads only; needs create on Monthly Cards."""
	_require_full()
	if not frappe.has_permission(DOCTYPE, "create"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	context = get_card_context(equipment=equipment, month=month, year=str(year), project=project)
	machine = frappe.get_doc("Card Equipment", equipment)
	machine.check_permission("read")
	machine.apply_fieldlevel_read_permissions()
	company = machine.get("company")
	if company not in permitted_companies(DOCTYPE):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	existing = frappe.get_list(
		DOCTYPE,
		fields=["name", "shift", "project", "docstatus"],
		filters={
			"equipment": equipment,
			"month": cstr(month).zfill(2),
			"year": cint(year),
			"docstatus": ["!=", 2],
		},
		limit_page_length=20,
	)
	return {
		**context,
		"equipment": {
			"name": machine.name,
			"equipment_name": machine.get("equipment_name"),
			"company": company,
			"site_location": machine.get("site_location"),
			"operator": machine.get("operator"),
			"operator_on": machine.get("operator_on"),
			"ownership": machine.get("ownership"),
		},
		"existing": existing,
		"adjustment_types": configured_adjustment_types(company),
		"stop_reasons": _stop_reasons(company),
	}


def _check_amend_source(source):
	# the right first: a user without it learns nothing about the card's state
	frappe.has_permission(DOCTYPE, "amend", doc=source, throw=True)
	if cint(source.docstatus) != 2:
		frappe.throw(_("Only a cancelled monthly card is amended."), frappe.ValidationError)
	if frappe.db.exists(DOCTYPE, {"amended_from": source.name, "docstatus": ["<", 2]}):
		frappe.throw(_("Monthly card {0} was already amended.").format(source.name), frappe.ValidationError)


# ---------- writing ----------
def _payload(data):
	try:
		payload = json.loads(data) if isinstance(data, str) else data
	except ValueError:
		payload = None
	if not isinstance(payload, dict):
		frappe.throw(_("Invalid data"), frappe.ValidationError)
	return payload


def _row_list(payload, key, limit):
	rows = payload.get(key)
	if rows is None:
		return None
	if not isinstance(rows, list) or len(rows) > limit or any(not isinstance(r, dict) for r in rows):
		frappe.throw(_("Invalid data"), frappe.ValidationError)
	return rows


def _scalar(value):
	"""A typed value of a form field: text, number, or empty. Anything else is refused."""
	if value is None or isinstance(value, bool | int | float):
		return value
	if isinstance(value, str):
		return value.strip() if value.strip() else None
	frappe.throw(_("Invalid data"), frappe.ValidationError)


def _merged_rows(doc, table, rows, fields, allow_money):
	"""The rows a save sends: a row that exists keeps every stored value and takes only the allowed fields that
	arrived; a cash row (adjustments) is kept exactly as stored; a new row carries only the allowed fields."""
	stored = {row.name: row for row in doc.get(table) or []}
	merged = []
	seen = set()
	for sent in rows:
		name = sent.get("name")
		if name is not None and not isinstance(name, str):
			frappe.throw(_("Invalid data"), frappe.ValidationError)
		if name is not None:
			if name in seen:
				frappe.throw(_("Invalid data"), frappe.ValidationError)
			seen.add(name)
		row = stored.get(name)
		values = {k: _scalar(sent[k]) for k in fields if k in sent and (k != "amount" or allow_money)}
		if row is not None:
			base = row.as_dict()
			if table == "adjustments" and cint(base.get(CASH_FLAG)):
				merged.append(base)
				continue
			base.update(values)
			merged.append(base)
		else:
			if table == "adjustments" and not allow_money:
				values.pop("amount", None)
			merged.append(values)
	return merged


def _stamp_day_names(rows):
	for row in rows:
		if row.get("operation_date"):
			# Sunday first, as the form's day names (the form sets the read-only day_name itself)
			row["day_name"] = DAY_NAMES[(getdate(row["operation_date"]).weekday() + 1) % 7]
	return rows


def _apply(doc, payload, state):
	"""Set the typed values on the document (a draft: every form field; an open-month card: the allowed-on-submit
	fields). The document's own validation, permission and controller checks run on the save that follows."""
	header = OPEN_MONTH_HEADER_FIELDS if state == "open_month" else HEADER_FIELDS
	sent = payload.get("header") if isinstance(payload.get("header"), dict) else {}
	for key in header:
		if key in sent:
			doc.set(key, _scalar(sent[key]))
	days = _row_list(payload, "days", MAX_DAY_ROWS)
	if days is not None:
		rows = _merged_rows(doc, "days", days, DAY_FIELDS, True)
		# the day name is read only and not allowed on submit: set on a draft only
		doc.set("days", _stamp_day_names(rows) if state == "draft" else rows)
	adjustments = _row_list(payload, "adjustments", MAX_ADJUSTMENT_ROWS)
	if adjustments is not None:
		doc.set(
			"adjustments",
			_merged_rows(doc, "adjustments", adjustments, ADJUSTMENT_FIELDS, _capabilities()["write_money"]),
		)


def _check_modified(doc, modified):
	"""The version the user saw is required, and must still be the stored one, as Desk's form does
	(``TimestampMismatchError``): a request without it could overwrite or approve a newer version unseen."""
	if not modified or cstr(modified) != cstr(doc.modified):
		frappe.throw(
			_("Document has been modified after you have opened it. Please refresh and try again."),
			frappe.TimestampMismatchError,
		)


def _messages():
	"""The warnings the save raised (a self-approval warning, a shift-limit warning), as plain text."""
	out = []
	for entry in frappe.local.message_log or []:
		raw = entry
		if isinstance(entry, str):
			try:
				raw = json.loads(entry)
			except ValueError:
				raw = {"message": entry}
		message = strip_html_tags(cstr((raw or {}).get("message"))).strip()
		if message:
			out.append(message)
	return out


def _result(doc):
	doc.reload()
	return {
		"name": doc.name,
		"modified": cstr(doc.modified),
		"docstatus": cint(doc.docstatus),
		"messages": _messages(),
	}


@frappe.whitelist(methods=["POST"])
def save_card(data: str):
	"""Create a draft card, save a draft, or save the days/additions/deductions/location of an open-month card.

	``data`` is JSON: ``{"name"?, "modified"?, "header": {...}, "days": [...], "adjustments": [...]}``.
	Creating needs create on Monthly Cards; saving needs write on that card, the card in a state Desk lets its form
	edit, and the write right of the permlevel of every field it changes (Frappe's own check)."""
	_require_full()
	payload = _payload(data)
	name = payload.get("name")
	if name:
		doc = _load(name)
		doc.check_permission("write")
		_check_modified(doc, payload.get("modified"))
		state = _editable_state(doc)
		if not state:
			frappe.throw(
				_("Monthly card {0} cannot be edited in its current state.").format(doc.name),
				frappe.ValidationError,
			)
		_apply(doc, payload, state)
		doc.save()
		return _result(doc)
	doc = frappe.new_doc(DOCTYPE)
	_apply(doc, payload, "draft")
	doc.insert()
	return _result(doc)


@frappe.whitelist(methods=["POST"])
def amend_card(name: str):
	"""Desk's Amend of a cancelled card: a new draft that copies it (``amended_from`` = the cancelled card, the server
	computed and approval fields not copied), then saved at once; edit it as any draft. Needs the amend right on the
	cancelled card and the create right on Monthly Cards (the insert checks it); a card is amended once."""
	_require_full()
	origin = _load(name)
	origin.check_permission("read")
	_check_amend_source(origin)
	doc = frappe.copy_doc(origin, ignore_no_copy=False)
	doc.docstatus = 0
	doc.amended_from = origin.name
	doc.insert()
	return _result(doc)


@frappe.whitelist(methods=["POST"])
def submit_card(name: str, modified: str | None = None):
	"""Desk's Submit (the card's approval) on a draft card, when no Workflow is active. The month-end rule, the
	creator-never-approves rule and the approval tier are the controller's, run by ``submit``."""
	_require_full()
	doc = _load(name)
	doc.check_permission("submit")
	_check_modified(doc, modified)
	doc.submit()
	return _result(doc)


@frappe.whitelist(methods=["POST"])
def run_workflow_action(name: str, action: str, reason: str | None = None, modified: str | None = None):
	"""Desk's Workflow action button (Send for Review, Approve, Return for Correction) when a Workflow is active.
	Return for Correction goes through the card's own method with its mandatory reason; the others through
	Frappe's ``apply_workflow``, which checks the transition, the role and the document permission."""
	_require_full()
	doc = _load(name)
	doc.check_permission("read")
	_check_modified(doc, modified)
	if not get_workflow_name(DOCTYPE):
		frappe.throw(_("No workflow is active for monthly cards."), frappe.ValidationError)
	if action == ACTION_RETURN:
		return_for_correction(DOCTYPE, name, reason)
		return _result(_load(name))
	apply_workflow(doc, action)
	return _result(_load(name))


@frappe.whitelist(methods=["POST"])
def delete_card(name: str):
	"""Desk's Delete of a draft card (the right is the DocType's: System Manager)."""
	_require_full()
	doc = _load(name)
	doc.check_permission("delete")
	if cint(doc.docstatus) != 0:
		frappe.throw(_("Only a draft monthly card is deleted."), frappe.ValidationError)
	frappe.delete_doc(DOCTYPE, name)
	return {"name": name, "deleted": True}
