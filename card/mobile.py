# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Card Mobile (/cdms): who may open the phone app, and the signed-in user's context.

Same model as the Frappe HR mobile app (hrms/www/hrms.py, hrms.api.get_current_employee_info,
hrms.hr.utils.check_app_permission): Frappe login, session and CSRF; an Active Employee linked to the
user; every CARD endpoint keeps its own permission checks.
"""

from collections import Counter

import frappe
from frappe import _
from frappe.utils import add_days, getdate, nowdate

import card
from card.materials import (
	APPROVER_ROLES,
	ENDED_STATUS,
	PORTAL_ROLES,
	REVIEW_ROLES,
	SUPERVISOR_ROLE,
	has_any_role,
)
from card.mobile_scope import scoped_count, scoped_rows


def active_employee(user=None):
	"""The Active Employee linked to the user (standard Employee.user_id)."""
	return frappe.db.get_value(
		"Employee",
		{"user_id": user or frappe.session.user, "status": "Active"},
		["name", "employee_name", "company"],
		as_dict=True,
	)


def catalog_only(user=None):
	"""A read-only catalog viewer of Card Mobile (phase 2b, Owner decision A): a Card User
	without a portal role. He opens only the catalog; request endpoints still refuse him."""
	from card.catalog import CATALOG_VIEW_ROLES

	return has_any_role(CATALOG_VIEW_ROLES, user) and not has_any_role(PORTAL_ROLES, user)


def monthly_cards_reader(user=None):
	"""The user's roles read Card Monthly Card (DocPerm, not only own records): the Card Mobile monthly cards editor."""
	from card.report_access import role_reads

	return role_reads("Card Monthly Card")


def equipment_reader():
	"""The user's roles read Card Equipment (DocPerm, not only own records): the equipment screens (phase b)."""
	from card.report_access import role_reads

	return role_reads("Card Equipment")


def transport_reader():
	"""The user's roles read Equipment Transport (DocPerm, not only own records): the transport screens (phase c)."""
	from card.report_access import role_reads

	return role_reads("Equipment Transport")


def has_app_permission(require_employee=True):
	"""Apps screen entry and page gate for Card Mobile: a Card portal role and, unless told
	otherwise, an Active Employee; or a catalog viewer (no Employee needed)."""
	if frappe.session.user == "Guest":
		return False
	if catalog_only():
		return True
	# phase (a), DEC-20261130-002: whoever reads Monthly Cards in Desk opens them in Card Mobile (no Employee needed)
	if monthly_cards_reader() or equipment_reader() or transport_reader():
		return True
	if not has_any_role(PORTAL_ROLES):
		return False
	return bool(active_employee()) if require_employee else True


# Reading any of these is working in CARD Desk; an operator reads none of them. Employee Tool
# Custody keeps stock users (custody, materials reports) on the Card app and its dock.
DESK_DOCTYPES = (
	"Card Equipment",
	"Card Monthly Card",
	"Card Equipment Supplier",
	"Card Equipment Customer",
	"Equipment Transport",
	"Project Diesel Fill",
	"Equipment Needs Review",
	"Employee Tool Custody",
)


def has_desk_app_permission():
	"""Apps screen entry for CARD Desk (G4), as hrms.hr.utils.check_app_permission: hidden from
	Website Users and from users who cannot read any CARD Desk document (e.g. operators)."""
	if frappe.session.user == "Administrator":
		return True
	if frappe.get_cached_value("User", frappe.session.user, "user_type") == "Website User":
		return False
	return any(frappe.has_permission(doctype, "read") for doctype in DESK_DOCTYPES)


@frappe.whitelist(methods=["GET"])
def get_session_context():
	"""The signed-in user's Card Mobile context. Reads only."""
	if not has_app_permission(require_employee=False):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	user = frappe.session.user
	return {
		"user": user,
		"full_name": frappe.utils.get_fullname(user),
		"roles": sorted(set(frappe.get_roles(user)) & set(PORTAL_ROLES)),
		"employee": active_employee(user),
		"catalog_only": catalog_only(user),
		"monthly_cards": monthly_cards_reader(),
		"equipment": equipment_reader(),
		"transports": transport_reader(),
		"card_version": card.__version__,
	}


# ---------- profile and role-based home (FR-196, issue #357) ----------

# Every CARD role a profile may name. Only roles the user really holds are returned (never a picker).
PROFILE_ROLES = (*PORTAL_ROLES, "Card User", "Card Reviewer")
LANGUAGES = ("ar", "en")
EXPIRY_FIELDS = ("registration_expiry", "inspection_expiry", "insurance_expiry", "tuv_expiry")
EXPIRY_WARNING_DAYS = 30
ACTIVE_STATUS = "نشطة"
STOPPED_STATUS = "متوقفة"
MAINTENANCE_STATUS = "في الصيانة"


def user_roles(user=None):
	"""The CARD roles the user holds, in a fixed order."""
	held = set(frappe.get_roles(user or frappe.session.user))
	return [role for role in PROFILE_ROLES if role in held]


def _require_app_access():
	if not has_app_permission(require_employee=False):
		frappe.throw(_("Not permitted"), frappe.PermissionError)


@frappe.whitelist(methods=["GET"])
def get_profile():
	"""The signed-in user's own profile: the Employee linked to the account, the CARD roles actually
	held, language and number format (no currency: Owner 2026-11-29, DEC-20261128-004). Reads only, and only the caller's own records:
	nothing here takes a name from the client. Personal data stops at what the profile shows."""
	_require_app_access()
	user = frappe.session.user
	employee = frappe.db.get_value(
		"Employee",
		{"user_id": user, "status": "Active"},
		[
			"name",
			"employee_name",
			"designation",
			"company",
			"branch",
			"cell_number",
			"company_email",
			"personal_email",
			"image",
		],
		as_dict=True,
	)
	account = frappe.db.get_value(
		"User", user, ["email", "user_image", "language", "mobile_no"], as_dict=True
	)
	company = employee.company if employee else None
	return {
		"user": user,
		"full_name": frappe.utils.get_fullname(user),
		"email": (employee and (employee.company_email or employee.personal_email)) or account.email,
		"phone": (employee and employee.cell_number) or account.mobile_no,
		"image": (employee and employee.image) or account.user_image,
		"employee": employee
		and {"name": employee.name, "designation": employee.designation, "branch": employee.branch},
		"company": company,
		"number_format": frappe.get_system_settings("number_format"),
		"language": account.language or frappe.local.lang or "en",
		"roles": user_roles(user),
		"card_version": card.__version__,
	}


@frappe.whitelist(methods=["POST"])
def set_language(language: str):
	"""Switch the signed-in user's own interface language between Arabic and English. Self only; the
	Administrator account's language is never changed."""
	_require_app_access()
	user = frappe.session.user
	if user == "Administrator":
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if language not in LANGUAGES or not language_enabled(language):
		frappe.throw(_("Unsupported language"), frappe.ValidationError)
	frappe.db.set_value("User", user, "language", language)
	frappe.clear_cache(user=user)
	return language


def language_enabled(language):
	"""The Language record exists and is enabled on this site (the User form's own Link check is skipped by
	the db.set_value of set_language)."""
	return bool(frappe.db.get_value("Language", language, "enabled"))


def verifying_companies():
	"""Companies whose Card Daily Log Settings ask a supervisor to verify a log before a manager approves it."""
	return frappe.get_all(
		"Card Daily Log Settings", filters={"require_supervisor_verification": 1}, pluck="company"
	)


def daily_log_review_scopes():
	"""The ``(filters, only_companies, except_companies)`` sets of submitted daily logs waiting for the
	signed-in reviewer's own action (card.daily_log approval flow). A Card Supervisor verifies a Pending log,
	only in a company that asks for supervisor verification. A Card Manager or System Manager approves: a
	Verified log in such a company, a Pending log in any other (the two-step flow). The sets never overlap, so
	a user with both roles gets their sum. The home count and the mobile review list read the same sets."""
	verifying = verifying_companies()
	pending = {"docstatus": 1, "approval_status": "Pending"}
	scopes = []
	if has_any_role((SUPERVISOR_ROLE,)):
		scopes.append((pending, verifying, None))
	if has_any_role(APPROVER_ROLES):
		scopes.append(({"docstatus": 1, "approval_status": "Verified by supervisor"}, verifying, None))
		scopes.append((pending, None, verifying))
	return scopes


def daily_logs_to_act_on():
	"""How many submitted daily logs wait for the signed-in reviewer's own action (``daily_log_review_scopes``)."""
	return sum(
		scoped_count(
			"Card Daily Log", filters, project_field="project", only_companies=only, except_companies=other
		)
		for filters, only, other in daily_log_review_scopes()
	)


def operational_kpis():
	"""Fleet, review queue and alert counts for a review role, in the user's permitted companies and
	projects (card.mobile_scope): the same scope for every reviewer, whatever other User Permissions
	he holds, and never wider than his role's read right."""
	today = getdate(nowdate())
	fleet = scoped_rows(
		"Card Equipment",
		["status", *EXPIRY_FIELDS],
		{"status": ["!=", ENDED_STATUS]},
		project_field="current_project",
	)
	by_status = Counter(row.status for row in fleet)
	by_project = Counter(row.current_project for row in fleet)
	fleet_by_project = sorted(
		({"project": project, "count": count} for project, count in by_project.items()),
		key=lambda row: (-row["count"], row["project"] or ""),
	)[:6]
	soon = add_days(today, EXPIRY_WARNING_DAYS)
	expiring = sum(
		1 for row in fleet if any(row.get(f) and getdate(row.get(f)) <= soon for f in EXPIRY_FIELDS)
	)
	requests = scoped_count(
		"Equipment Needs Request",
		{"docstatus": 1, "review_status": ["in", ["Pending", "In review"]]},
		project_field="project",
	)
	logs = daily_logs_to_act_on()
	return {
		"equipment": {
			"active": by_status.get(ACTIVE_STATUS, 0),
			"stopped": by_status.get(STOPPED_STATUS, 0),
			"maintenance": by_status.get(MAINTENANCE_STATUS, 0),
		},
		"fleet_by_project": fleet_by_project,
		"requests_to_review": requests,
		"logs_to_review": logs,
		"alerts": {"documents_expiring": expiring},
	}


@frappe.whitelist(methods=["GET"])
def get_home_context():
	"""What the home screen shows, by role. Operators get no KPI values at all; review roles get
	operational counts. No role gets money (DEC-20261128-004): nothing here computes revenue or
	cost, so there is nothing to leave out. The client is never the authority. Reads only."""
	_require_app_access()
	user = frappe.session.user
	reviewer = has_any_role(REVIEW_ROLES, user)
	manager = has_any_role(APPROVER_ROLES, user)
	home = {"reviewer": reviewer, "manager": manager, "kpis": None}
	if reviewer:
		home["kpis"] = operational_kpis()
	return home
