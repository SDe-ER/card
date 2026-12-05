# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""FR-206: a Card Rate Agreement sets the customer terms of the monthly cards of its period.

Proven here: an agreement in force overrides the equipment; without one the card keeps the equipment's terms; a
second agreement for the same equipment and period is refused; a submitted card and a saved Draft are not re-priced
by a later equipment change; a per-m³ agreement bills loads x load volume x rate; a card whose billed days fall
under different terms is refused. All data is per-test and rolled back."""

import frappe
from frappe.utils import flt

from card.agreements import MixedAgreementError, OverlappingAgreementError
from card.card_value import PER_DAY, PER_VOLUME_M3
from card.constants import DIR_INTERNAL, DIR_RENTED_OUT, OWNED, SHIFT_NIGHT
from card.tests.test_customer import _CustomerCardsBase

DT = "Card Rate Agreement"
WORK = "عمل"


class TestRateAgreementTerms(_CustomerCardsBase):
	def setUp(self):
		super().setUp()
		self.other = self._customer("-B")
		if not frappe.db.exists("UOM", "Cubic Meter"):
			frappe.get_doc({"doctype": "UOM", "uom_name": "Cubic Meter"}).insert(ignore_permissions=True)

	# ---- builders ----
	def _agreement(self, eq, submit=True, **values):
		"""An agreement for September 1 to 12, 2026 with the other customer at 3,000 per day."""
		data = {
			"doctype": DT,
			"company": self.company,
			"equipment": eq.name,
			"customer": self.other,
			"valid_from": "2026-09-01",
			"valid_to": "2026-09-12",
			"customer_rate_type": PER_DAY,
			"daily_rate": 3000,
			**values,
		}
		doc = frappe.get_doc(data).insert(ignore_permissions=True)
		if submit:
			doc.submit()
		return doc

	def _volume_agreement(self, eq, **values):
		terms = {
			"customer_rate_type": PER_VOLUME_M3,
			"daily_rate": 0,
			"quantity_rate": 2,
			"quantity_uom": "Cubic Meter",
			"load_volume_m3": 16,
		}
		return self._agreement(eq, **{**terms, **values})

	def _day_card(self, eq, days, shift="نهاري", submit=False):
		"""days: {day of September 2026: day-row values}."""
		c = frappe.new_doc("Card Monthly Card")
		c.equipment = eq.name
		c.project = self.project
		c.shift = shift
		c.month = "09"
		c.year = 2026
		for day, values in days.items():
			row = {"operation_date": "2026-09-%02d" % day, "day_status": WORK, "working_hours": 10}
			row.update(values)
			c.append("days", row)
		c.insert(ignore_permissions=True)
		if submit:
			c.submit()
		c.reload()
		return c

	# ---- 1. the agreement overrides the equipment ----
	def test_agreement_overrides_the_equipment(self):
		eq = self._rented_out()  # the equipment: self.customer at 1,000 per day
		agreement = self._volume_agreement(eq)
		card = self._day_card(eq, {1: {"loads_count": 40}, 2: {"loads_count": 10}})
		self.assertEqual(card.rate_agreement, agreement.name)
		self.assertEqual(card.customer, self.other)
		self.assertEqual(card.customer_rate_type, PER_VOLUME_M3)
		self.assertEqual(flt(card.customer_rate), 2.0)
		self.assertEqual(card.card_direction, DIR_RENTED_OUT)
		# ---- 6. per m³: loads x load volume x rate (50 x 16 x 2)
		self.assertEqual(card.total_loads, 50)
		self.assertEqual(flt(card.total_volume_m3), 800.0)
		self.assertEqual(flt(card.customer_amount), 1600.0)
		self.assertEqual(flt(card.load_volume_used), 16.0)

	def test_night_card_uses_the_agreement_night_rate(self):
		eq = self._rented_out()
		self._volume_agreement(eq, night_rate=3)
		card = self._day_card(eq, {1: {"loads_count": 10}}, shift=SHIFT_NIGHT)
		self.assertEqual(flt(card.customer_rate), 3.0)
		self.assertEqual(flt(card.customer_amount), 480.0)  # 10 x 16 x 3

	def test_agreement_for_the_equipment_wins_over_its_type(self):
		eq = self._rented_out()
		self._agreement(eq, equipment=None, equipment_type=eq.equipment_type, daily_rate=5000)
		own = self._agreement(eq)
		card = self._day_card(eq, {1: {}})
		self.assertEqual(card.rate_agreement, own.name)
		self.assertEqual(flt(card.customer_rate), 3000.0)

	def test_agreement_bills_the_customer_of_internal_equipment(self):
		eq = self._equipment(OWNED)  # internal: no customer on the equipment
		agreement = self._agreement(eq)
		card = self._day_card(eq, {1: {}})
		self.assertEqual(card.rate_agreement, agreement.name)
		self.assertEqual(card.card_direction, DIR_RENTED_OUT)
		self.assertEqual(card.customer, self.other)
		self.assertEqual(flt(card.customer_amount), 3000.0)

	# ---- 2. no agreement: the equipment's terms, as before ----
	def test_falls_back_to_the_equipment_without_an_agreement(self):
		eq = self._rented_out()
		self._agreement(eq, submit=False)  # a Draft agreement is not in force
		card = self._day_card(eq, {1: {}})
		self.assertFalse(card.rate_agreement)
		self.assertEqual(card.customer, self.customer)
		self.assertEqual(card.customer_rate_type, PER_DAY)
		self.assertEqual(flt(card.customer_rate), 1000.0)
		self.assertEqual(flt(card.customer_amount), 1000.0)

	def test_days_after_the_agreement_use_the_equipment(self):
		eq = self._rented_out()
		self._agreement(eq)
		card = self._day_card(eq, {13: {}, 14: {}})
		self.assertFalse(card.rate_agreement)
		self.assertEqual(card.customer, self.customer)
		self.assertEqual(flt(card.customer_amount), 2000.0)

	# ---- 3. one set of customer terms per equipment and period ----
	def test_overlapping_agreement_is_refused(self):
		eq = self._rented_out()
		self._agreement(eq)
		with self.assertRaises(OverlappingAgreementError):
			self._agreement(eq, customer=self.customer, valid_from="2026-09-12", valid_to="2026-09-30")
		later = self._agreement(eq, customer=self.customer, valid_from="2026-09-13", valid_to="2026-09-30")
		self.assertEqual(later.docstatus, 1)

	def test_agreement_terms_are_checked(self):
		eq = self._rented_out()
		with self.assertRaises(frappe.ValidationError):
			self._agreement(eq, submit=False, daily_rate=0, hourly_rate=50)  # no rate for the chosen type
		with self.assertRaises(frappe.ValidationError):
			self._volume_agreement(eq, load_volume_m3=0)
		with self.assertRaises(frappe.ValidationError):
			self._agreement(eq, submit=False, card_direction=DIR_INTERNAL)
		with self.assertRaises(frappe.ValidationError):
			self._agreement(eq, submit=False, customer=None, supplier=self.supplier)

	# ---- 4. a submitted card is frozen ----
	def test_submitted_card_is_not_repriced_by_an_equipment_change(self):
		eq = self._rented_out()
		card = self._day_card(eq, {1: {}}, submit=True)
		frappe.db.set_value(
			"Card Equipment", eq.name, {"customer_rate": 2000, "default_customer": self.other}
		)
		card.save(ignore_permissions=True)  # a save after submit keeps the stored terms
		card.reload()
		self.assertEqual(card.customer, self.customer)
		self.assertEqual(flt(card.customer_rate), 1000.0)
		self.assertEqual(flt(card.customer_amount), 1000.0)

	# ---- 5. a saved Draft is not re-priced by an equipment change ----
	def test_draft_is_not_repriced_by_an_equipment_change(self):
		eq = self._rented_out()
		agreement = self._volume_agreement(eq)
		with_agreement = self._day_card(eq, {1: {"loads_count": 40}})
		eq2 = self._rented_out()
		without = self._day_card(eq2, {1: {}})
		for name in (eq.name, eq2.name):
			frappe.db.set_value(
				"Card Equipment", name, {"customer_rate": 2000, "default_customer": self.other}
			)
		for card in (with_agreement, without):
			card.save(ignore_permissions=True)
			card.reload()
		self.assertEqual(with_agreement.rate_agreement, agreement.name)
		self.assertEqual(flt(with_agreement.customer_amount), 1280.0)  # 40 x 16 x 2
		self.assertEqual(without.customer, self.customer)
		self.assertEqual(flt(without.customer_rate), 1000.0)
		self.assertEqual(flt(without.customer_amount), 1000.0)

	def test_draft_without_a_customer_takes_one_entered_later(self):
		eq = self._rented_out()
		frappe.db.set_value("Card Equipment", eq.name, "default_customer", None)  # legacy data
		card = self._day_card(eq, {1: {}})
		self.assertFalse(card.customer)
		frappe.db.set_value("Card Equipment", eq.name, "default_customer", self.other)
		card.save(ignore_permissions=True)
		card.reload()
		self.assertEqual(card.customer, self.other)

	def test_draft_takes_a_new_agreement_and_leaves_a_cancelled_one(self):
		eq = self._rented_out()
		card = self._day_card(eq, {1: {}})
		self.assertEqual(flt(card.customer_amount), 1000.0)
		agreement = self._agreement(eq)
		card.save(ignore_permissions=True)
		card.reload()
		self.assertEqual(card.rate_agreement, agreement.name)
		self.assertEqual(card.customer, self.other)
		self.assertEqual(flt(card.customer_amount), 3000.0)
		agreement.cancel()  # the cancel saves the Draft card again without the agreement
		card.reload()
		self.assertFalse(card.rate_agreement)
		self.assertEqual(card.customer, self.customer)
		self.assertEqual(flt(card.customer_amount), 1000.0)

	def test_agreement_used_by_a_submitted_card_can_be_ended(self):
		eq = self._rented_out()
		agreement = self._agreement(eq, valid_to=None)  # open-ended
		self._day_card(eq, {1: {}, 5: {}}, submit=True)
		agreement.reload()
		agreement.valid_to = "2026-09-03"  # before the card's last working day
		with self.assertRaises(frappe.ValidationError):
			agreement.save(ignore_permissions=True)
		agreement.reload()
		agreement.valid_to = "2026-09-12"
		agreement.save(ignore_permissions=True)
		later = self._agreement(eq, customer=self.customer, valid_from="2026-09-13", valid_to=None)
		self.assertEqual(later.docstatus, 1)

	def test_stopped_day_without_a_billable_reason_does_not_split_the_card(self):
		eq = self._rented_out()
		agreement = self._agreement(eq)
		card = self._day_card(eq, {1: {}, 20: {"working_hours": 0, "stopped_hours": 8}})
		self.assertEqual(card.rate_agreement, agreement.name)

	# ---- 7. billed days under different terms: split the card ----
	def test_days_under_different_terms_are_refused(self):
		eq = self._rented_out()
		self._agreement(eq)
		with self.assertRaises(MixedAgreementError):
			self._day_card(eq, {12: {}, 13: {}})  # the 12th is under the agreement, the 13th is not
		self._agreement(eq, customer=self.customer, valid_from="2026-09-13", valid_to="2026-09-30")
		with self.assertRaises(MixedAgreementError):
			self._day_card(eq, {12: {}, 13: {}})  # two agreements
		# a day without hours, loads or stopped hours is not billed and does not count
		card = self._day_card(eq, {12: {}, 13: {"working_hours": 0}})
		self.assertEqual(flt(card.customer_amount), 3000.0)

	def test_loads_rule_follows_the_card_terms(self):
		"""FR-166 unchanged: loads only on a card billed per m³, whichever source the rate type came from."""
		eq = self._rented_out()
		self._agreement(eq)  # per day
		with self.assertRaises(frappe.ValidationError):
			self._day_card(eq, {1: {"loads_count": 5}})
