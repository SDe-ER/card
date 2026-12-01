# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Next-service hours of one machine (issue #362). Derived on every call, never stored, no money.

Formula (Owner decision DEC-20261129-003 item 6; the two readings of "last meter reading + service interval,
consumed by card hours" are pinned here):

1. The service interval is ``Card Equipment.service_interval_hours``. None set: state ``not_configured``.
2. The baseline (the last service) is the later of
   - the latest CLOSED Preventive ``Card Maintenance Report`` (``closed_on``, ``hours_at_close``), and
   - the machine's own ``last_service_date`` / ``last_service_meter``.
   On the same day the report wins. None of them: state ``no_baseline``. A plain meter reading, a "Service
   reading" included, never becomes a baseline: only a closed preventive report or the machine fields do.
3. Meter basis (a baseline with an engine-hour value and at least one submitted ``Equipment Meter Reading``):
   ``current = latest reading + submitted card hours of the days after that reading's day`` and
   ``hours since service = current - baseline hours``; the next service is due at ``baseline hours + interval``.
   ``estimated`` is true when card hours were added to the reading. A meter reset after the baseline's own
   time gives state ``no_data`` and no number (the scale changed). The engine-hour value of a REPORT baseline is
   worked out at read time (``hours_at``: the reading at or before the close plus the card hours up to the close day),
   not taken from the snapshot stored at the close, because card days submitted after the close would otherwise be
   counted since the service although they happened before it; the stored snapshot is only the fallback.
4. Card-hours basis (a baseline with a date and no usable engine-hour pair, including a service meter that is newer
   than the latest reading): ``hours since service`` is the submitted card hours of the days after the baseline day;
   no absolute meter value is returned. A meter baseline without a date and without a usable reading gives
   ``no_data`` (``meter_below_baseline`` or ``no_reading``). A baseline without a date ignores older resets.
5. ``remaining = interval - hours since service``. State ``overdue`` below 0, ``warning`` up to and including
   ``WARNING_HOURS`` (50), else ``ok``. ``warning`` is true for both ``warning`` and ``overdue``.

Card hours are the working hours of the day rows of SUBMITTED monthly cards (cancelled cards excluded; an
amendment replaces its original), the same source as the Diesel Variance Anomaly report. They are billable hours,
not engine hours, so a meter value built on them is an estimate. The days after a date start the next day: the
hours of the reading's own day are never added twice.

This module reads Equipment Meter Reading and Card Monthly Card itself and returns derived numbers only; it never
returns a reading row. The caller checks the user's scope on the equipment first (``card.mobile_maintenance``)."""

import frappe
from frappe.query_builder.functions import Sum
from frappe.utils import flt, getdate

DOCTYPE = "Card Maintenance Report"
READING = "Equipment Meter Reading"

WARNING_HOURS = 50

OK = "ok"
WARNING = "warning"
OVERDUE = "overdue"
NOT_CONFIGURED = "not_configured"
NO_BASELINE = "no_baseline"
NO_DATA = "no_data"


def card_hours_after(equipment, after_date, until=None):
	"""Working hours of the submitted card days of ``equipment`` dated after ``after_date`` (a date, or None for
	every day) and, when ``until`` is given, up to and including that date."""
	card = frappe.qb.DocType("Card Monthly Card")
	day = frappe.qb.DocType("Card Monthly Card Day")
	query = (
		frappe.qb.from_(day)
		.join(card)
		.on(card.name == day.parent)
		.select(Sum(day.working_hours))
		.where(
			(day.parenttype == "Card Monthly Card")
			& (day.parentfield == "days")
			& (card.equipment == equipment)
			& (card.docstatus == 1)
			& (day.working_hours > 0)
		)
	)
	if after_date:
		query = query.where(day.operation_date > getdate(after_date))
	if until:
		query = query.where(day.operation_date <= getdate(until))
	rows = query.run()
	return flt(rows[0][0]) if rows and rows[0] else 0.0


def latest_reading(equipment):
	"""The latest submitted meter reading of ``equipment`` as a dict, or None."""
	rows = frappe.db.get_values(
		READING,
		{"equipment": equipment, "docstatus": 1},
		["reading_datetime", "engine_hours"],
		as_dict=True,
		order_by="reading_datetime desc, creation desc",
		limit=1,
	)
	return rows[0] if rows else None


def _reset_since(equipment, moment):
	"""True when a submitted meter reset exists strictly after ``moment`` (the closing time of the report, or the end
	of the service day of the machine's own fields). A baseline without a date has no moment to compare with: the
	service meter was typed against the meter as it is now, so an older reset does not block it."""
	if not moment:
		return False
	return bool(
		frappe.db.exists(
			READING,
			{"equipment": equipment, "docstatus": 1, "is_meter_reset": 1, "reading_datetime": [">", moment]},
		)
	)


def hours_at(equipment, moment):
	"""The estimated engine-hour value of the machine at ``moment``: the latest submitted reading at or before it plus
	the submitted card hours from the day after that reading up to the day of ``moment``. None without such a reading.
	Worked out at read time, so card days submitted after the service are counted on both sides of the comparison."""
	rows = frappe.db.get_values(
		READING,
		{"equipment": equipment, "docstatus": 1, "reading_datetime": ["<=", moment]},
		["reading_datetime", "engine_hours"],
		as_dict=True,
		order_by="reading_datetime desc, creation desc",
		limit=1,
	)
	if not rows:
		return None
	reading = rows[0]
	return flt(reading.engine_hours) + card_hours_after(
		equipment, getdate(reading.reading_datetime), until=getdate(moment)
	)


def current_hours(equipment):
	"""The estimated engine-hour value of the machine now: its latest submitted reading plus the card hours after
	that reading's day. None when the machine has no submitted reading."""
	reading = latest_reading(equipment)
	if not reading:
		return None
	return flt(reading.engine_hours) + card_hours_after(equipment, getdate(reading.reading_datetime))


def _close_hours(equipment, report):
	"""The engine-hour value at the close of ``report``: worked out now from the readings and the card days submitted
	so far (a value of 0 h is kept), the stored snapshot only when no reading exists at or before the close."""
	derived = hours_at(equipment, report.closed_on)
	return derived if derived is not None else (flt(report.hours_at_close) or None)


def baseline(equipment, machine=None):
	"""``{"source", "date", "hours"}`` of the last service, or None (see the module docstring, rule 2)."""
	machine = machine or frappe.db.get_value(
		"Card Equipment", equipment, ["last_service_meter", "last_service_date"], as_dict=True
	)
	closed = frappe.db.get_values(
		DOCTYPE,
		{"equipment": equipment, "maintenance_type": "Preventive", "status": "Closed"},
		["closed_on", "hours_at_close"],
		as_dict=True,
		order_by="closed_on desc, creation desc",
		limit=1,
	)
	report = (
		{
			"source": "report",
			"moment": str(closed[0].closed_on),
			"date": getdate(closed[0].closed_on),
			# derived now from the readings and the card days submitted so far; the snapshot stored at the close
			# (hours_at_close) misses card days that were submitted later, so it is only the fallback
			"hours": _close_hours(equipment, closed[0]),
		}
		if closed and closed[0].closed_on
		else None
	)
	own = None
	if machine and (machine.last_service_date or flt(machine.last_service_meter)):
		own = {
			"source": "machine",
			"moment": f"{getdate(machine.last_service_date)} 23:59:59" if machine.last_service_date else None,
			"date": getdate(machine.last_service_date) if machine.last_service_date else None,
			"hours": flt(machine.last_service_meter) or None,
		}
	if report and own:
		return own if own["date"] and own["date"] > report["date"] else report
	return report or own


def _state(remaining):
	if remaining < 0:
		return OVERDUE
	return WARNING if remaining <= WARNING_HOURS else OK


def _empty(state, interval, reason=None):
	return {
		"state": state,
		"reason": reason,
		"warning": False,
		"warning_hours": WARNING_HOURS,
		"interval_hours": interval or None,
		"baseline_source": None,
		"baseline_date": None,
		"baseline_hours": None,
		"current_hours": None,
		"next_service_hours": None,
		"hours_since_service": None,
		"remaining_hours": None,
		"basis": None,
		"estimated": False,
	}


def next_service(equipment):
	"""The next-service block of ``equipment`` (see the module docstring). Reads only."""
	machine = frappe.db.get_value(
		"Card Equipment",
		equipment,
		["service_interval_hours", "last_service_meter", "last_service_date"],
		as_dict=True,
	)
	interval = flt(machine.service_interval_hours) if machine else 0.0
	if interval <= 0:
		return _empty(NOT_CONFIGURED, 0)
	start = baseline(equipment, machine)
	if not start:
		return _empty(NO_BASELINE, interval)
	out = _empty(NO_DATA, interval)
	out.update(
		baseline_source=start["source"],
		baseline_date=str(start["date"]) if start["date"] else None,
		baseline_hours=start["hours"],
	)
	reading = latest_reading(equipment) if start["hours"] is not None else None
	since = None
	if reading:
		if _reset_since(equipment, start["moment"]):
			out["reason"] = "meter_reset"
			return out
		extra = card_hours_after(equipment, getdate(reading.reading_datetime))
		current = flt(reading.engine_hours) + extra
		if current >= start["hours"]:
			since = current - start["hours"]
			out.update(
				basis="meter",
				estimated=extra > 0,
				current_hours=round(current, 2),
				next_service_hours=round(start["hours"] + interval, 2),
			)
		elif not start["date"]:
			# the service meter is newer than the latest reading and there is no date to count card hours from
			out["reason"] = "meter_below_baseline"
			return out
	if since is None:
		if not start["date"]:
			out["reason"] = "no_reading"
			return out
		# no usable meter pair: count the card hours since the day of the last service (also when the service
		# meter is newer than the latest reading)
		since = card_hours_after(equipment, start["date"])
		out.update(basis="card_hours")
	remaining = interval - since
	state = _state(remaining)
	out.update(
		state=state,
		reason=None,
		warning=state in (WARNING, OVERDUE),
		hours_since_service=round(since, 2),
		remaining_hours=round(remaining, 2),
	)
	return out
