# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Arithmetic of the printed statements: rounding, VAT, running balance, aging and the stamp placement.

Standard library only: no database and no translation, so every rule here is tested without a site.
The statement reads its amounts from the cards and from the official ledger; nothing here posts."""

import hashlib
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

# upper day limit of each aging bucket; the last bucket is open ("over 90 days")
AGING_LIMITS = (30, 60, 90)
BUCKETS = len(AGING_LIMITS) + 1


def money(value) -> float:
	"""Two decimals, halves rounded away from zero (41,484.375 -> 41,484.38)."""
	return float(Decimal(str(value or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def vat_amount(net, rate) -> float:
	"""VAT of a net amount at ``rate`` percent. The rate comes from the tax template, never from here."""
	return money(Decimal(str(net or 0)) * Decimal(str(rate or 0)) / Decimal(100))


def running_balance(opening, movements):
	"""Add ``balance`` to each movement (dicts with ``debit`` and ``credit``), in the given order.

	Returns ``(rows, totals)``; totals has opening, debit, credit and closing. A debit raises what the
	customer owes, a credit lowers it; the balance may go below zero (a payment before its invoice)."""
	balance = Decimal(str(opening or 0))
	debit_total = Decimal(0)
	credit_total = Decimal(0)
	rows = []
	for movement in movements:
		debit = Decimal(str(movement.get("debit") or 0))
		credit = Decimal(str(movement.get("credit") or 0))
		balance += debit - credit
		debit_total += debit
		credit_total += credit
		rows.append(dict(movement, debit=money(debit), credit=money(credit), balance=money(balance)))
	totals = {
		"opening": money(opening),
		"debit": money(debit_total),
		"credit": money(credit_total),
		"closing": money(balance),
	}
	return rows, totals


def bucket_index(age_days) -> int:
	"""0 for 0-30 days, 1 for 31-60, 2 for 61-90, 3 for more. An age before its base date counts as 0."""
	for index, limit in enumerate(AGING_LIMITS):
		if age_days <= limit:
			return index
	return len(AGING_LIMITS)


def aging_rows(items, as_of: date):
	"""One aging row per open item.

	``items``: dicts with ``amount`` (open amount; a credit is negative) and ``base_date`` (the end of
	the service period when known, else the posting date). Returns ``(rows, total)``: each row keeps
	its item's keys and gets ``buckets`` (a list of four amounts) and ``total``."""
	rows = []
	sums = [Decimal(0)] * BUCKETS
	for item in items:
		amount = Decimal(str(item.get("amount") or 0))
		if not amount:
			continue
		index = bucket_index((as_of - item["base_date"]).days)
		buckets = [0.0] * BUCKETS
		buckets[index] = money(amount)
		sums[index] += amount
		rows.append(dict(item, buckets=buckets, total=money(amount)))
	total = {"buckets": [money(s) for s in sums], "total": money(sum(sums, Decimal(0)))}
	return rows, total


# The stamp: where its centre sits in the signature area, per print language. ``left`` is a share of the
# area's width from the left edge; ``lift`` is how far its lower edge sits above the signature line (mm);
# ``angle`` is in degrees. Arabic: over the first signature line (the right one in a right-to-left page).
# English: between the first and the second line.
STAMP_BASE = {
	"ar": {"left": 86.0, "lift": -1.0, "angle": -17.0},
	"en": {"left": 33.5, "lift": -1.0, "angle": 23.0},
}
# the variation around the base, and the limits no placement leaves
STAMP_VARIATION = {"left": 2.0, "lift": 1.0, "angle": 3.0}
STAMP_LIMITS = {"left": (12.0, 88.0), "lift": (-2.0, 3.0)}


def stamp_placement(key: str, lang: str) -> dict:
	"""Where the stamp sits for this statement and language: the same every time for the same pair,
	different between statements and between the two languages, and always inside the signature area
	(``STAMP_LIMITS``), so it never reaches a text, a label or a number."""
	base = STAMP_BASE["ar" if (lang or "").startswith("ar") else "en"]
	digest = hashlib.sha256(f"{key}|{lang}".encode()).digest()

	def vary(name, index):
		# a value from -1 to 1 from one byte of the digest
		step = digest[index] / 127.5 - 1
		value = base[name] + step * STAMP_VARIATION[name]
		low, high = STAMP_LIMITS.get(name, (value, value))
		return round(min(max(value, low), high), 2)

	return {"left": vary("left", 0), "lift": vary("lift", 1), "angle": vary("angle", 2)}
