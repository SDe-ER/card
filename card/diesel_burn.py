# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Diesel burn of one machine over a period: measured litres, hours, actual litres per hour against the
standard rate, and the variance warning (issue #361, CARD Mobile).

Pure reads, no permission check and no write: the callers (``card.mobile_diesel``) decide who may see what.
The figures are the ones of the Diesel Variance Anomaly report (FR-151) for the same machine and period, because
this module reuses the report's batched readers: measured litres are the SUBMITTED direct fills of the machine
(a project-tank fill is never split per machine, owner decision 2026-11-10); hours are the engine hours of the
submitted meter readings when they cover the period, else the operating hours of the days of the company's
SUBMITTED monthly cards (the billable-hours proxy); the
expected litres are the sum over the days of hours times the FR-144 rate of that day. A deviation is an analytical
signal, not a fuel loss.

The variance threshold is one rule for the report and the mobile screen (``variance_threshold``): the company's
row in Card Settings ``diesel_variance_thresholds`` or, when the company has none, the default of
``DEFAULT_VARIANCE_PCT`` percent. A row whose four values are all off stays "nothing is flagged"."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate, nowdate

THRESHOLD_TABLE = "diesel_variance_thresholds"
THRESHOLD_DOCTYPE = "Card Diesel Variance Threshold"
DEFAULT_VARIANCE_PCT = 10
MIN_DAYS, MAX_DAYS, DEFAULT_DAYS = 7, 90, 30
# a fill is lumpy: below this many operating hours in the window the actual rate says nothing
MIN_HOURS = 20

BASIS_ENGINE = "engine_hours"
BASIS_CARD = "card_hours"

STATE_OK = "ok"
STATE_WARNING = "warning"
STATE_NO_STANDARD = "no_standard"
STATE_NOT_ENOUGH = "not_enough_data"


def variance_threshold(company):
	"""The company's variance threshold row, or the default (10 percent, no litre minimum, no other flag) when the
	company has no row, or None when its row has every value off (an explicit "flag nothing")."""
	rows = frappe.get_all(
		THRESHOLD_DOCTYPE,
		filters={
			"parent": "Card Settings",
			"parenttype": "Card Settings",
			"parentfield": THRESHOLD_TABLE,
			"company": company,
		},
		fields=[
			"variance_pct_threshold",
			"min_variance_litres",
			"flag_fill_without_hours",
			"flag_hours_without_fill",
		],
		limit=1,
	)
	if not rows:
		return frappe._dict(
			variance_pct_threshold=DEFAULT_VARIANCE_PCT,
			min_variance_litres=0,
			flag_fill_without_hours=0,
			flag_hours_without_fill=0,
			is_default=1,
		)
	row = rows[0]
	if not (
		flt(row.variance_pct_threshold)
		or flt(row.min_variance_litres)
		or cint(row.flag_fill_without_hours)
		or cint(row.flag_hours_without_fill)
	):
		return None
	return row


def variance_exceeds(threshold, variance, expected, filled, variance_pct):
	"""True when a machine's variance is beyond the threshold: both the percent and the litre limits that are set
	must be reached, in either direction. The report and the mobile screen call this one rule."""
	if not threshold:
		return False
	pct_limit = flt(threshold.variance_pct_threshold)
	litres_limit = flt(threshold.min_variance_litres)
	if not (pct_limit or litres_limit) or not (variance and expected and filled):
		return False
	pct_hit = not pct_limit or abs(flt(variance_pct)) >= pct_limit
	litres_hit = not litres_limit or abs(variance) >= litres_limit
	return pct_hit and litres_hit


def window(days=DEFAULT_DAYS, on=None):
	"""``(start, end)`` of the rolling window of ``days`` days ending on ``on`` (today), both included."""
	try:
		days = int(days)
	except (TypeError, ValueError):
		days = 0
	if not MIN_DAYS <= days <= MAX_DAYS:
		frappe.throw(
			_("Choose a period of {0} to {1} days.").format(MIN_DAYS, MAX_DAYS), frappe.ValidationError
		)
	end = getdate(on or nowdate())
	return add_days(end, -(days - 1)), end


def burn(equipment, start, end, fill_scope=None, card_scope=None):
	"""The burn of ``equipment`` between ``start`` and ``end`` (dates, both included) as a dict:
	``measured_litres``, ``hours``, ``hours_basis`` (``engine_hours`` or ``card_hours``), ``actual_lph`` (None
	without hours or litres), ``standard_lph``, ``standard_source`` (a ``card.consumption`` source, None without a
	rate), ``expected_litres``, ``variance_litres``, ``deviation_pct``, ``threshold_pct`` and ``state``.

	The hours basis is the report's: engine hours from the submitted meter readings when they cover the whole
	period and the session user may read Equipment Meter Reading, otherwise the card hours. ``fill_scope`` and
	``card_scope`` are the user's Project User Permissions for the fills and the monthly cards, each ``(project
	names, allow an empty project)`` or None for no limit; with a limit the engine hours are not used, because they
	belong to the equipment and not to a project (the report does the same with its project filter)."""
	from card.card.report.diesel_variance_anomaly import diesel_variance_anomaly as report

	company = frappe.db.get_value("Card Equipment", equipment, "company")
	filters = frappe._dict(company=company, equipment=equipment, fill_scope=fill_scope, card_scope=card_scope)
	fills, _tank = report._direct_fills(filters, start, end)
	measured = flt(sum(m["litres"] for m in (fills.get(equipment) or {}).values()), 3)
	engine = None
	if not (fill_scope or card_scope) and frappe.has_permission(report.READING, "read"):
		readings = report._readings(filters, start, end)
		engine = report.EngineHours(readings.get(equipment) or []).for_period(start, end)
	if engine:
		day_hours = engine[0]
	else:
		card_days = report._card_hours(filters, start, end).get(equipment) or {}
		day_hours = {day: v["hours"] for day, v in card_days.items() if start <= day <= end}
	hours = flt(sum(day_hours.values()), 2)

	expected, sources, missing = 0.0, set(), False
	info = report._equipment_info({equipment}, filters)
	if info:
		book = report.RateBook(info)
		for day, h in sorted(day_hours.items()):
			if h <= 0:
				continue
			rate, source = book.rate(equipment, day)
			if rate is None:
				missing = True
				continue
			sources.add(source)
			expected += h * rate
	expected = None if missing or not info else flt(expected, 3)
	variance = flt(measured - expected, 3) if expected is not None else None
	deviation = flt(variance / expected * 100, 2) if expected else None
	threshold = variance_threshold(company)

	if hours < MIN_HOURS or not measured:
		state = STATE_NOT_ENOUGH
	elif not expected:
		state = STATE_NO_STANDARD
	elif variance_exceeds(threshold, variance, expected, measured, deviation):
		state = STATE_WARNING
	else:
		state = STATE_OK
	return {
		"measured_litres": measured,
		"hours": hours,
		"hours_basis": BASIS_ENGINE if engine else BASIS_CARD,
		"actual_lph": flt(measured / hours, 2) if hours and measured else None,
		"standard_lph": flt(expected / hours, 2) if expected and hours else None,
		"standard_source": ", ".join(sorted(sources)) or None,
		"expected_litres": expected,
		"variance_litres": variance,
		"deviation_pct": deviation,
		"threshold_pct": flt(threshold.variance_pct_threshold) if threshold else None,
		"state": state,
	}
