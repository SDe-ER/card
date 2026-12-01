# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Arithmetic of the printed statements (FR-206): rounding, VAT, running balance, aging and the stamp
placement. The figures are those of the owner-approved reference statement."""

from datetime import date

from frappe.tests import UnitTestCase

from card.statement_math import (
	STAMP_BASE,
	STAMP_LIMITS,
	aging_rows,
	bucket_index,
	money,
	running_balance,
	stamp_placement,
	vat_amount,
)

CARDS = (65812.50, 17500, 66562.50, 12250, 62187.50, 2500, 47250, 2500)


class TestStatementMath(UnitTestCase):
	def test_money_rounds_halves_away_from_zero(self):
		self.assertEqual(money(41484.375), 41484.38)
		self.assertEqual(money(0.125), 0.13)
		self.assertEqual(money(-0.125), -0.13)
		self.assertEqual(money(None), 0.0)

	def test_vat_of_the_reference_cards(self):
		subtotal = money(sum(CARDS))
		self.assertEqual(subtotal, 276562.50)
		self.assertEqual(vat_amount(subtotal, 15), 41484.38)
		self.assertEqual(money(subtotal + vat_amount(subtotal, 15)), 318046.88)
		# the rate is an argument: nothing here knows 15
		self.assertEqual(vat_amount(1000, 5), 50.0)
		self.assertEqual(vat_amount(1000, 0), 0.0)

	def test_running_balance_of_the_reference_movements(self):
		rows, totals = running_balance(
			0,
			[
				{"doc": "receipt", "credit": 57000},
				{"doc": "invoice", "debit": 65550},
				{"doc": "dues", "debit": 318046.88},
			],
		)
		# a payment before its invoice takes the balance below zero
		self.assertEqual([r["balance"] for r in rows], [-57000.0, 8550.0, 326596.88])
		self.assertEqual(
			totals, {"opening": 0.0, "debit": 383596.88, "credit": 57000.0, "closing": 326596.88}
		)
		self.assertEqual(rows[0]["doc"], "receipt")

	def test_running_balance_starts_from_the_opening_balance(self):
		rows, totals = running_balance(1000.10, [{"debit": 0.2}, {"credit": 0.3}])
		self.assertEqual([r["balance"] for r in rows], [1000.30, 1000.0])
		self.assertEqual(totals["closing"], 1000.0)
		self.assertEqual(running_balance(5, [])[1]["closing"], 5.0)

	def test_bucket_limits(self):
		for age, index in ((-3, 0), (0, 0), (30, 0), (31, 1), (60, 1), (61, 2), (90, 2), (91, 3), (400, 3)):
			self.assertEqual(bucket_index(age), index, age)

	def test_aging_of_the_reference_statement(self):
		rows, total = aging_rows(
			[
				# the invoice bills October: its age base is the end of the service period
				{"document": "ACC-SINV-2026-00028", "amount": 8550, "base_date": date(2026, 10, 31)},
				{"document": "November", "amount": 318046.88, "base_date": date(2026, 11, 30)},
				{"document": "settled", "amount": 0, "base_date": date(2026, 1, 1)},
			],
			date(2026, 12, 1),
		)
		self.assertEqual(len(rows), 2)  # a settled document has no line
		self.assertEqual(rows[0]["buckets"], [0.0, 8550.0, 0.0, 0.0])
		self.assertEqual(rows[1]["buckets"], [318046.88, 0.0, 0.0, 0.0])
		self.assertEqual(total, {"buckets": [318046.88, 8550.0, 0.0, 0.0], "total": 326596.88})

	def test_stamp_placement_is_stable_and_differs_by_language(self):
		arabic = stamp_placement("CST-2026-11-0001", "ar")
		english = stamp_placement("CST-2026-11-0001", "en")
		self.assertEqual(arabic, stamp_placement("CST-2026-11-0001", "ar"))
		self.assertNotEqual(arabic, english)
		# Arabic: over the first line (the right one), turned to the left; English: between the first
		# two lines, turned to the right
		self.assertGreater(arabic["left"], 80)
		self.assertLess(arabic["angle"], 0)
		self.assertLess(english["left"], 40)
		self.assertGreater(english["angle"], 0)

	def test_stamp_never_leaves_the_signature_area(self):
		seen = set()
		for number in range(300):
			for lang in ("ar", "en"):
				place = stamp_placement(f"CST-2026-11-{number:04d}", lang)
				seen.add((lang, place["left"], place["angle"]))
				for name, (low, high) in STAMP_LIMITS.items():
					self.assertGreaterEqual(place[name], low)
					self.assertLessEqual(place[name], high)
				self.assertLessEqual(abs(place["angle"] - STAMP_BASE[lang]["angle"]), 3)
		# the placement varies from one statement to the next
		self.assertGreater(len(seen), 300)
