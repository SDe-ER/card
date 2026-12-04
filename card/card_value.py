# Copyright (c) 2026, SDCE and contributors
# For license information, please see LICENSE
"""Value of a monthly card for the CARD dashboard (FR-111, Owner 2026-11-10).

Every card shows its value, whatever the equipment's ownership:

- rented from a supplier (مستأجَرة من مورد, إيجار من الباطن): the supplier net amount (cost);
- rented out to a customer (مؤجَّرة لعميل, إيجار من الباطن): the customer net amount (billing value);
- owned or managed equipment (ملك, طرف ثالث) with an internal operating rate: hours (or working days) x that
  rate (internal value).

Each value stays in its own series; one card can carry two of them (an owned crusher rented to a customer with
an internal rate), and they are never added into one number. A card with no supplier or customer side and no
internal rate still counts: it is listed as a card without an internal rate, with its hours.

Display and analysis only: nothing here writes a document or a GL entry. Every read goes through
``frappe.get_list``, so DocType permissions, Company User Permissions and field levels apply. The internal rate is
a level-2 field of Card Equipment: a user who cannot read it gets no internal series and no missing-rate count.
"""

import frappe
from frappe import _
from frappe.model import get_permitted_fields
from frappe.utils import add_months, cint, flt, get_first_day, get_last_day, getdate, nowdate
from frappe.utils.dateutils import (
	get_dates_from_timegrain,
	get_from_date_from_timespan,
	get_period,
	get_period_beginning,
)

from card.constants import (
	CUSTOMER_BILLING_DIRECTIONS,
	OWNED,
	SUPPLIER_BILLING_DIRECTIONS,
	THIRD_PARTY,
	derive_direction,
)
from card.field_privacy import can_view_money

CARD = "Card Monthly Card"
EQUIPMENT = "Card Equipment"
PER_DAY = "باليوم"
# FR-166: customer rate per m³ (loads x load volume x rate); customer side only
PER_VOLUME_M3 = "بالمتر المكعب"
INTERNAL_OWNERSHIPS = (OWNED, THIRD_PARTY)
RATE_FIELDS = ("internal_rate", "internal_rate_basis", "internal_hourly_rate")
CARD_FIELDS = (
	"name",
	"company",
	"equipment",
	"from_date",
	"ownership",
	"card_direction",
	"net_amount",
	"customer_net_amount",
	"total_working_hours",
	"billable_stopped_hours",
	"billable_stopped_days",
	"working_days",
)
SERIES = ("supplier", "customer", "internal")

# FR-138 (#123, #44; C-05, O-06): how a per-day ("باليوم") supplier or customer rate becomes a card amount.
# "Prorated by hours" (the default, the behaviour before FR-138): billed hours x rate / daily hours.
# "Full day": billed days x rate, whatever the hours of each day. Set per equipment (day_billing_basis);
# a submitted card keeps the basis it was priced with (day_billing_basis_used).
DAY_BASIS_PRORATED = "Prorated by hours"
DAY_BASIS_FULL_DAY = "Full day"
DAY_BILLING_BASES = (DAY_BASIS_PRORATED, DAY_BASIS_FULL_DAY)


def day_billing_basis(value):
	"""The day billing basis of a stored value: "Full day" only when set so; anything else (empty on an
	equipment or a card saved before FR-138) is the default "Prorated by hours"."""
	return DAY_BASIS_FULL_DAY if value == DAY_BASIS_FULL_DAY else DAY_BASIS_PRORATED


def bills_full_days(rate_basis, basis):
	"""True when a side with this rate basis is billed by full days: only a per-day rate under "Full day"."""
	return rate_basis == PER_DAY and day_billing_basis(basis) == DAY_BASIS_FULL_DAY


def exact_hourly_rate(rate_basis, rate, daily_hours):
	"""The unrounded hourly rate a card prices with (CardMonthlyCard._hourly_for without its errors):
	per hour = rate; per day = rate / the daily hours; per month = rate / the standard month hours.
	An undefined basis or missing daily hours give 0; a per-month rate without Standard month hours in Card
	Settings is refused (#50). Never the 2-decimal rate shown on the equipment
	(425 / 8 = 53.125, not 53.13)."""
	if rate_basis == PER_DAY:
		return flt(rate) / flt(daily_hours) if flt(daily_hours) > 0 else 0.0
	if rate_basis == "بالساعة":
		return flt(rate)
	if rate_basis == "بالشهر":
		from card.settings import standard_month_hours

		# #50: a per-month rate is never priced as zero or with a guess when the setting is missing
		month_hours = standard_month_hours(throw=flt(rate) > 0)
		return flt(rate) / month_hours if month_hours > 0 else 0.0
	return 0.0


def series_labels():
	return {
		"supplier": _("Rental cost from suppliers"),
		"customer": _("Operating value for customers"),
		"internal": _("Internal operating value (owned or managed equipment)"),
	}


def internal_rate_of(equipment):
	"""(rate, per_day) of an equipment row. ``internal_rate`` with its basis wins; an equipment that only has
	the older ``internal_hourly_rate`` is valued per hour with it. (0, False) when neither is set."""
	if not equipment:
		return 0.0, False
	rate = flt(equipment.get("internal_rate"))
	if rate > 0:
		return rate, equipment.get("internal_rate_basis") == PER_DAY
	hourly = flt(equipment.get("internal_hourly_rate"))
	if hourly > 0:
		return hourly, False
	return 0.0, False


def card_value(card, equipment=None, with_internal=True):
	"""Dashboard values of one card. ``equipment`` is its Card Equipment row (internal rate fields) or None.

	Returns {"supplier", "customer", "internal": amounts, "missing_rate": bool, "hours": float}. ``internal``
	is None and ``missing_rate`` False when ``with_internal`` is False (the user cannot read the rate)."""
	direction = card.get("card_direction") or derive_direction(card.get("ownership"))
	hours = flt(card.get("total_working_hours"))
	value = {
		"supplier": flt(card.get("net_amount"), 2) if direction in SUPPLIER_BILLING_DIRECTIONS else 0.0,
		"customer": flt(card.get("customer_net_amount"), 2)
		if direction in CUSTOMER_BILLING_DIRECTIONS
		else 0.0,
		"internal": None,
		"missing_rate": False,
		"hours": hours,
	}
	if not with_internal:
		return value
	value["internal"] = 0.0
	rate, per_day = (
		internal_rate_of(equipment) if card.get("ownership") in INTERNAL_OWNERSHIPS else (0.0, False)
	)
	if rate > 0:
		# FR-118: a billable stop reason bills like operating time, as on the supplier and customer
		# amounts: per hour its stopped hours count, per day the days billed only by it count
		if per_day:
			quantity = flt(card.get("working_days")) + flt(card.get("billable_stopped_days"))
		else:
			quantity = hours + flt(card.get("billable_stopped_hours"))
		value["internal"] = flt(quantity * rate, 2)
	elif direction not in SUPPLIER_BILLING_DIRECTIONS and direction not in CUSTOMER_BILLING_DIRECTIONS:
		# internal operation without a rate: no amount to show, but the card and its hours still count
		value["missing_rate"] = True
	return value


def can_read_internal_rate(user=None):
	"""True when the user may read Card Equipment and its internal rate fields (level 2)."""
	if not frappe.has_permission(EQUIPMENT, "read", user=user):
		return False
	permitted = set(get_permitted_fields(EQUIPMENT, user=user))
	return all(field in permitted for field in RATE_FIELDS)


def get_card_values(from_date, to_date, company=None, include_drafts=False):
	"""Cards whose month starts between the two dates, with their dashboard values, as the session user may
	read them. Raises PermissionError when the user cannot read monthly cards."""
	frappe.has_permission(CARD, "read", throw=True)
	filters = [
		[CARD, "docstatus", "in", [0, 1] if include_drafts else [1]],
		[CARD, "from_date", ">=", getdate(from_date)],
		[CARD, "from_date", "<=", getdate(to_date)],
	]
	if company:
		filters.append([CARD, "company", "=", company])
	cards = frappe.get_list(
		CARD, fields=list(CARD_FIELDS), filters=filters, order_by="from_date asc", limit=0
	)

	with_internal = can_read_internal_rate()
	equipment = {}
	names = sorted({c.equipment for c in cards if c.equipment and c.ownership in INTERNAL_OWNERSHIPS})
	if with_internal and names:
		equipment = {
			row.name: row
			for row in frappe.get_list(
				EQUIPMENT, fields=["name", *RATE_FIELDS], filters={"name": ["in", names]}, limit=0
			)
		}
	for card in cards:
		card.update(card_value(card, equipment.get(card.equipment), with_internal))
		if card.missing_rate and card.equipment and card.equipment not in equipment:
			# the user cannot read this equipment (User Permissions): its rate is unknown, not missing
			card.missing_rate = False
	return cards, with_internal


def totals(cards):
	out = {key: 0.0 for key in SERIES}
	out.update(missing_rate_cards=0, missing_rate_hours=0.0)
	for card in cards:
		for key in SERIES:
			out[key] = flt(out[key] + flt(card.get(key)), 2)
		if card.get("missing_rate"):
			out["missing_rate_cards"] += 1
			out["missing_rate_hours"] = flt(out["missing_rate_hours"] + flt(card.get("hours")), 2)
	return out


def bucket_by_period(cards, from_date, to_date, timegrain="Monthly"):
	"""(labels, {series: [values]}) per period of ``timegrain`` from ``from_date`` to ``to_date``."""
	ends = [getdate(d) for d in get_dates_from_timegrain(from_date, to_date, timegrain)]
	values = {key: [0.0] * len(ends) for key in SERIES}
	for card in cards:
		day = getdate(card.from_date)
		index = next((i for i, end in enumerate(ends) if day <= end), None)
		if index is None:
			continue
		for key in SERIES:
			values[key][index] = flt(values[key][index] + flt(card.get(key)), 2)
	return [get_period(end, timegrain) for end in ends], values


def _filters(filters):
	filters = frappe.parse_json(filters) if filters else {}
	return filters if isinstance(filters, dict) else {}


def _last_month():
	start = get_first_day(add_months(nowdate(), -1))
	return start, get_last_day(start)


def _last_month_totals(filters):
	filters = _filters(filters)
	start, end = _last_month()
	include_drafts = cint(filters.get("include_drafts"))
	cards, with_internal = get_card_values(
		start, end, company=filters.get("company"), include_drafts=include_drafts
	)
	return totals(cards), with_internal, _route(start, end, include_drafts, filters.get("company"))


def _route(start, end, include_drafts=False, company=None):
	"""The card list behind a number card: the same month, docstatus and company as its total."""
	options = {
		"docstatus": ["in", [0, 1]] if include_drafts else 1,
		"from_date": ["between", [str(start), str(end)]],
	}
	if company:
		options["company"] = company
	return {"route": ["List", CARD], "route_options": options}


# Number Cards (type Custom). Frappe's number card widget calls its method with frappe.xcall: POST up to
# Frappe 16.62, QUERY from 16.63 (Frappe accepts QUERY only on a method that allows GET). These reads have no
# side effects, so they accept GET and POST: the cards load on both. They read nothing they do not return and
# write nothing.


def _money_visible():
	"""FR-162 on the dashboard: True when the user may see money values (money read on monthly cards).
	A user without it gets no figure and no card is read for that user: the Number Card shows its own
	"N/A" text (no error dialog), and the monthly values chart shows no series."""
	return can_view_money()


@frappe.whitelist(methods=["GET", "POST"])
def supplier_cost_last_month(filters: str | dict | list | None = None) -> dict:
	frappe.has_permission(CARD, "read", throw=True)
	if not _money_visible():
		return {"value": None, "fieldtype": "Currency"}
	result, _w, route = _last_month_totals(filters)
	return {"value": result["supplier"], "fieldtype": "Currency", **route}


@frappe.whitelist(methods=["GET", "POST"])
def customer_value_last_month(filters: str | dict | list | None = None) -> dict:
	frappe.has_permission(CARD, "read", throw=True)
	if not _money_visible():
		return {"value": None, "fieldtype": "Currency"}
	result, _w, route = _last_month_totals(filters)
	return {"value": result["customer"], "fieldtype": "Currency", **route}


@frappe.whitelist(methods=["GET", "POST"])
def internal_value_last_month(filters: str | dict | list | None = None) -> dict:
	frappe.has_permission(CARD, "read", throw=True)
	if not _money_visible():
		return {"value": None, "fieldtype": "Currency"}
	result, with_internal, route = _last_month_totals(filters)
	return {
		"value": result["internal"] if with_internal else None,
		"fieldtype": "Currency",
		**route,
	}


@frappe.whitelist(methods=["GET", "POST"])
def cards_without_internal_rate_last_month(filters: str | dict | list | None = None) -> dict:
	result, with_internal, route = _last_month_totals(filters)
	return {
		"value": result["missing_rate_cards"] if with_internal else None,
		"fieldtype": "Int",
		**route,
	}


@frappe.whitelist(methods=["GET", "POST"])
def hours_without_internal_rate_last_month(filters: str | dict | list | None = None) -> dict:
	result, with_internal, route = _last_month_totals(filters)
	return {
		"value": result["missing_rate_hours"] if with_internal else None,
		"fieldtype": "Float",
		**route,
	}


@frappe.whitelist(methods=["GET", "POST"])
def loads_last_month(filters: str | dict | list | None = None) -> dict:
	"""FR-166: the loads of last month on the submitted per-m³ cards, company-scoped like the other monthly values.
	total_loads is permlevel 0 (a count, not money), so every user who can read the card sees the number.
	Permission-checked read; drafts are not counted."""
	frappe.has_permission(CARD, "read", throw=True)
	filters = _filters(filters)
	start, end = _last_month()
	conditions = [
		[CARD, "docstatus", "=", 1],
		[CARD, "customer_rate_type", "=", PER_VOLUME_M3],
		[CARD, "from_date", ">=", start],
		[CARD, "from_date", "<=", end],
	]
	if filters.get("company"):
		conditions.append([CARD, "company", "=", filters.get("company")])
	# one aggregate row (SUM through the dict field syntax, permission-checked by get_list), not one row per card
	totals = frappe.get_list(
		CARD,
		fields=[{"SUM": "total_loads", "as": "loads"}],
		filters=conditions,
		limit=0,
	)
	total = totals[0] if totals else frappe._dict()
	route = _route(start, end, False, filters.get("company"))
	route["route_options"]["customer_rate_type"] = PER_VOLUME_M3
	return {"value": cint(total.get("loads")), "fieldtype": "Int", **route}


def chart_data(chart, filters=None, from_date=None, to_date=None, timespan=None, time_interval=None):
	"""Labels and one dataset per series for the monthly card values chart."""
	frappe.has_permission(CARD, "read", throw=True)
	if not _money_visible():
		return {"labels": [], "datasets": []}
	filters = _filters(filters)
	timegrain = time_interval or chart.get("time_interval") or "Monthly"
	timespan = timespan or chart.get("timespan") or "Last Year"
	if timespan == "Select Date Range":
		from_date = from_date or chart.get("from_date")
		to_date = to_date or chart.get("to_date")
	to_date = getdate(to_date or nowdate())
	if not from_date:
		from_date = get_from_date_from_timespan(to_date, timespan)
	from_date = get_period_beginning(getdate(from_date), timegrain)

	cards, with_internal = get_card_values(
		from_date, to_date, company=filters.get("company"), include_drafts=cint(filters.get("include_drafts"))
	)
	labels, values = bucket_by_period(cards, from_date, to_date, timegrain)
	names = series_labels()
	series = SERIES if with_internal else ("supplier", "customer")
	return {
		"labels": labels,
		"datasets": [{"name": names[key], "values": values[key]} for key in series],
	}
