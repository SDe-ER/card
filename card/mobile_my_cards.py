# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""CARD Mobile "my monthly cards" for an operator (issue #359, Owner decision DEC-20261129-003 item 2a).

An operator reads the monthly cards that name him as the operator: hours only, read only, no amount for any role
(DEC-20261128-004). A Card Operator has no DocPerm on Card Monthly Card and none is added: a read right would open the
amounts through REST, reports and exports. These two GET methods are the only way, and they read with a FIXED allowlist
of permlevel 0 fields (``CARD_FIELDS``, ``DAY_FIELDS``). The card has no rate, amount, invoice, customer, supplier or
cost field in that list, and none of the stop-responsibility fields of a day row (they name a supplier or customer).

Who may read a card (every condition runs inside the one query, so a card that fails any of them is not found, and an
unknown name answers exactly like another operator's card):

- not Guest, a Card portal role and an Active Employee linked to the user (without an Employee the filter would match
  every card with an empty operator, so the call is refused before any query);
- the card names that Employee as its operator;
- the card's company is one of the user's permitted companies (Company User Permission);
- a Project User Permission narrows the projects as in ``card.mobile_scope`` (an empty project passes only while
  "Apply Strict User Permissions" is off); a User Permission this module does not apply makes the answer empty.

``frappe.get_all`` is used on purpose (no DocPerm to check); the ownership and company filters above are the access
control and are tested (``card/tests/test_mobile_my_cards.py``). The card has one shift and one total of working hours
(``shift``, ``total_working_hours``); the split into day and night hours exists only on the daily log. Nothing here
writes."""

import frappe
from frappe import _
from frappe.utils import cint, getdate, nowdate

from card.materials import PORTAL_ROLES, has_any_role, session_employee
from card.mobile_scope import has_unhandled_user_permission, permitted_projects, strict_user_permissions
from card.report_access import permitted_companies

DOCTYPE = "Card Monthly Card"
DAY_DOCTYPE = "Card Monthly Card Day"

# the only fields ever returned; every one is permlevel 0 and none is money (checked again against the live meta)
CARD_FIELDS = (
	"name",
	"equipment",
	"equipment_name",
	"project",
	"year",
	"month",
	"from_date",
	"to_date",
	"shift",
	"docstatus",
	"working_days",
	"total_working_hours",
)
DAY_FIELDS = ("operation_date", "day_status", "working_hours", "stopped_hours")

# standard fields every DocType has; they are not in the meta field list
STANDARD_FIELDS = frozenset({"name", "docstatus"})
DEFAULT_PAGE = 20
MAX_PAGE = 50
ORDER = "month desc, equipment_name asc, name asc"
DAY_ORDER = "operation_date asc, idx asc"


def _require_operator():
	"""The Employee of the signed-in user, or PermissionError (never an empty owner filter)."""
	user = frappe.session.user
	employee = None if user == "Guest" else session_employee(user)
	if not employee or not has_any_role(PORTAL_ROLES):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return employee


def _check_live_meta():
	"""Fail closed when a site Property Setter or Custom Field made an allowlisted field money-like or non-zero level."""
	for doctype, fields in ((DOCTYPE, CARD_FIELDS), (DAY_DOCTYPE, DAY_FIELDS)):
		meta = frappe.get_meta(doctype)
		for name in fields:
			if name in STANDARD_FIELDS:
				continue
			df = meta.get_field(name)
			if (
				not df
				or cint(df.permlevel) != 0
				or df.fieldtype == "Currency"
				or (df.fieldtype == "Float" and df.options)
			):
				frappe.throw(_("Not permitted"), frappe.PermissionError)


def _owned(employee, filters):
	"""``(filters, or_filters)`` of the cards ``employee`` may read, or None when the user reads nothing."""
	if has_unhandled_user_permission(DOCTYPE):
		return None
	companies = permitted_companies(DOCTYPE)
	if not companies:
		return None
	where = {**filters, "operator": employee, "docstatus": ["<", 2], "company": ["in", companies]}
	or_filters = None
	projects = permitted_projects(DOCTYPE)
	if projects is not None:
		or_filters = [["project", "in", sorted(projects)]]
		if not strict_user_permissions():
			or_filters.append(["project", "is", "not set"])
	return where, or_filters


def _int(value, default, low, high):
	try:
		number = default if value in (None, "") else int(value)
	except (TypeError, ValueError):
		frappe.throw(_("Invalid period"), frappe.ValidationError)
	if not low <= number <= high:
		frappe.throw(_("Invalid period"), frappe.ValidationError)
	return number


@frappe.whitelist(methods=["GET"])
def list_my_cards(
	year: int | None = None,
	month: int | None = None,
	start: int | None = None,
	page_length: int | None = None,
):
	"""The signed-in operator's own monthly cards (draft and submitted, never cancelled) of one year (default: the
	current year), optionally of one month, newest month first, as ``{"rows", "start", "page_length", "has_more"}``.
	Hours only; the exact keys are ``CARD_FIELDS``. Reads only."""
	employee = _require_operator()
	_check_live_meta()
	year = _int(year, getdate(nowdate()).year, 2000, 2100)
	filters = {"year": year}
	if month not in (None, ""):
		filters["month"] = f"{_int(month, 1, 1, 12):02d}"
	start = _int(start, 0, 0, 1_000_000)
	size = _int(page_length, DEFAULT_PAGE, 1, MAX_PAGE)
	scope = _owned(employee, filters)
	rows = (
		[]
		if scope is None
		else frappe.get_all(
			DOCTYPE,
			filters=scope[0],
			or_filters=scope[1],
			fields=list(CARD_FIELDS),
			order_by=ORDER,
			limit_start=start,
			limit_page_length=size + 1,
		)
	)
	return {"rows": rows[:size], "start": start, "page_length": size, "has_more": len(rows) > size}


@frappe.whitelist(methods=["GET"])
def get_my_card(name: str):
	"""One of the signed-in operator's own monthly cards with its day rows, as ``{"card", "days"}``: hours only, keys
	``CARD_FIELDS`` and ``DAY_FIELDS``. A card that does not exist, that names another operator or that lies outside
	the user's companies or projects is refused with the same PermissionError. Reads only."""
	employee = _require_operator()
	_check_live_meta()
	if not isinstance(name, str) or not name:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	scope = _owned(employee, {"name": name})
	rows = (
		[]
		if scope is None
		else frappe.get_all(
			DOCTYPE, filters=scope[0], or_filters=scope[1], fields=list(CARD_FIELDS), limit_page_length=1
		)
	)
	if not rows:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	days = frappe.get_all(
		DAY_DOCTYPE,
		filters={"parent": name, "parenttype": DOCTYPE, "parentfield": "days"},
		fields=list(DAY_FIELDS),
		order_by=DAY_ORDER,
		limit_page_length=0,
	)
	return {"card": rows[0], "days": days}
