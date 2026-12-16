# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""FR-140 (#31 D6): an engine-hour meter reading of one equipment, entered by the site supervisor (weekly, at a
handover or at a service visit).

Rules, enforced on the server for every entry point (Desk, REST, import):

- the company is always the equipment's company (the form value is replaced, never trusted);
- readings of one equipment rise with time: compared with the submitted readings just before and just after
  this one's date and time, a lower reading is refused unless it is marked as a meter reset with a reason, and a
  backdated reading may not exceed the next submitted one (and must stay above it when that one is a reset); two
  submitted readings of the same equipment never share a date and time. The check runs on every save and again on
  submit under a lock on the equipment row, so two parallel submits cannot both pass; a cancel is refused when it
  would leave the next reading out of sequence (same lock);
- ``previous_reading`` / ``previous_engine_hours`` are a snapshot taken at save/submit; consumers (WP-H1/H3) work
  out the sequence from the submitted readings themselves, not from these fields;
- an amendment amends a cancelled reading of the same company that the user may read;
- the attachment is a private JPEG, PNG, WebP or PDF of this record (card.attachment_validator).

Daily and opening readings (FR-217, owner request 2026-12-14):

- a ``Daily reading`` is one reading per equipment per calendar day and an ``Opening reading`` (the starting point of
  the daily series) one per equipment, counting drafts and submitted readings; both are taken only on a machine with
  an engine-hour meter (``meter_type`` "ساعات"). The check holds a lock on the equipment row and reads the existing
  readings with locking reads, so two parallel saves cannot both pass;
- a daily reading marked ``machine_stopped`` repeats the latest earlier reading of the machine (draft or submitted),
  written by the server; with no earlier reading it is refused (record the opening reading first). It needs no photo,
  is never a meter reset, and is submitted only after the reading it repeats is submitted;
- no new daily or opening reading on an ended machine;
- any other daily or opening reading needs its meter photo before it is submitted;
- the field recorders (role ``Card Meter Recorder``) create and edit their own drafts only; a Card Supervisor or
  Card Manager submits (approves) them. Amending needs the ``amend`` right, which the recorders do not hold.

Company isolation comes from the generic company scope (card.company_scope, FR-131). A reading feeds nothing yet:
the monthly card, the billable hours and every posting are unchanged."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, cstr, flt, get_datetime, getdate

from card.attachment_validator import (
	check_attachment_content,
	claim_file,
	new_form_prefix,
	require_record_file,
)
from card.cancel_reason import _refuse_changes as refuse_cancel_changes
from card.constants import EQUIPMENT_STATUS_ENDED, METER_TYPE_HOURS

DOCTYPE = "Equipment Meter Reading"
DAILY = "Daily reading"
OPENING = "Opening reading"
PHOTO_SOURCES = (DAILY, OPENING)


def day_bounds(moment):
	"""The first and last instant of the calendar day of ``moment`` as datetime strings."""
	day = getdate(moment)
	return f"{day} 00:00:00", f"{day} 23:59:59.999999"


def latest_earlier_reading(equipment, reading_datetime, exclude=None, for_update=False):
	"""The latest non-cancelled reading (draft or submitted) of ``equipment`` strictly before ``reading_datetime``,
	as a dict with ``name`` and ``engine_hours``, or None. ``for_update`` makes it a locking read (see
	``neighbour_readings``)."""
	filters = {
		"equipment": equipment,
		"docstatus": ["<", 2],
		"reading_datetime": ["<", get_datetime(reading_datetime)],
	}
	if exclude:
		filters["name"] = ["!=", exclude]
	rows = frappe.db.get_values(
		DOCTYPE,
		filters,
		["name", "engine_hours", "docstatus"],
		as_dict=True,
		order_by="reading_datetime desc, creation desc",
		limit=1,
		for_update=for_update,
	)
	return rows[0] if rows else None


def neighbour_readings(equipment, reading_datetime, exclude=None, for_update=False):
	"""The submitted readings of ``equipment`` just before, at and just after ``reading_datetime``
	(``exclude`` is left out), as (previous, same_time, next) rows or None. ``for_update`` makes them locking
	reads: under REPEATABLE READ a plain read after a lock wait still sees the transaction's old snapshot, a locking
	read sees the latest committed rows."""
	moment = get_datetime(reading_datetime)
	base = {"equipment": equipment, "docstatus": 1}
	if exclude:
		base["name"] = ["!=", exclude]
	fields = ["name", "reading_datetime", "engine_hours", "is_meter_reset"]

	def first(condition, order):
		rows = frappe.db.get_values(
			DOCTYPE,
			{**base, "reading_datetime": condition},
			fields,
			as_dict=True,
			order_by=f"reading_datetime {order}, creation {order}",
			limit=1,
			for_update=for_update,
		)
		return rows[0] if rows else None

	return (
		first(["<", moment], "desc"),
		first(["=", moment], "asc"),
		first([">", moment], "asc"),
	)


def on_doctype_update():
	# FR-217: the daily/opening checks read one machine's readings by date with locking reads; a composite index keeps
	# those locks inside one machine's range (single-column indexes could lock across machines)
	frappe.db.add_index(DOCTYPE, ["equipment", "reading_datetime"])


class EquipmentMeterReading(Document):
	def validate(self):
		self._set_company()
		self._validate_amended_from()
		self._validate_reset()
		self._validate_daily()
		self._validate_attachment()
		self._check_sequence()

	def before_submit(self):
		if self.source in PHOTO_SOURCES and not cint(self.machine_stopped) and not self.attachment:
			frappe.throw(_("Attach the meter photo before submitting a daily or opening reading."))
		# serialise submits of the same equipment: a parallel submit waits here and then sees this reading
		frappe.db.get_value("Card Equipment", self.equipment, "name", for_update=True)
		if self.source == DAILY and cint(self.machine_stopped):
			# a stopped reading repeats the latest earlier reading; it is approved only after that reading is
			earlier = latest_earlier_reading(
				self.equipment, self.reading_datetime, exclude=self.name, for_update=True
			)
			if earlier and cint(earlier.docstatus) == 0:
				frappe.throw(
					_(
						"Approve the earlier reading {0} first: this stopped-machine reading repeats its engine hours."
					).format(earlier.name)
				)
			if earlier:
				self.engine_hours = flt(earlier.engine_hours)
		self._check_sequence(for_update=True)

	def before_cancel(self):
		"""Cancelling a reading must not leave its neighbours out of sequence: the next submitted reading, compared
		with the new previous one, must still pass the rules it was submitted under (not lower unless a reset; a
		reset only on a lower reading). Same lock and locking reads as submit. A cancel changes nothing else: Frappe
		skips validate on a cancel and stores what the request sends, so a cancel that changes any stored field
		(hours, date, equipment, evidence) is refused through the generic FR-123 guard."""
		latest = self.get_latest()
		if latest:
			refuse_cancel_changes(self, latest, neutral=True)
		frappe.db.get_value("Card Equipment", self.equipment, "name", for_update=True)
		previous, _same_time, following = neighbour_readings(
			self.equipment, self.reading_datetime, exclude=self.name, for_update=True
		)
		if not following:
			return
		later = flt(following.engine_hours)
		if cint(following.is_meter_reset):
			if not previous or later >= flt(previous.engine_hours):
				frappe.throw(
					_(
						"Cancelling this reading would leave the meter reset {0} ({1}) without a higher previous reading. Cancel the later readings first."
					).format(following.name, later)
				)
		elif previous and later < flt(previous.engine_hours):
			frappe.throw(
				_(
					"Cancelling this reading would leave reading {0} ({1}) lower than reading {2} ({3}). Cancel the later readings first."
				).format(following.name, later, previous.name, flt(previous.engine_hours))
			)

	def on_update(self):
		if self.flags.get("attachment_row"):
			claim_file(self.flags.attachment_row, self.doctype, self.name, "attachment")

	# ---------- rules ----------
	def _set_company(self):
		company = frappe.db.get_value("Card Equipment", self.equipment, "company") if self.equipment else None
		if self.equipment and not company:
			frappe.throw(
				_("Equipment {0} has no company; set its company before recording a meter reading.").format(
					self.equipment
				)
			)
		self.company = company

	def _validate_amended_from(self):
		if not self.is_new():
			# Frappe checks amended_from on insert only: a save keeps the link the reading was created with
			self.amended_from = frappe.db.get_value(DOCTYPE, self.name, "amended_from")
		if not self.amended_from or not (self.is_new() or self.has_value_changed("amended_from")):
			return
		if not frappe.has_permission(DOCTYPE, "amend", self.amended_from):
			# Frappe checks only that the source is cancelled; the amend right (never held by Card Meter Recorder)
			# is checked here
			frappe.throw(_("You are not permitted to amend meter readings."), frappe.PermissionError)
		source = frappe.db.get_value(DOCTYPE, self.amended_from, ["company", "docstatus"], as_dict=True)
		if not source or cint(source.docstatus) != 2:
			frappe.throw(_("Only a cancelled meter reading can be amended."))
		if source.company != self.company or not frappe.has_permission(DOCTYPE, "read", self.amended_from):
			frappe.throw(
				_("An amendment of a meter reading stays in the company of the reading it amends."),
				frappe.PermissionError,
			)

	def _validate_reset(self):
		self.reset_reason = cstr(self.reset_reason).strip() or None
		if cint(self.is_meter_reset) and not self.reset_reason:
			frappe.throw(_("Enter the reason for the meter reset."))
		if not cint(self.is_meter_reset):
			self.reset_reason = None
		if flt(self.engine_hours) < 0:
			frappe.throw(_("Engine hours cannot be negative."))

	def _validate_daily(self):
		"""Daily and opening readings (FR-217): one a day / one per machine, only on a machine with an engine-hour meter; a
		stopped machine repeats its latest earlier reading."""
		if self.source != DAILY:
			self.machine_stopped = 0
		if self.source not in PHOTO_SOURCES or not self.equipment:
			return
		# serialise daily/opening saves of the same equipment; the reads below are locking reads, because under
		# REPEATABLE READ a plain read after the lock wait still sees the transaction's old snapshot
		machine = frappe.db.get_value(
			"Card Equipment", self.equipment, ["meter_type", "status"], as_dict=True, for_update=True
		)
		if not machine or machine.meter_type != METER_TYPE_HOURS:
			frappe.throw(
				_("Equipment {0} has no engine-hour meter; it takes no daily or opening reading.").format(
					self.equipment
				)
			)
		if self.is_new() and machine.status == EQUIPMENT_STATUS_ENDED:
			frappe.throw(
				_("Equipment {0} has ended; it takes no new daily or opening reading.").format(self.equipment)
			)
		exclude = None if self.is_new() else self.name
		filters = {"equipment": self.equipment, "docstatus": ["<", 2], "source": self.source}
		if exclude:
			filters["name"] = ["!=", exclude]
		if self.source == DAILY:
			start, end = day_bounds(self.reading_datetime)
			filters["reading_datetime"] = ["between", [start, end]]
		existing = frappe.db.get_value(DOCTYPE, filters, "name", for_update=True)
		if existing:
			# the other reading is not named: it may be another recorder's draft
			if self.source == DAILY:
				frappe.throw(
					_("Equipment {0} already has a daily reading for {1}.").format(
						self.equipment, getdate(self.reading_datetime)
					)
				)
			frappe.throw(_("Equipment {0} already has its opening reading.").format(self.equipment))
		if not cint(self.machine_stopped):
			return
		if cint(self.is_meter_reset):
			frappe.throw(_("A stopped machine keeps its reading; it cannot be a meter reset."))
		earlier = latest_earlier_reading(
			self.equipment, self.reading_datetime, exclude=exclude, for_update=True
		)
		if not earlier:
			frappe.throw(
				_(
					"Equipment {0} has no earlier reading to repeat. Record its opening reading with the meter photo first."
				).format(self.equipment)
			)
		self.engine_hours = flt(earlier.engine_hours)

	def _validate_attachment(self):
		"""A private file of this record (or the user's own upload, which this record then claims), checked when it
		is set or changed; an amendment keeps the file of the cancelled reading it amends."""
		self.flags.attachment_row = None
		temporary = self.get("__temporary_name") if self.is_new() else None
		if temporary and not cstr(temporary).startswith(new_form_prefix(self.doctype)):
			# not an unsaved-form name (e.g. another record's name): never let Frappe relink files from it
			self.__dict__.pop("__temporary_name", None)
			temporary = None
		url = self.attachment
		if not url or not (self.is_new() or self.has_value_changed("attachment")):
			return
		if (
			self.is_new()
			and self.amended_from
			and url == frappe.db.get_value(DOCTYPE, self.amended_from, "attachment")
		):
			require_record_file(url, self.doctype, self.amended_from, attached_only=True)
			return
		row = require_record_file(url, self.doctype, self.name, temporary)
		check_attachment_content(url, file_row=row)
		self.flags.attachment_row = row

	def _check_sequence(self, for_update=False):
		if not self.equipment or not self.reading_datetime:
			return
		previous, same_time, following = neighbour_readings(
			self.equipment,
			self.reading_datetime,
			exclude=None if self.is_new() else self.name,
			for_update=for_update,
		)
		if same_time:
			frappe.throw(
				_("Equipment {0} already has the submitted meter reading {1} at {2}.").format(
					self.equipment, same_time.name, self.reading_datetime
				)
			)
		# a snapshot at save/submit: a later backdated or cancelled reading does not update it (see the field note)
		self.previous_reading = previous.name if previous else None
		self.previous_engine_hours = flt(previous.engine_hours) if previous else 0
		hours = flt(self.engine_hours)
		if cint(self.is_meter_reset):
			if not previous or hours >= flt(previous.engine_hours):
				frappe.throw(
					_("Mark a meter reset only when the reading is lower than the previous reading.")
				)
		elif previous and hours < flt(previous.engine_hours):
			frappe.throw(
				_(
					"Engine hours {0} are lower than the previous reading {1} ({2}). Mark the reading as a meter reset and enter the reason, or correct it."
				).format(hours, previous.name, flt(previous.engine_hours))
			)
		if following and not cint(following.is_meter_reset) and hours > flt(following.engine_hours):
			frappe.throw(
				_("Engine hours {0} are higher than the later reading {1} ({2}).").format(
					hours, following.name, flt(following.engine_hours)
				)
			)
		if following and cint(following.is_meter_reset) and flt(following.engine_hours) >= hours:
			# the later reset would no longer be lower than its previous reading
			frappe.throw(
				_(
					"The later meter reset {0} ({1}) must stay lower than this reading; engine hours {2} are too low."
				).format(following.name, flt(following.engine_hours), hours)
			)
