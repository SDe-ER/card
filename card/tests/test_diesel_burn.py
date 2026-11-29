# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Issue #361: ``card.diesel_burn``, the burn of one machine over a period, and the variance threshold that the
Diesel Variance Anomaly report and the mobile diesel screen share.

Fills are written as raw rows (the burn reads only submitted rows and direct fills); everything is rolled back."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import flt

from card import diesel_burn
from card.card.report.diesel_variance_anomaly import diesel_variance_anomaly as dva
from card.tests import test_diesel_variance as variance
from card.tests.test_controllers import _ensure_masters

START, END = "2026-09-01", "2026-09-30"
# 30 operating hours at 5 L/h: 150 expected litres
HOURS = {"2026-09-01": 10, "2026-09-02": 10, "2026-09-03": 10}


class TestDieselBurn(IntegrationTestCase):
	# the builders of the report tests (raw submitted rows), not their test methods
	_company = variance.TestDieselVariance._company
	_type = variance.TestDieselVariance._type
	_equipment = variance.TestDieselVariance._equipment
	_raw = variance.TestDieselVariance._raw
	_fill = variance.TestDieselVariance._fill
	_card = variance.TestDieselVariance._card
	_threshold = variance.TestDieselVariance._threshold

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._m = _ensure_masters()

	def setUp(self):
		frappe.set_user("Administrator")
		self.token = frappe.generate_hash(length=8)
		self.a = self._m["company"]
		self.etype = self._type()
		frappe.db.delete("Card Diesel Variance Threshold", {"parent": "Card Settings"})
		frappe.clear_document_cache("Card Settings", "Card Settings")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _burn(self, equipment):
		return diesel_burn.burn(equipment, frappe.utils.getdate(START), frappe.utils.getdate(END))

	def _machine(self, litres, hours=HOURS):
		eq = self._equipment(rates=[("2026-01-01", 5)])
		self._card(eq, hours)
		if litres:
			self._fill(eq, litres)
		return eq

	# ---------- the shared threshold ----------

	def test_no_row_gives_the_ten_percent_default(self):
		threshold = diesel_burn.variance_threshold(self.a)
		self.assertEqual(flt(threshold.variance_pct_threshold), 10)
		self.assertEqual(flt(threshold.min_variance_litres), 0)
		self.assertTrue(threshold.is_default)

	def test_a_row_replaces_the_default_and_an_all_off_row_flags_nothing(self):
		self._threshold(self.a, pct=25)
		self.assertEqual(flt(diesel_burn.variance_threshold(self.a).variance_pct_threshold), 25)
		self.assertFalse(diesel_burn.variance_threshold(self.a).get("is_default"))
		frappe.db.delete("Card Diesel Variance Threshold", {"parent": "Card Settings"})
		self._threshold(self.a)  # every value off
		self.assertIsNone(diesel_burn.variance_threshold(self.a))
		eq = self._machine(300)  # 100 % over expected
		self.assertEqual(self._burn(eq)["state"], diesel_burn.STATE_OK)

	def test_the_report_uses_the_default_threshold_too(self):
		eq = self._machine(165)  # 150 expected, +10 %
		ok = self._machine(160)  # +6.67 %
		_columns, rows, message, _chart, _summary, _flag = dva.execute({"company": self.a, **variance.SEPT})
		by_eq = {r["equipment"]: r for r in rows}
		self.assertIn(frappe._("Variance above the company threshold"), by_eq[eq]["anomaly"])
		self.assertEqual(by_eq[ok]["anomaly"], "")
		self.assertIn("10", message)

	# ---------- the burn ----------

	def test_actual_standard_and_deviation(self):
		eq = self._machine(165)
		figures = self._burn(eq)
		self.assertEqual(figures["measured_litres"], 165)
		self.assertEqual(figures["hours"], 30)
		self.assertEqual(figures["actual_lph"], 5.5)
		self.assertEqual(figures["standard_lph"], 5)
		self.assertEqual(figures["expected_litres"], 150)
		self.assertEqual(figures["deviation_pct"], 10)
		self.assertEqual(figures["threshold_pct"], 10)
		self.assertEqual(figures["state"], diesel_burn.STATE_WARNING)

	def test_below_the_threshold_is_ok(self):
		eq = self._machine(160)
		self.assertEqual(self._burn(eq)["state"], diesel_burn.STATE_OK)

	def test_the_company_row_moves_the_warning(self):
		self._threshold(self.a, pct=5)
		eq = self._machine(160)
		self.assertEqual(self._burn(eq)["state"], diesel_burn.STATE_WARNING)

	def test_drafts_cancelled_and_tank_fills_do_not_count(self):
		eq = self._machine(100)
		self._fill(eq, 500, docstatus=0)
		self._fill(eq, 500, docstatus=2)
		self._fill(None, 500)  # a project-tank fill belongs to no machine
		self.assertEqual(self._burn(eq)["measured_litres"], 100)

	def test_too_few_hours_or_no_fill_is_not_enough_data(self):
		few = self._machine(100, hours={"2026-09-01": 10})
		self.assertEqual(self._burn(few)["state"], diesel_burn.STATE_NOT_ENOUGH)
		none = self._machine(0)
		figures = self._burn(none)
		self.assertEqual(figures["state"], diesel_burn.STATE_NOT_ENOUGH)
		self.assertIsNone(figures["actual_lph"])

	def test_no_rate_is_no_standard(self):
		eq = self._equipment()
		self._card(eq, HOURS)
		self._fill(eq, 150)
		figures = self._burn(eq)
		self.assertEqual(figures["state"], diesel_burn.STATE_NO_STANDARD)
		self.assertIsNone(figures["standard_lph"])
		self.assertIsNone(figures["deviation_pct"])

	def test_the_window_is_checked(self):
		start, end = diesel_burn.window(30, "2026-09-30")
		self.assertEqual((str(start), str(end)), ("2026-09-01", "2026-09-30"))
		for days in (0, 6, 91, "x", None):
			with self.subTest(days=days), self.assertRaises(frappe.ValidationError):
				diesel_burn.window(days)

	def test_parity_with_the_variance_report(self):
		"""One machine and one month give the report's filled litres, hours, expected litres and variance."""
		eq = self._machine(165)
		_columns, rows, _message, _chart, _summary, _flag = dva.execute({"company": self.a, **variance.SEPT})
		row = next(r for r in rows if r["equipment"] == eq)
		figures = self._burn(eq)
		self.assertEqual(flt(row["filled_litres"]), figures["measured_litres"])
		self.assertEqual(flt(row["hours"]), figures["hours"])
		self.assertEqual(flt(row["expected_litres"]), figures["expected_litres"])
		self.assertEqual(flt(row["variance_litres"]), figures["variance_litres"])
		self.assertEqual(flt(row["variance_pct"]), figures["deviation_pct"])
		self.assertEqual(bool(row["anomaly"]), figures["state"] == diesel_burn.STATE_WARNING)

	# ---------- Card Settings: the threshold is System Manager's alone to edit ----------

	def test_only_system_manager_writes_the_threshold_table(self):
		meta = frappe.get_meta("Card Settings")
		table = meta.get_field("diesel_variance_thresholds")
		level = table.permlevel or 0
		self.assertEqual(level, 2)
		writers = {p.role for p in meta.permissions if (p.permlevel or 0) == level and p.write}
		self.assertEqual(writers, {"System Manager"})
		for field in frappe.get_meta("Card Diesel Variance Threshold").fields:
			if field.fieldtype not in ("Section Break", "Column Break", "Tab Break"):
				self.assertEqual(field.permlevel or 0, level, field.fieldname)
