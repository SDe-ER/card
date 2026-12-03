# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Server-side scope of the CARD Mobile KPI and management reads (issues #357, #358).

A reviewer (Card Supervisor, Card Manager, System Manager) sees the machines, requests and cards of his
permitted companies, narrowed by his Project User Permissions, whoever operates them. This is the stated goal of
the management view (DEC-20261128-002, issue #358) and it is a deliberate difference from Desk: ``frappe.get_list``
also applies the Employee User Permission that ERPNext creates for a user's own Employee, and through the
``operator`` link it would hide every machine operated by someone else. The helpers below therefore read with
``frappe.get_all`` after these checks, in this order:

- the read right of the role on the DocType, ignoring document shares (``frappe.has_permission`` with no document
  returns True as soon as one document of the DocType is shared with the user), or the mobile-only grant below;
- fail closed: when the user holds a User Permission that applies to the DocType or to one of its Link fields and is
  not one of Company, Project or Employee, the result is empty, because those rules are not applied here;
- the permitted companies (``card.report_access.permitted_companies``, as the CARD reports do);
- the Project User Permissions, with an empty project allowed only while System Settings "Apply Strict User
  Permissions" is off, as in Frappe's own list filter.

Mobile-only grant (Owner decision 2026-11-28 19:10 item 4, DEC-20261128-003): a Card Supervisor has no DocPerm on
Card Monthly Card, and none is added (it would open Desk and the amounts too). ``MOBILE_ROLE_GRANTS`` lets the role
read that DocType through ``scoped_rows`` only, read-only, with a FIXED allowlist of non-money permlevel 0 fields.
A requested field, filter key or sort column outside the allowlist raises PermissionError for such a user, so a later caller
cannot leak a money field by mistake. The company, project, User Permission and share rules above apply unchanged.

Not applied, by design: the Employee User Permission (above), DocType hooks and field levels. Checked for the DocTypes
read here (Card Equipment, Card Monthly Card, Card Daily Log, Equipment Needs Request, Equipment Needs Review): no review role has an
``if_owner`` DocPerm on them, and their hooks only limit operators or repeat the company scope. A caller must not
return a field of a higher permlevel than the user reads. A DocType with a row rule for reviewers must not use these
helpers."""

import frappe
from frappe import _

from card.report_access import permitted_companies, role_reads


def strict_user_permissions():
	"""System Settings "Apply Strict User Permissions": when on, an empty Project link does not pass a Project
	User Permission (the same rule frappe.get_list applies; card/catalog.py reads it the same way)."""
	return frappe.utils.cint(frappe.get_system_settings("apply_strict_user_permissions"))


# User Permissions this module applies itself (Company, Project) or bypasses on purpose (Employee)
HANDLED_PERMISSIONS = {"Company", "Project", "Employee"}


# DocType -> role that may read it on mobile only, and the only fields (and filter keys) it may touch. Every field is
# permlevel 0 and carries no amount: no net_amount, customer_net_amount, rate or total.
STANDARD_FIELDS = frozenset({"name", "docstatus"})
MOBILE_ROLE_GRANTS = {
	"Card Monthly Card": {
		"doctype": "Card Monthly Card",
		"role": "Card Supervisor",
		"fields": frozenset(
			{
				"name",
				"equipment",
				"equipment_name",
				"project",
				"company",
				"docstatus",
				"year",
				"month",
				"working_days",
				"total_working_hours",
			}
		),
	},
	# Owner decision 2026-11-29 (DEC-20261129-003 item 5, issue #361): a Card Supervisor reads the diesel fill log of a
	# machine on mobile only. No DocPerm on Project Diesel Fill is added: it would open price and amount through REST
	# and export. Level-0 fields only (``review_status`` is level 1 and stays out); no unit_price, amount or supplier.
	"Project Diesel Fill": {
		"doctype": "Project Diesel Fill",
		"role": "Card Supervisor",
		"fields": frozenset({"name", "card_equipment", "project", "company", "docstatus", "date", "litres"}),
	},
}


def _mobile_grant(doctype):
	"""The mobile-only grant of ``doctype`` when it applies to the user: the role holds it and has no DocPerm read."""
	grant = MOBILE_ROLE_GRANTS.get(doctype)
	if grant and not role_reads(doctype) and grant["role"] in frappe.get_roles():
		return grant
	return None


def can_read(doctype):
	"""Role read right on ``doctype`` without an owner restriction, or the mobile-only grant; a document share never
	counts, and a role that reads only its own documents (``if_owner``) does not pass
	(``card.report_access.role_reads``)."""
	return role_reads(doctype) or _mobile_grant(doctype) is not None


def permitted_projects(doctype, user=None):
	"""The projects the user is limited to for ``doctype``, or None when no Project User Permission applies."""
	entries = frappe.permissions.get_user_permissions(user or frappe.session.user).get("Project") or []
	allowed = {
		entry.get("doc")
		for entry in entries
		if not entry.get("applicable_for") or entry.get("applicable_for") == doctype
	}
	return allowed or None


def has_unhandled_user_permission(doctype, user=None, project_applied=True):
	"""True when a User Permission applies to ``doctype`` or to one of its Link fields and this module does not apply it.
	Project counts as applied only when the caller names a project field (``project_applied``)."""
	handled = HANDLED_PERMISSIONS if project_applied else HANDLED_PERMISSIONS - {"Project"}
	meta = frappe.get_meta(doctype)
	targets = {doctype} | {df.options for df in meta.get_link_fields() if not df.ignore_user_permissions}
	for allow, entries in frappe.permissions.get_user_permissions(user or frappe.session.user).items():
		if allow in handled or allow not in targets:
			continue
		if any(not e.get("applicable_for") or e.get("applicable_for") == doctype for e in entries):
			return True
	return False


def _check_allowlist(grant, fields, filters, project_field, order_by):
	"""Refuse (PermissionError) any field, filter key or sort column outside the grant's allowlist. The caller builds
	these lists, so this is a guard against a later change leaking a money field, not a path a client can reach."""
	if filters is not None and not isinstance(filters, dict):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	sort = [part.strip().split()[0].strip("`") for part in (order_by or "").split(",") if part.strip()]
	used = {*fields, *(filters or {}), *sort, *([project_field] if project_field else [])}
	if any(not isinstance(name, str) for name in used) or used - grant["fields"]:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	_check_live_meta(grant)


def _check_live_meta(grant):
	"""Run-time check of the allowlist against the live meta (a site Property Setter or Custom Field may differ from the
	app JSON): every field must exist, sit at permlevel 0 and not be money-like (Currency, or a Float tied to a
	currency through its options). Anything else fails closed."""
	meta = frappe.get_meta(grant["doctype"])
	for name in grant["fields"] - STANDARD_FIELDS:
		df = meta.get_field(name)
		if (
			not df
			or (df.permlevel or 0) != 0
			or df.fieldtype == "Currency"
			or (df.fieldtype == "Float" and df.options)
		):
			frappe.throw(_("Not permitted"), frappe.PermissionError)


def _scope(
	doctype, fields, filters, project_field, order_by=None, only_companies=None, except_companies=None
):
	"""The ``(filters, or_filters)`` of a scoped read, or None when the user reads nothing (see the module
	docstring). ``only_companies`` and ``except_companies`` narrow the permitted companies further; they never
	widen them. The mobile-only grant of a DocType checks the allowlist first."""
	grant = _mobile_grant(doctype)
	if grant:
		_check_allowlist(grant, fields, filters, project_field, order_by)
	elif not role_reads(doctype):
		return None
	if has_unhandled_user_permission(doctype, project_applied=bool(project_field)):
		return None
	companies = permitted_companies(doctype)
	if only_companies is not None:
		companies = [c for c in companies if c in set(only_companies)]
	if except_companies:
		companies = [c for c in companies if c not in set(except_companies)]
	if not companies:
		return None
	where = {**(filters or {}), "company": ["in", companies]}
	or_filters = None
	projects = permitted_projects(doctype) if project_field else None
	if projects is not None:
		or_filters = [[project_field, "in", sorted(projects)]]
		if not strict_user_permissions():
			or_filters.append([project_field, "is", "not set"])
	return where, or_filters


def scoped_rows(
	doctype,
	fields,
	filters=None,
	*,
	project_field,
	order_by=None,
	limit=0,
	only_companies=None,
	except_companies=None,
):
	"""Rows of ``doctype`` in the user's permitted companies and projects (see the module docstring).

	``project_field`` is required: the Project link used for the Project User Permission, returned with the rows. Pass
	``None`` only for a DocType without a project; a Project User Permission then counts as not applied and the read fails closed. ``limit`` and ``order_by`` run in the
	query; ``limit`` 0 means no limit."""
	scope = _scope(doctype, fields, filters, project_field, order_by, only_companies, except_companies)
	if scope is None:
		return []
	where, or_filters = scope
	return frappe.get_all(
		doctype,
		filters=where,
		or_filters=or_filters,
		fields=list(dict.fromkeys([*fields, *([project_field] if project_field else [])])),
		order_by=order_by,
		limit_page_length=limit,
	)


def scoped_count(doctype, filters=None, *, project_field, only_companies=None, except_companies=None):
	"""How many rows ``scoped_rows`` would return for the same filters, counted in the query. The optional company
	lists only narrow the permitted companies (a daily log rule that differs by company)."""
	scope = _scope(doctype, [], filters, project_field, None, only_companies, except_companies)
	if scope is None:
		return 0
	where, or_filters = scope
	rows = frappe.get_all(
		doctype,
		filters=where,
		or_filters=or_filters,
		fields=[{"COUNT": "name", "as": "total"}],
	)
	return int(rows[0].total) if rows else 0
