# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Daily Meter vs Card Hours (FR-217, owner request 2026-12-14). Read-only.

For each pair of consecutive SUBMITTED meter readings of a machine (the daily readings and every other source), the
engine hours the meter moved (later reading minus earlier reading) against the working hours of the submitted monthly
card days after the earlier reading's day up to and including the later reading's day (the same rule and source as
``card.maintenance_hours.card_hours_after``, the next-service hours; read once for all the pairs). A pair whose later reading is a meter reset
has no comparable movement and is shown as such. A row is listed when its later reading falls in the period.

Card hours are billable working hours, not engine hours, and a reading is taken at some time of its day, so a small
difference is normal; ``tolerance`` (default 1 hour) sets what counts as a match.

Scope: one company the user may see for both meter readings and monthly cards (card.report_access.resolve_company);
the readings are read through frappe.get_list (DocPerms, Company User Permissions). Nothing is written."""

from itertools import pairwise

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate

from card.report_access import readable_links, resolve_company

READING = "Equipment Meter Reading"
CARD = "Card Monthly Card"
FIELDS = [
	"name",
	"equipment",
	"reading_datetime",
	"engine_hours",
	"is_meter_reset",
	"source",
	"machine_stopped",
]

MATCH = "Matches"
METER_HIGHER = "Meter higher"
CARD_HIGHER = "Card higher"
RESET = "Meter reset"


def execute(filters=None):
	filters = frappe._dict(filters or {})
	company = resolve_company(filters, READING, CARD)
	if not frappe.has_permission(READING, "read") or not frappe.has_permission(CARD, "read"):
		frappe.throw(
			_("This report needs read access to the meter readings and the monthly cards."),
			frappe.PermissionError,
		)
	if not (filters.get("from_date") and filters.get("to_date")):
		frappe.throw(_("Select the period of the report."))
	start, end = getdate(filters.from_date), getdate(filters.to_date)
	if end < start:
		frappe.throw(_("Invalid period: end is before start"))
	tolerance = flt(filters.get("tolerance")) if filters.get("tolerance") not in (None, "") else 1.0
	if tolerance < 0:
		frappe.throw(_("The allowed difference cannot be negative."))

	data = comparison_rows(company, start, end, equipment=filters.get("equipment"), tolerance=tolerance)
	compared = [r for r in data if r["result"] != RESET]
	summary = [
		{"label": _("Compared pairs"), "value": len(compared), "datatype": "Int", "indicator": "Blue"},
		{
			"label": _("Meter hours"),
			"value": flt(sum(r["meter_hours"] for r in compared), 2),
			"datatype": "Float",
			"indicator": "Blue",
		},
		{
			"label": _("Card hours"),
			"value": flt(sum(r["card_hours"] for r in compared), 2),
			"datatype": "Float",
			"indicator": "Blue",
		},
		{
			"label": _("Differences"),
			"value": sum(1 for r in compared if r["result"] != MATCH),
			"datatype": "Int",
			"indicator": "Orange" if any(r["result"] != MATCH for r in compared) else "Green",
		},
	]
	message = _(
		"Meter hours are the engine hours between two approved readings; card hours are the working hours of the approved monthly card days after the first reading's day up to the second reading's day."
	)
	columns = get_columns()
	return readable_links(columns, data), data, message, None, summary


def comparison_rows(company, start, end, equipment=None, tolerance=1.0):
	"""One row per pair of consecutive submitted readings whose later reading falls in ``start`` .. ``end``."""
	filters = {
		"company": company,
		"docstatus": 1,
		"reading_datetime": ["between", [f"{start} 00:00:00", f"{end} 23:59:59.999999"]],
	}
	if equipment:
		filters["equipment"] = equipment
	readings = frappe.get_list(
		READING,
		filters=filters,
		fields=FIELDS,
		order_by="equipment asc, reading_datetime asc, creation asc",
		limit=0,
	)
	by_machine = {}
	for row in readings:
		by_machine.setdefault(row.equipment, []).append(row)
	names = (
		dict(
			frappe.get_all(
				"Card Equipment",
				filters={"name": ["in", list(by_machine)]},
				fields=["name", "equipment_name"],
				as_list=True,
			)
		)
		if by_machine
		else {}
	)
	pairs = []
	for machine, series in by_machine.items():
		before = frappe.get_list(
			READING,
			filters={
				"company": company,
				"equipment": machine,
				"docstatus": 1,
				"reading_datetime": ["<", series[0].reading_datetime],
			},
			fields=FIELDS,
			order_by="reading_datetime desc, creation desc",
			limit=1,
		)
		pairs.extend((earlier, later, names.get(machine)) for earlier, later in pairwise(before + series))
	days = _card_days(pairs)
	return [
		_pair(earlier, later, name, tolerance, days.get(later.equipment, ()))
		for earlier, later, name in pairs
	]


def _result_label(result):
	return {
		MATCH: _("Matches"),
		METER_HIGHER: _("Meter higher"),
		CARD_HIGHER: _("Card higher"),
		RESET: _("Meter reset"),
	}[result]


def _card_days(pairs):
	"""``{equipment: [(operation_date, working_hours)]}``: the submitted card days with hours of the machines of
	``pairs`` from the earliest reading day on, in one query (the rule of ``card_hours_after``)."""
	if not pairs:
		return {}
	machines = list({later.equipment for _earlier, later, _name in pairs})
	first = min(getdate(earlier.reading_datetime) for earlier, _later, _name in pairs)
	last = max(getdate(later.reading_datetime) for _earlier, later, _name in pairs)
	card = frappe.qb.DocType("Card Monthly Card")
	day = frappe.qb.DocType("Card Monthly Card Day")
	rows = (
		frappe.qb.from_(day)
		.join(card)
		.on(card.name == day.parent)
		.select(card.equipment, day.operation_date, day.working_hours)
		.where(
			(day.parenttype == "Card Monthly Card")
			& (day.parentfield == "days")
			& (card.equipment.isin(machines))
			& (card.docstatus == 1)
			& (day.working_hours > 0)
			& (day.operation_date > first)
			& (day.operation_date <= last)
		)
		.run()
	)
	out = {}
	for equipment, operation_date, hours in rows:
		out.setdefault(equipment, []).append((getdate(operation_date), flt(hours)))
	return out


def _pair(earlier, later, equipment_name, tolerance, card_days):
	if cint(later.is_meter_reset):
		meter, card, difference, status = None, None, None, RESET
	else:
		meter = flt(later.engine_hours) - flt(earlier.engine_hours)
		after, until = getdate(earlier.reading_datetime), getdate(later.reading_datetime)
		card = sum(hours for day, hours in card_days if after < day <= until)
		difference = flt(meter - card, 2)
		status = MATCH if abs(difference) <= tolerance else METER_HIGHER if difference > 0 else CARD_HIGHER
	return {
		"equipment": later.equipment,
		"equipment_name": equipment_name,
		"from_reading": earlier.name,
		"from_datetime": earlier.reading_datetime,
		"meter_start": flt(earlier.engine_hours),
		"to_reading": later.name,
		"to_datetime": later.reading_datetime,
		"meter_end": flt(later.engine_hours),
		"machine_stopped": cint(later.machine_stopped),
		"meter_hours": flt(meter, 2) if meter is not None else 0.0,
		"card_hours": flt(card, 2) if card is not None else 0.0,
		"difference": difference if difference is not None else 0.0,
		"result": status,
		"status": _result_label(status),
	}


def get_columns():
	return [
		{
			"fieldname": "equipment",
			"label": _("Equipment"),
			"fieldtype": "Link",
			"options": "Card Equipment",
			"width": 120,
		},
		{"fieldname": "equipment_name", "label": _("Equipment name"), "fieldtype": "Data", "width": 150},
		{"fieldname": "from_datetime", "label": _("From"), "fieldtype": "Datetime", "width": 150},
		{"fieldname": "to_datetime", "label": _("To"), "fieldtype": "Datetime", "width": 150},
		{"fieldname": "meter_start", "label": _("Meter at start"), "fieldtype": "Float", "width": 110},
		{"fieldname": "meter_end", "label": _("Meter at end"), "fieldtype": "Float", "width": 110},
		{"fieldname": "meter_hours", "label": _("Meter hours"), "fieldtype": "Float", "width": 100},
		{"fieldname": "card_hours", "label": _("Card hours"), "fieldtype": "Float", "width": 100},
		{"fieldname": "difference", "label": _("Meter minus card hours"), "fieldtype": "Float", "width": 100},
		{"fieldname": "status", "label": _("Comparison result"), "fieldtype": "Data", "width": 120},
		{"fieldname": "machine_stopped", "label": _("Machine stopped"), "fieldtype": "Check", "width": 80},
		{
			"fieldname": "to_reading",
			"label": _("Later reading"),
			"fieldtype": "Link",
			"options": READING,
			"width": 120,
		},
	]
