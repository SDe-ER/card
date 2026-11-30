# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Card Maintenance Report (issue #362, Owner decision DEC-20261129-003 item 6): a problem report for one machine.

A ticket, not a cost or accounting record: no amount, no stock, no GL, and CARD never creates, edits or submits an
Asset, Asset Repair, Asset Maintenance or Asset Maintenance Log. The optional ``asset_repair`` link is set by a Card
Manager in Desk and only read here (company and Asset are checked; the Asset Repair row is never written).

Flow, enforced in this controller so Desk, REST and the phone endpoints all obey it (no Workflow is used)::

    Reported  --Card Supervisor / Card Manager-->  Under repair  --Card Manager only-->  Closed

- A report is always created in ``Reported``. A Card Operator may report only a machine he operates (month-level
  rule of ``card.daily_log._operator_equipment_on``); a Supervisor or Manager may report any machine they can reach.
- Server-written fields (company, project, who and when of each step, the hour snapshots) are set here and restored
  from the stored row on every save; a client value is never kept, also through REST. Equipment, type and
  description cannot change after the report is created. A closed report cannot be changed or reopened.
- Company isolation: the company is the equipment's company; ``has_report_permission`` and
  ``report_query_conditions`` add the generic company scope and the operator row rule.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cstr, flt, now_datetime, nowdate

DOCTYPE = "Card Maintenance Report"
REPORTED = "Reported"
UNDER_REPAIR = "Under repair"
CLOSED = "Closed"
TYPES = ("Preventive", "Corrective")
OPEN_STATUSES = (REPORTED, UNDER_REPAIR)
MAX_TEXT = 1000

SUPERVISOR_ROLES = ("Card Supervisor", "Card Manager", "System Manager")
MANAGER_ROLES = ("Card Manager", "System Manager")
ASSET_FIELD = "الأصل_في_erpnext"

# written by the server only; restored from the stored row on every save
SERVER_FIELDS = (
	"company",
	"project",
	"equipment",
	"maintenance_type",
	"description",
	"reported_by",
	"reported_on",
	"hours_at_report",
	"repair_started_by",
	"repair_started_on",
	"closed_by",
	"closed_on",
	"hours_at_close",
)


def operator_only(user=None):
	"""A Card Operator with no review role: he reports and reads only the machines he operates. (Unlike the
	needs-request rule, Card User does not lift it: Card User has no right on this DocType.)"""
	from card.materials import OPERATOR_ROLE, REVIEW_ROLES, has_any_role

	user = user or frappe.session.user
	return (
		user != "Administrator"
		and OPERATOR_ROLE in frappe.get_roles(user)
		and not has_any_role(REVIEW_ROLES, user)
	)


def operator_machines(user=None):
	"""The machines the user operates this month (``card.daily_log._operator_equipment_on``)."""
	from frappe.utils import getdate

	from card.daily_log import _operator_equipment_on
	from card.materials import session_employee

	return _operator_equipment_on(session_employee(user or frappe.session.user), getdate(nowdate()))


def has_report_permission(doc, ptype=None, user=None, debug=False):
	"""Every path (read, create, REST save, set_value, delete): the generic company scope first (the company comes
	from the equipment, which the create check sees before ``validate``), then the operator rule: an operator
	passes only for a machine he operates."""
	from card.company_scope import has_company_permission

	user = user or frappe.session.user
	if not has_company_permission(doc, ptype, user):
		return False
	if not operator_only(user):
		return True
	equipment = doc.get("equipment")
	if not doc.is_new():
		equipment = frappe.db.get_value(DOCTYPE, doc.name, "equipment")
	return bool(equipment) and equipment in operator_machines(user)


def report_query_conditions(user=None, doctype=None):
	"""List twin of ``has_report_permission``: the company scope, and for an operator his machines only."""
	from card.company_scope import company_query_conditions

	user = user or frappe.session.user
	parts = [company_query_conditions(user=user, doctype=DOCTYPE)]
	if operator_only(user):
		machines = sorted(operator_machines(user))
		if not machines:
			return "1=0"
		values = ", ".join(frappe.db.escape(name) for name in machines)
		parts.append(f"`tab{DOCTYPE}`.`equipment` in ({values})")
	return " and ".join(part for part in parts if part)


def deny_share(doc, method=None):
	"""DocShare validate: Frappe lists a shared document whatever the row rules say, so a share of a report is refused
	for everyone, for a user outside the report's company and for an operator who does not operate its machine."""
	if doc.share_doctype != DOCTYPE:
		return
	if doc.get("everyone") or not doc.user:
		frappe.throw(_("A maintenance report cannot be shared with everyone."), frappe.PermissionError)
	from card.company_scope import _restricted, stored_companies

	companies = _restricted(doc.user, DOCTYPE)
	outside = companies is not None and stored_companies(DOCTYPE, doc.share_name) - set(companies)
	equipment = frappe.db.get_value(DOCTYPE, doc.share_name, "equipment")
	if outside or (operator_only(doc.user) and equipment not in operator_machines(doc.user)):
		frappe.throw(_("This maintenance report cannot be shared with that user."), frappe.PermissionError)


class CardMaintenanceReport(Document):
	def validate(self):
		if self.is_new():
			self._start()
		else:
			self._continue()
		self._check_text()

	# ---------- a new report ----------
	def _start(self):
		equipment = (
			frappe.db.get_value("Card Equipment", self.equipment, ["company", "status"], as_dict=True)
			if self.equipment
			else None
		)
		if not equipment:
			frappe.throw(_("Choose the equipment."), frappe.ValidationError)
		if not equipment.company:
			frappe.throw(
				_("Equipment {0} has no company; set its company before reporting a problem.").format(
					self.equipment
				)
			)
		from card.materials import ENDED_STATUS, equipment_project

		if equipment.status == ENDED_STATUS:
			frappe.throw(
				_("Equipment {0} has ended; a problem cannot be reported on it.").format(self.equipment)
			)
		if operator_only() and self.equipment not in operator_machines():
			frappe.throw(
				_("You can only report a problem on the equipment you operate."), frappe.PermissionError
			)
		if cstr(self.status or REPORTED) != REPORTED:
			frappe.throw(_("A maintenance report is created as Reported."), frappe.ValidationError)
		if self.maintenance_type not in TYPES:
			frappe.throw(_("Choose the maintenance type."), frappe.ValidationError)
		from card.maintenance_hours import current_hours

		self.status = REPORTED
		self.company = equipment.company
		self.project = equipment_project(self.equipment)
		self.reported_by = frappe.session.user
		self.reported_on = now_datetime()
		self.hours_at_report = flt(current_hours(self.equipment))
		for field in (
			"repair_started_by",
			"repair_started_on",
			"closed_by",
			"closed_on",
			"hours_at_close",
			"closing_notes",
			"asset_repair",
		):
			self.set(field, None)

	# ---------- a saved report ----------
	def _continue(self):
		stored = frappe.db.get_value(
			DOCTYPE,
			self.name,
			[*SERVER_FIELDS, "status", "machine_stopped", "closing_notes", "asset_repair"],
			as_dict=True,
		)
		wanted = self.status
		for field in SERVER_FIELDS:
			self.set(field, stored.get(field))
		if stored.status == CLOSED:
			if wanted != CLOSED:
				frappe.throw(_("A closed maintenance report cannot be reopened."), frappe.ValidationError)
			# a closed report is frozen; only a Card Manager may still link the Asset Repair
			self.machine_stopped = stored.machine_stopped
			self.closing_notes = stored.closing_notes
			self._check_asset_repair(stored)
			return
		if not _has_role(MANAGER_ROLES):
			self.closing_notes = stored.closing_notes
		self._check_asset_repair(stored)
		self._move(stored.status, wanted)

	def _move(self, old, new):
		self.status = old
		if new == old:
			return
		if (old, new) == (REPORTED, UNDER_REPAIR):
			if not _has_role(SUPERVISOR_ROLES):
				frappe.throw(
					_("Only a Card Supervisor or Card Manager can set a report under repair."),
					frappe.PermissionError,
				)
			self.repair_started_by = frappe.session.user
			self.repair_started_on = now_datetime()
		elif (old, new) == (UNDER_REPAIR, CLOSED):
			if not _has_role(MANAGER_ROLES):
				frappe.throw(_("Only a Card Manager can close a maintenance report."), frappe.PermissionError)
			from card.maintenance_hours import current_hours

			self.closed_by = frappe.session.user
			self.closed_on = now_datetime()
			self.hours_at_close = flt(current_hours(self.equipment))
		else:
			frappe.throw(
				_("A report moves from Reported to Under repair to Closed, in that order."),
				frappe.ValidationError,
			)
		self.status = new

	def _check_asset_repair(self, stored):
		"""The link to an Asset Repair is read-only data here: only a Card Manager sets it, it must belong to the
		same company and to the equipment's Asset. The Asset Repair is read for these checks and never written."""
		if not _has_role(MANAGER_ROLES) or self.asset_repair == stored.asset_repair:
			self.asset_repair = stored.asset_repair
			return
		if not self.asset_repair:
			return
		repair = frappe.db.get_value(
			"Asset Repair", self.asset_repair, ["company", "asset", "docstatus"], as_dict=True
		)
		asset = frappe.db.get_value("Card Equipment", self.equipment, ASSET_FIELD)
		if not repair or repair.docstatus == 2:
			frappe.throw(_("Choose an existing Asset Repair."), frappe.ValidationError)
		if repair.company != self.company or not asset or repair.asset != asset:
			frappe.throw(
				_("The Asset Repair must belong to the same company and to the Asset of this equipment."),
				frappe.ValidationError,
			)

	def _check_text(self):
		self.description = cstr(self.description).strip()
		if not self.description:
			frappe.throw(_("Describe what happened."), frappe.ValidationError)
		self.closing_notes = cstr(self.closing_notes).strip() or None
		for text in (self.description, self.closing_notes or ""):
			if len(text) > MAX_TEXT:
				frappe.throw(
					_("The text is too long: {0} characters at most.").format(MAX_TEXT),
					frappe.ValidationError,
				)


def _has_role(roles):
	from card.materials import has_any_role

	return has_any_role(roles)
