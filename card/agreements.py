# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""FR-141 (#41, closure plan WP-M1, C-16 / O-08): dated rate agreements. FR-206: an agreement that carries a customer
rate type sets the customer terms of the monthly cards of its period (``customer_terms_agreement``); ``resolve()``
itself is still not wired.

A Card Rate Agreement (submittable) gives, for one company, the rates per basis (hour, day, month, quantity unit)
and the paying party per cost category of one equipment, or of every equipment of one equipment type, with a
supplier and/or a customer, optionally for one project and one work zone, between ``valid_from`` and ``valid_to``
(empty = open-ended). A changed rate is a new agreement (cancel and amend, or a new one from a new date): a
submitted agreement is never edited.

``resolve()`` is the one lookup. Nothing calls it yet: monthly cards, posting and transport keep the equipment
rates until the opt-in wiring (WP-M2..M4) is merged and enabled per company. It never picks between several
matches: more than one active agreement is an error the user resolves (#41 "no automatic billing when several
match").

The agreement key (``agreement_key``) is company, equipment, equipment type, supplier, customer, project and work
zone; an agreement for one equipment always carries that equipment's type, and the zone is compared stripped and
case-folded. Two submitted agreements with the same key and overlapping dates are refused. Agreements with
different keys may overlap (for example one for an equipment type and one for a single equipment of that type);
there is no precedence between them: ``resolve()`` refuses the date on which both match, so the user ends one.

Contract for the callers (WP-M2..M4):

- the party is required: the card or posting passes the side it bills, ``("Supplier", name)`` or
  ``("Customer", name)``; a plain name matches either side;
- ``project`` and ``zone`` are passed as the card has them; ``None`` matches only agreements without a project
  (zone); a value matches agreements for that value and agreements without one;
- a rate of 0 (or empty) on the returned agreement means "no rate for that basis on this agreement", never a free
  service: the caller refuses or falls back as its own opt-in rule says;
- the work zone is free text (Data); WP-M5 must keep it a Data field compared the same way (``normalise_zone``)."""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from card.card_value import PER_DAY, PER_VOLUME_M3
from card.constants import CUSTOMER_BILLING_DIRECTIONS, allowed_directions

DOCTYPE = "Card Rate Agreement"
RESPONSIBILITY_TABLE = "responsibilities"
KEY_FIELDS = ("company", "equipment", "equipment_type", "supplier", "customer", "project", "zone")
RATE_FIELDS = ("hourly_rate", "daily_rate", "monthly_rate", "quantity_rate")
PARTY_TYPES = ("Supplier", "Customer")
PAYER_FIELD = {"Customer": "customer", "Supplier": "supplier", "Other party": "other_party"}
# FR-206: the agreement rate a monthly card bills its customer with, per customer rate type (the stored Select
# values of Card Equipment.customer_rate_type)
CUSTOMER_RATE_FIELD = {
	"بالساعة": "hourly_rate",
	PER_DAY: "daily_rate",
	"بالشهر": "monthly_rate",
	PER_VOLUME_M3: "quantity_rate",
}


class AmbiguousAgreementError(frappe.ValidationError):
	"""More than one active agreement matches: the caller must not choose one."""


class OverlappingAgreementError(frappe.ValidationError):
	"""A submitted agreement with the same key already covers part of the period."""


class MixedAgreementError(frappe.ValidationError):
	"""The billed days of one monthly card fall under different customer terms: the card must be split."""


def _value(value):
	return (value or "").strip() if isinstance(value, str) else (value or "")


def normalise_zone(zone):
	"""A work zone as compared everywhere (resolve, overlap key): stripped and case-folded; empty = no zone."""
	return _value(zone).casefold()


def agreement_key(doc):
	"""The tuple that two agreements must not share over overlapping dates (empty values compare equal)."""
	return tuple(
		normalise_zone(doc.get(field)) if field == "zone" else _value(doc.get(field)) for field in KEY_FIELDS
	)


def _overlaps(from_a, to_a, from_b, to_b):
	"""Two closed date ranges overlap; an empty end is open-ended."""
	from_a, from_b = getdate(from_a), getdate(from_b)
	to_a = getdate(to_a) if to_a else None
	to_b = getdate(to_b) if to_b else None
	return (to_b is None or from_a <= to_b) and (to_a is None or from_b <= to_a)


def _normalise_party(party):
	"""(party_type, name) from a (type, name) pair, a {"party_type", "party"} dict or a plain name (type None:
	matched against the supplier and the customer). The party is required."""
	if isinstance(party, dict):
		party_type, name = party.get("party_type"), party.get("party")
	elif isinstance(party, list | tuple):
		if len(party) != 2:
			frappe.throw(_("Card rate agreement: a party is given as (party type, party)."))
		party_type, name = party
	else:
		party_type, name = None, party
	if party_type and party_type not in PARTY_TYPES:
		frappe.throw(_("Card rate agreement: party type {0} is not Supplier or Customer.").format(party_type))
	if not name:
		frappe.throw(
			_("Card rate agreement: company, equipment, party and date are required to find an agreement.")
		)
	return party_type, name


def _not_set(column):
	return column.isnull() | (column == "")


def _value_or_not_set(column, value):
	"""The rows for ``value`` and the rows without one; only the rows without one when ``value`` is empty."""
	return (_not_set(column) | (column == value)) if value else _not_set(column)


def resolve(company, equipment, party, date, project=None, zone=None):
	"""The one submitted Card Rate Agreement in force for ``equipment`` of ``company`` on ``date``, or None.

	An agreement matches when it is submitted, of ``company``, in force on ``date`` (``valid_from`` <= date <=
	``valid_to``, empty end = open), for ``equipment`` itself or (no equipment on the agreement) for its equipment
	type, for ``party`` (required: a Supplier/Customer pair matches that side, a plain name either side), for
	``project`` or for no project, and for ``zone`` or for no zone (``project=None`` / ``zone=None``: agreements
	without a project / zone only). Every filter runs in SQL.

	Returns None when nothing matches, the agreement document when exactly one matches, and raises
	``AmbiguousAgreementError`` naming every match when more than one does: the caller never picks one.
	Raises ValidationError when the equipment does not exist or belongs to another company.

	A server-side helper, not a whitelisted method: it reads agreements without a permission check, so a caller
	checks the permission of its own document (the card, the posting) before using the result."""
	if not company or not equipment or not date:
		frappe.throw(
			_("Card rate agreement: company, equipment, party and date are required to find an agreement.")
		)
	party_type, party_name = _normalise_party(party)
	date = getdate(date)
	equipment_row = frappe.db.get_value(
		"Card Equipment", equipment, ["company", "equipment_type"], as_dict=True
	)
	if not equipment_row:
		frappe.throw(_("Card rate agreement: equipment {0} does not exist.").format(equipment))
	if equipment_row.company != company:
		frappe.throw(
			_("Card rate agreement: equipment {0} does not belong to company {1}.").format(equipment, company)
		)
	zone = normalise_zone(zone)
	agreement = frappe.qb.DocType(DOCTYPE)
	for_equipment = agreement.equipment == equipment
	if equipment_row.equipment_type:
		for_equipment = for_equipment | (
			_not_set(agreement.equipment) & (agreement.equipment_type == equipment_row.equipment_type)
		)
	if party_type == "Supplier":
		for_party = agreement.supplier == party_name
	elif party_type == "Customer":
		for_party = agreement.customer == party_name
	else:
		for_party = (agreement.supplier == party_name) | (agreement.customer == party_name)
	query = (
		frappe.qb.from_(agreement)
		.select(agreement.name, agreement.zone)
		.where(agreement.docstatus == 1)
		.where(agreement.company == company)
		.where(agreement.valid_from <= date)
		.where(agreement.valid_to.isnull() | (agreement.valid_to >= date))
		.where(for_equipment)
		.where(for_party)
		.where(_value_or_not_set(agreement.project, project))
		.where(_value_or_not_set(agreement.zone, zone))
		.orderby(agreement.valid_from, order=frappe.qb.desc)
		.orderby(agreement.name)
	)
	# the SQL zone comparison follows the column collation; the exact rule is normalise_zone
	matches = [row.name for row in query.run(as_dict=True) if normalise_zone(row.zone) in ("", zone)]
	if not matches:
		return None
	if len(matches) > 1:
		frappe.throw(
			_(
				"Card rate agreement: {0} active agreements match equipment {1} on {2}: {3}. "
				"End or cancel all but one; Card does not choose between them."
			).format(len(matches), equipment, frappe.format(date, "Date"), ", ".join(matches)),
			AmbiguousAgreementError,
		)
	return frappe.get_doc(DOCTYPE, matches[0])


# ---------- controller rules (called by CardRateAgreement) ----------
def validate_agreement(doc):
	_check_dates(doc)
	_check_scope(doc)
	_check_rates(doc)
	_check_card_terms(doc)
	_check_responsibilities(doc)
	if doc.docstatus < 2:
		check_overlap(doc)
		check_card_terms_overlap(doc)


def _check_dates(doc):
	if doc.valid_to and getdate(doc.valid_to) < getdate(doc.valid_from):
		frappe.throw(_("Card rate agreement: the end date is before the start date."))


def _check_scope(doc):
	if not doc.equipment and not doc.equipment_type:
		frappe.throw(_("Card rate agreement: choose an equipment or an equipment type."))
	if not doc.supplier and not doc.customer:
		frappe.throw(_("Card rate agreement: choose a supplier, a customer or both."))
	if doc.equipment:
		row = frappe.db.get_value(
			"Card Equipment", doc.equipment, ["company", "equipment_type"], as_dict=True
		)
		if not row:
			frappe.throw(_("Card rate agreement: equipment {0} does not exist.").format(doc.equipment))
		if row.company != doc.company:
			frappe.throw(
				_("Card rate agreement: equipment {0} belongs to another company.").format(doc.equipment),
				frappe.ValidationError,
			)
		if doc.equipment_type and doc.equipment_type != row.equipment_type:
			frappe.throw(
				_("Card rate agreement: equipment {0} is not of equipment type {1}.").format(
					doc.equipment, doc.equipment_type
				)
			)
		doc.equipment_type = row.equipment_type  # one key for one equipment (overlap check)
	if doc.project:
		project_company = frappe.db.get_value("Project", doc.project, "company")
		if project_company != doc.company:
			frappe.throw(
				_("Card rate agreement: project {0} belongs to another company.").format(doc.project),
				frappe.ValidationError,
			)
	if doc.get("amended_from"):
		original_company = frappe.db.get_value(DOCTYPE, doc.amended_from, "company")
		if original_company != doc.company:
			frappe.throw(
				_("Card rate agreement: an amendment keeps the company of agreement {0}.").format(
					doc.amended_from
				),
				frappe.ValidationError,
			)
	if doc.zone:
		doc.zone = doc.zone.strip()


def _check_rates(doc):
	# O-17: rates are in the company currency (no conversion); the field is fetched and read only
	doc.currency = frappe.get_cached_value("Company", doc.company, "default_currency") or doc.currency
	for field in RATE_FIELDS:
		if flt(doc.get(field)) < 0:
			frappe.throw(_("Card rate agreement: a rate cannot be negative."))
	if flt(doc.quantity_rate) > 0 and not doc.quantity_uom:
		frappe.throw(_("Card rate agreement: a rate per quantity needs its unit."))
	if not any(flt(doc.get(field)) > 0 for field in RATE_FIELDS) and not doc.get(RESPONSIBILITY_TABLE):
		frappe.throw(_("Card rate agreement: enter at least one rate or one cost responsibility row."))


def _check_card_terms(doc):
	"""FR-206: an agreement with a customer rate type carries the customer terms of the monthly cards of its
	period. Without one the agreement is as before (FR-141) and no card reads it."""
	if flt(doc.get("night_rate")) < 0 or flt(doc.get("load_volume_m3")) < 0:
		frappe.throw(_("Card rate agreement: a rate cannot be negative."))
	rate_type = doc.get("customer_rate_type")
	if not rate_type:
		return
	if not doc.customer:
		frappe.throw(_("Card rate agreement: a customer rate type needs the customer."))
	if rate_type not in CUSTOMER_RATE_FIELD:
		frappe.throw(_("Card rate agreement: customer rate type {0} is not known.").format(rate_type))
	rate_field = CUSTOMER_RATE_FIELD[rate_type]
	if flt(doc.get(rate_field)) <= 0:
		frappe.throw(
			_("Card rate agreement: customer rate type {0} needs {1}.").format(
				_(rate_type), _(doc.meta.get_label(rate_field))
			)
		)
	if rate_type == PER_VOLUME_M3 and flt(doc.get("load_volume_m3")) <= 0:
		frappe.throw(_("Load volume (m³) is required for the per-m³ customer rate"))
	direction = doc.get("card_direction")
	if not direction:
		return
	if direction not in CUSTOMER_BILLING_DIRECTIONS:
		frappe.throw(
			_("Card rate agreement: card direction {0} does not bill a customer.").format(_(direction))
		)
	if doc.equipment:
		ownership = frappe.db.get_value("Card Equipment", doc.equipment, "ownership")
		if direction not in allowed_directions(ownership):
			frappe.throw(
				_(
					"Equipment {0}: direction {1} is not valid for ownership {2}. Fix the equipment first."
				).format(doc.equipment, direction, ownership)
			)


def _check_responsibilities(doc):
	from card.company_scope import check_child_companies

	rows = doc.get(RESPONSIBILITY_TABLE) or []
	if not rows:
		return
	check_child_companies(doc, RESPONSIBILITY_TABLE, "equipment")
	totals, seen = {}, set()
	for row in rows:
		if flt(row.split_percent) <= 0 or flt(row.split_percent) > 100:
			frappe.throw(
				_("Card rate agreement: row {0}: the share must be more than 0% and at most 100%.").format(
					row.idx
				)
			)
		payer_field = PAYER_FIELD.get(row.paid_by)
		for field in PAYER_FIELD.values():
			if field != payer_field and row.get(field):
				row.set(field, None)  # only the party of the chosen payer is kept
		if payer_field and not _value(row.get(payer_field)):
			frappe.throw(
				_("Card rate agreement: row {0}: name the paying party ({1}).").format(
					row.idx, _(row.paid_by)
				)
			)
		if row.equipment:
			if doc.equipment:
				frappe.throw(
					_(
						"Card rate agreement: row {0}: leave the equipment empty; the agreement is already for equipment {1} only."
					).format(row.idx, doc.equipment)
				)
			if (
				not doc.equipment
				and frappe.db.get_value("Card Equipment", row.equipment, "equipment_type")
				!= doc.equipment_type
			):
				frappe.throw(
					_("Card rate agreement: row {0}: equipment {1} is not of equipment type {2}.").format(
						row.idx, row.equipment, doc.equipment_type
					)
				)
		payer = (row.paid_by, _value(row.get(payer_field)) if payer_field else "")
		marker = (row.cost_category, row.equipment or "", payer)
		if marker in seen:
			frappe.throw(
				_("Card rate agreement: row {0}: the same payer is entered twice for {1}.").format(
					row.idx, _(row.cost_category)
				)
			)
		seen.add(marker)
		group = (row.cost_category, row.equipment or "")
		totals[group] = totals.get(group, 0) + flt(row.split_percent)
	for (category, equipment), total in totals.items():
		if abs(total - 100) > 0.001:
			frappe.throw(
				_("Card rate agreement: the shares for {0}{1} add up to {2}%, not 100%.").format(
					_(category), f" ({equipment})" if equipment else "", flt(total, 3)
				)
			)


def check_overlap(doc):
	"""Refuse a draft or a submit whose key and dates overlap a submitted agreement.

	At submit the company row is locked (SELECT ... FOR UPDATE, no write), so the submits of one company are
	queued, and the clashing agreements are read with a locking read, which returns the latest committed rows and
	not the request's REPEATABLE READ snapshot: the second of two concurrent submits sees the first one."""
	locking = doc.docstatus == 1
	if locking:
		frappe.db.get_value("Company", doc.company, "name", for_update=True)
	key = agreement_key(doc)
	agreement = frappe.qb.DocType(DOCTYPE)
	query = (
		frappe.qb.from_(agreement)
		.select(agreement.name, agreement.valid_from, agreement.valid_to, *(agreement[f] for f in KEY_FIELDS))
		.where(agreement.docstatus == 1)
		.where(agreement.company == doc.company)
		.where(agreement.name != (doc.name or ""))
		.where(agreement.valid_to.isnull() | (agreement.valid_to >= doc.valid_from))
	)
	if doc.valid_to:
		query = query.where(agreement.valid_from <= doc.valid_to)
	for field in ("equipment", "equipment_type", "supplier", "customer", "project"):
		value = _value(doc.get(field))
		query = query.where(agreement[field] == value if value else _not_set(agreement[field]))
	if locking:
		query = query.for_update()
	for row in query.run(as_dict=True):
		if agreement_key(row) != key:
			continue  # the work zone differs
		if _overlaps(doc.valid_from, doc.valid_to, row.valid_from, row.valid_to):
			frappe.throw(
				_(
					"Card rate agreement: agreement {0} has the same equipment, parties, project and zone and is in force "
					"in this period. A changed rate is a new agreement from a later date: end or cancel {0} first."
				).format(row.name),
				OverlappingAgreementError,
			)


# ---------- FR-206: customer terms of a monthly card ----------
def _is_set(column):
	return column.isnotnull() & (column != "")


def check_card_terms_overlap(doc):
	"""FR-206: one equipment (or one equipment type) of a company has one set of customer terms at a time. Refuse a
	draft or a submit that carries a customer rate type while another submitted agreement with a customer rate type
	covers part of the period for the same equipment (or type), whatever its customer, project or zone. Called
	after ``check_overlap``, which holds the company lock of a submit."""
	if not doc.get("customer_rate_type"):
		return
	agreement = frappe.qb.DocType(DOCTYPE)
	query = (
		frappe.qb.from_(agreement)
		.select(agreement.name, agreement.valid_from, agreement.valid_to)
		.where(agreement.docstatus == 1)
		.where(agreement.company == doc.company)
		.where(agreement.name != (doc.name or ""))
		.where(_is_set(agreement.customer_rate_type))
		.where(agreement.valid_to.isnull() | (agreement.valid_to >= doc.valid_from))
	)
	if doc.valid_to:
		query = query.where(agreement.valid_from <= doc.valid_to)
	if doc.equipment:
		query = query.where(agreement.equipment == doc.equipment)
	else:
		query = query.where(_not_set(agreement.equipment) & (agreement.equipment_type == doc.equipment_type))
	if doc.docstatus == 1:
		query = query.for_update()
	for row in query.run(as_dict=True):
		if _overlaps(doc.valid_from, doc.valid_to, row.valid_from, row.valid_to):
			frappe.throw(
				_(
					"Card rate agreement: agreement {0} already sets the customer terms of this equipment in this "
					"period. End or cancel {0} first, or start this agreement after it ends."
				).format(row.name),
				OverlappingAgreementError,
			)


def customer_terms_agreement(company, equipment, dates, period_start, period_end, project=None):
	"""FR-206: the name of the submitted agreement that sets the customer terms of a monthly card, or None (the card
	then keeps the equipment's own terms).

	An agreement counts when it is submitted, of ``company``, carries a customer and a customer rate type, has no
	work zone (a card has none), is for ``project`` or for no project, and is for ``equipment`` itself or (no
	equipment on it) for its equipment type. On one date an agreement for the equipment wins over one for its type.

	``dates`` are the billed days of the card. Every one of them must fall under the same agreement, or all under
	none: a card whose days are split between two agreements, or between an agreement and none, raises
	``MixedAgreementError``. A card without billed days takes the one agreement in force during its period, and
	none when several are. A server-side helper: the caller checks the permission of its own card."""
	equipment_type = frappe.db.get_value("Card Equipment", equipment, "equipment_type")
	agreement = frappe.qb.DocType(DOCTYPE)
	for_equipment = agreement.equipment == equipment
	if equipment_type:
		for_equipment = for_equipment | (
			_not_set(agreement.equipment) & (agreement.equipment_type == equipment_type)
		)
	rows = (
		frappe.qb.from_(agreement)
		.select(agreement.name, agreement.equipment, agreement.valid_from, agreement.valid_to)
		.where(agreement.docstatus == 1)
		.where(agreement.company == company)
		.where(_is_set(agreement.customer))
		.where(_is_set(agreement.customer_rate_type))
		.where(_not_set(agreement.zone))
		.where(_value_or_not_set(agreement.project, project))
		.where(for_equipment)
		.where(agreement.valid_from <= getdate(period_end))
		.where(agreement.valid_to.isnull() | (agreement.valid_to >= getdate(period_start)))
		.orderby(agreement.valid_from)
		.orderby(agreement.name)
		.run(as_dict=True)
	)
	if not rows:
		return None
	own = [row for row in rows if row.equipment]
	candidates = own or rows

	def in_force(day):
		matches = [row for row in rows if _overlaps(day, day, row.valid_from, row.valid_to)]
		matches = [row for row in matches if row.equipment] or matches
		if len(matches) > 1:
			frappe.throw(
				_(
					"Card rate agreement: {0} active agreements match equipment {1} on {2}: {3}. "
					"End or cancel all but one; Card does not choose between them."
				).format(
					len(matches),
					equipment,
					frappe.format(getdate(day), "Date"),
					", ".join(row.name for row in matches),
				),
				AmbiguousAgreementError,
			)
		return matches[0].name if matches else None

	dates = sorted({getdate(day) for day in dates or []})
	if not dates:
		return candidates[0].name if len(candidates) == 1 else None
	found = {}
	for day in dates:
		found.setdefault(in_force(day), day)
	if len(found) > 1:
		frappe.throw(
			_(
				"The working days of this card fall under different customer terms ({0}). "
				"Split the card: keep on each card only the days of one agreement."
			).format(
				_(", ", context="Card").join(
					"{0}: {1}".format(frappe.format(day, "Date"), name or _("no rate agreement"))
					for name, day in found.items()
				)
			),
			MixedAgreementError,
			title=_("Split the card"),
		)
	return next(iter(found))


def customer_terms(name, night_shift=False):
	"""FR-206: the customer terms a monthly card copies from agreement ``name``: customer, rate type, the rate of
	that type (the night rate on a night-shift card when one is set), load volume and optional card direction."""
	doc = frappe.db.get_value(
		DOCTYPE,
		name,
		["customer", "customer_rate_type", "night_rate", "load_volume_m3", "card_direction", *RATE_FIELDS],
		as_dict=True,
	)
	rate = flt(doc.get(CUSTOMER_RATE_FIELD.get(doc.customer_rate_type, "")))
	if night_shift and flt(doc.night_rate) > 0:
		rate = flt(doc.night_rate)
	return frappe._dict(
		customer=doc.customer,
		customer_rate_type=doc.customer_rate_type,
		customer_rate=rate,
		load_volume_m3=flt(doc.load_volume_m3),
		card_direction=doc.card_direction,
	)


def validate_end_date_change(doc):
	"""FR-206: the end date is the one value of a submitted agreement that can change, so an agreement that
	submitted cards use can be ended (it cannot be cancelled while they link it). The new period must not overlap
	another agreement and must still cover the billed days of the submitted cards that use this agreement."""
	_check_dates(doc)
	check_overlap(doc)
	check_card_terms_overlap(doc)
	if not doc.valid_to:
		return
	card = frappe.qb.DocType("Card Monthly Card")
	day = frappe.qb.DocType("Card Monthly Card Day")
	late = (
		frappe.qb.from_(day)
		.join(card)
		.on(card.name == day.parent)
		.select(card.name, day.operation_date)
		.where(card.rate_agreement == doc.name)
		.where(card.docstatus == 1)
		.where(day.operation_date > getdate(doc.valid_to))
		.where((day.working_hours > 0) | (day.loads_count > 0))
		.orderby(day.operation_date, order=frappe.qb.desc)
		.limit(1)
		.run(as_dict=True)
	)
	if late:
		frappe.throw(
			_(
				"Card rate agreement: submitted card {0} has working days up to {1} under this agreement. "
				"The end date cannot be earlier."
			).format(late[0].name, frappe.format(late[0].operation_date, "Date"))
		)


def release_draft_cards(doc):
	"""FR-206: a cancelled agreement prices no Draft card. Each Draft that names it is saved again without it, so
	it takes its terms from the agreement now in force or from the equipment (a card cannot keep a link to a
	cancelled document). The cards are saved with the permissions of the user who cancels."""
	for name in frappe.get_all(
		"Card Monthly Card", filters={"rate_agreement": doc.name, "docstatus": 0}, pluck="name"
	):
		card = frappe.get_doc("Card Monthly Card", name)
		card.rate_agreement = None
		card.save()
