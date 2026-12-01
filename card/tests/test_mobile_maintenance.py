# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Issue #362 (FR-203): the CARD Mobile maintenance endpoints and the next-service hours.

Role gates, the equipment scope (own machines for an operator, permitted companies for a reviewer, a foreign or
unknown machine refused alike), the status actions per role, paging and filters, the idempotent report, no money
key in any answer, no Asset, Asset Repair, Stock Entry or GL Entry touched, and the next-service arithmetic
(meter basis, card-hours basis, the 50 hour warning edge, overdue, resets, baselines). Per-test data, rolled back."""

import frappe

from card import maintenance_hours as mh
from card import mobile_maintenance as mm
from card.card.doctype.card_maintenance_report.card_maintenance_report import (
	CLOSED,
	DOCTYPE,
	REPORTED,
	UNDER_REPAIR,
)
from card.tests.maintenance_fixtures import MaintenanceBase
from card.tests.test_mobile_home import money_keys_in

READS = (
	mm.list_maintenance_equipment,
	mm.get_maintenance_summary,
	mm.list_maintenance,
	mm.get_maintenance,
)
WRITES = (mm.report_maintenance, mm.set_maintenance_status)
UNTOUCHED = ("Asset", "Asset Repair", "Asset Maintenance", "Asset Maintenance Log", "Stock Entry", "GL Entry")


class TestMobileMaintenance(MaintenanceBase):
	def _call(self, user, fn, **kwargs):
		return self._as(user, fn, **kwargs)

	# ---------- gates ----------
	def test_methods_are_explicit(self):
		for fn in READS:
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["GET"], fn.__name__)
		for fn in WRITES:
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["POST"], fn.__name__)

	def test_card_user_guest_and_no_role_are_refused(self):
		name = self._report().name
		nobody = self._user("none", ())
		args = {
			mm.list_maintenance_equipment: {},
			mm.get_maintenance_summary: {"equipment": self.eq},
			mm.list_maintenance: {"equipment": self.eq},
			mm.get_maintenance: {"name": name},
			mm.report_maintenance: {
				"equipment": self.eq,
				"maintenance_type": "Corrective",
				"description": "x",
			},
			mm.set_maintenance_status: {"name": name, "status": UNDER_REPAIR},
		}
		for user in (self.card_user, nobody, "Guest"):
			for fn, kwargs in args.items():
				with self.subTest(user=user, fn=fn.__name__), self.assertRaises(frappe.PermissionError):
					self._call(user, fn, **kwargs)

	def test_an_operator_without_an_employee_is_refused(self):
		bare = self._user("bare", ("Card Operator",))
		with self.assertRaises(frappe.PermissionError):
			self._call(bare, mm.list_maintenance_equipment)

	def test_an_operator_cannot_change_a_status(self):
		name = self._report().name
		with self.assertRaises(frappe.PermissionError):
			self._call(self.operator, mm.set_maintenance_status, name=name, status=UNDER_REPAIR)
		self.assertEqual(frappe.db.get_value(DOCTYPE, name, "status"), REPORTED)

	# ---------- scope ----------
	def test_operator_sees_only_his_machine(self):
		rows = self._call(self.operator, mm.list_maintenance_equipment)["rows"]
		self.assertEqual([r.name for r in rows], [self.eq])
		for fn in (mm.get_maintenance_summary, mm.list_maintenance):
			with self.subTest(fn=fn.__name__), self.assertRaises(frappe.PermissionError):
				self._call(self.operator, fn, equipment=self.eq2)

	def test_operator_cannot_open_another_operators_report(self):
		other = self._report(self.supervisor, equipment=self.eq2).name
		with self.assertRaises(frappe.PermissionError):
			self._call(self.operator, mm.get_maintenance, name=other)

	def test_reviewers_stay_in_their_company_and_unknown_names_answer_alike(self):
		foreign = self._raw_report(self.B, self.eq_b)
		for user in (self.supervisor, self.manager):
			with self.subTest(user=user):
				names = [r.name for r in self._call(user, mm.list_maintenance_equipment)["rows"]]
				self.assertIn(self.eq, names)
				self.assertNotIn(self.eq_b, names)
				for fn in (mm.get_maintenance_summary, mm.list_maintenance):
					for equipment in (self.eq_b, "NO-SUCH-EQUIPMENT"):
						with self.assertRaises(frappe.PermissionError):
							self._call(user, fn, equipment=equipment)
				for name in (foreign, "CMR-NO-SUCH"):
					with self.assertRaises(frappe.PermissionError):
						self._call(user, mm.get_maintenance, name=name)
				with self.assertRaises(frappe.PermissionError):
					self._call(
						user,
						mm.report_maintenance,
						equipment=self.eq_b,
						maintenance_type="Corrective",
						description="x",
					)
				with self.assertRaises(frappe.PermissionError):
					self._call(user, mm.set_maintenance_status, name=foreign, status=UNDER_REPAIR)

	# ---------- report ----------
	def test_report_sets_everything_on_the_server_and_repeats_are_idempotent(self):
		first = self._call(
			self.operator,
			mm.report_maintenance,
			equipment=self.eq,
			maintenance_type="Corrective",
			description="  Engine overheats  ",
			machine_stopped=1,
		)
		self.assertEqual((first["status"], first["duplicate"]), (REPORTED, False))
		doc = frappe.get_doc(DOCTYPE, first["name"])
		self.assertEqual(
			(doc.description, doc.machine_stopped, doc.company, doc.reported_by),
			("Engine overheats", 1, self.A, self.operator),
		)
		again = self._call(
			self.operator,
			mm.report_maintenance,
			equipment=self.eq,
			maintenance_type="Corrective",
			description="Engine overheats",
			machine_stopped=1,
		)
		self.assertEqual((again["name"], again["duplicate"]), (first["name"], True))
		self.assertEqual(frappe.db.count(DOCTYPE, {"equipment": self.eq}), 1)
		other = self._call(
			self.operator,
			mm.report_maintenance,
			equipment=self.eq,
			maintenance_type="Preventive",
			description="Engine overheats",
		)
		self.assertNotEqual(other["name"], first["name"])

	def test_a_resend_with_another_stopped_flag_is_a_new_report(self):
		args = {"equipment": self.eq, "maintenance_type": "Corrective", "description": "Engine noise"}
		first = self._call(self.operator, mm.report_maintenance, **args)
		second = self._call(self.operator, mm.report_maintenance, machine_stopped=1, **args)
		self.assertNotEqual(first["name"], second["name"])
		self.assertEqual(frappe.db.get_value(DOCTYPE, second["name"], "machine_stopped"), 1)

	def test_report_input_is_checked(self):
		for kwargs in (
			{"maintenance_type": "Other", "description": "x"},
			{"maintenance_type": "Corrective", "description": "   "},
			{"maintenance_type": "Corrective", "description": "x" * 1001},
		):
			with self.subTest(kwargs=kwargs), self.assertRaises(frappe.ValidationError):
				self._call(self.operator, mm.report_maintenance, equipment=self.eq, **kwargs)
		self.assertFalse(frappe.db.exists(DOCTYPE, {"equipment": self.eq}))

	def test_an_ended_machine_has_no_report_action(self):
		frappe.db.set_value("Card Equipment", self.eq2, "status", "منتهية")
		with self.assertRaises(frappe.ValidationError):
			self._call(
				self.supervisor,
				mm.report_maintenance,
				equipment=self.eq2,
				maintenance_type="Corrective",
				description="x",
			)

	# ---------- status actions ----------
	def test_status_actions_per_role(self):
		name = self._report().name
		actions = {
			self.operator: [],
			self.supervisor: [UNDER_REPAIR],
			self.manager: [UNDER_REPAIR],
		}
		for user, expected in actions.items():
			self.assertEqual(self._call(user, mm.get_maintenance, name=name)["actions"], expected, user)
		with self.assertRaises(frappe.ValidationError):
			self._call(self.supervisor, mm.set_maintenance_status, name=name, status=CLOSED)
		with self.assertRaises(frappe.ValidationError):
			self._call(self.supervisor, mm.set_maintenance_status, name=name, status="Reported")
		self.assertEqual(
			self._call(self.supervisor, mm.set_maintenance_status, name=name, status=UNDER_REPAIR)["status"],
			UNDER_REPAIR,
		)
		actions = {self.supervisor: [], self.manager: [CLOSED], self.operator: []}
		for user, expected in actions.items():
			self.assertEqual(self._call(user, mm.get_maintenance, name=name)["actions"], expected, user)
		with self.assertRaises(frappe.PermissionError):
			self._call(self.supervisor, mm.set_maintenance_status, name=name, status=CLOSED)
		closed = self._call(
			self.manager, mm.set_maintenance_status, name=name, status=CLOSED, closing_notes="Done"
		)
		self.assertEqual(closed["status"], CLOSED)
		detail = self._call(self.manager, mm.get_maintenance, name=name)
		self.assertEqual((detail["closing_notes"], detail["actions"], detail["status"]), ("Done", [], CLOSED))
		self.assertTrue(detail["reported_by_name"] and detail["closed_by_name"])
		self.assertTrue(detail["repair_started_by_name"])

	def test_the_reporting_manager_cannot_close_his_own_report(self):
		name = self._report(self.manager).name
		self._save(self.supervisor, name, status=UNDER_REPAIR)
		self.assertEqual(self._call(self.manager, mm.get_maintenance, name=name)["actions"], [])
		with self.assertRaises(frappe.PermissionError):
			self._call(self.manager, mm.set_maintenance_status, name=name, status=CLOSED)
		self.assertEqual(frappe.db.get_value(DOCTYPE, name, "status"), UNDER_REPAIR)
		other = self._user("mgr2", ("Card Manager",))
		self.assertEqual(self._call(other, mm.get_maintenance, name=name)["actions"], [CLOSED])

	# ---------- lists ----------
	def test_list_filters_and_server_paging(self):
		for index in range(5):
			self._report(self.supervisor, description=f"Fault {index}")
		self._report(self.supervisor, maintenance_type="Preventive", description="Service")
		page = self._call(self.operator, mm.list_maintenance, equipment=self.eq, page_length=4)
		self.assertEqual((len(page["rows"]), page["has_more"], page["page_length"]), (4, True, 4))
		rest = self._call(self.operator, mm.list_maintenance, equipment=self.eq, start=4, page_length=4)
		self.assertEqual((len(rest["rows"]), rest["has_more"]), (2, False))
		names = [r.name for r in page["rows"] + rest["rows"]]
		self.assertEqual(len(set(names)), 6)
		preventive = self._call(
			self.operator, mm.list_maintenance, equipment=self.eq, maintenance_type="Preventive"
		)
		self.assertEqual([r.description for r in preventive["rows"]], ["Service"])
		self.assertEqual(
			self._call(self.operator, mm.list_maintenance, equipment=self.eq, status=CLOSED)["rows"], []
		)
		capped = self._call(self.operator, mm.list_maintenance, equipment=self.eq, page_length=100000)
		self.assertEqual(capped["page_length"], mm.PAGE_MAX)
		for kwargs in ({"status": "x' or '1'='1"}, {"maintenance_type": "Other"}):
			with self.subTest(kwargs=kwargs), self.assertRaises(frappe.ValidationError):
				self._call(self.operator, mm.list_maintenance, equipment=self.eq, **kwargs)

	def test_list_rows_name_people_by_full_name_only(self):
		self._report()
		row = self._call(self.operator, mm.list_maintenance, equipment=self.eq)["rows"][0]
		self.assertNotIn("reported_by", row)
		self.assertTrue(row.reported_by_name)
		self.assertNotIn("@", row.reported_by_name or "")

	def test_equipment_list_counts_open_reports(self):
		first = self._report().name
		self._report(description="Second")
		self._save(self.supervisor, first, status=UNDER_REPAIR)
		self._save(self.manager, first, status=CLOSED)
		rows = {r.name: r for r in self._call(self.operator, mm.list_maintenance_equipment)["rows"]}
		self.assertEqual(rows[self.eq].open_reports, 1)

	def test_summary_counts_and_what_the_caller_can_do(self):
		name = self._report().name
		self._report(description="Service", maintenance_type="Preventive")
		self._save(self.supervisor, name, status=UNDER_REPAIR)
		for user, can in (
			(self.operator, {"report": True, "set_under_repair": False, "close": False}),
			(self.supervisor, {"report": True, "set_under_repair": True, "close": False}),
			(self.manager, {"report": True, "set_under_repair": True, "close": True}),
		):
			summary = self._call(user, mm.get_maintenance_summary, equipment=self.eq)
			self.assertEqual(summary["can"], can, user)
			self.assertEqual(
				summary["counts"],
				{"Reported": 1, "Under repair": 1, "Closed": 0, "Preventive": 1, "Corrective": 1},
			)
			self.assertEqual(summary["next_service"]["state"], mh.NOT_CONFIGURED)

	# ---------- no money, nothing foreign touched ----------
	def test_no_answer_carries_a_money_key_and_nothing_foreign_is_touched(self):
		before = {doctype: self._count(doctype) for doctype in UNTOUCHED}
		repairs = frappe.db.sql("select count(*), max(modified) from `tabAsset Repair`")
		self._service(self.eq)
		created = self._call(
			self.operator,
			mm.report_maintenance,
			equipment=self.eq,
			maintenance_type="Preventive",
			description="Service",
		)
		name = created["name"]
		answers = [created]
		for user in (self.operator, self.supervisor, self.manager):
			answers += [
				self._call(user, mm.list_maintenance_equipment),
				self._call(user, mm.get_maintenance_summary, equipment=self.eq),
				self._call(user, mm.list_maintenance, equipment=self.eq),
				self._call(user, mm.get_maintenance, name=name),
			]
		answers.append(self._call(self.supervisor, mm.set_maintenance_status, name=name, status=UNDER_REPAIR))
		answers.append(self._call(self.manager, mm.set_maintenance_status, name=name, status=CLOSED))
		for answer in answers:
			self.assertEqual(money_keys_in(answer), [])
		self.assertEqual({doctype: self._count(doctype) for doctype in UNTOUCHED}, before)
		self.assertEqual(frappe.db.sql("select count(*), max(modified) from `tabAsset Repair`"), repairs)

	def test_reads_write_nothing(self):
		name = self._report().name
		snapshot = {
			d: frappe.db.sql(f"select count(*), max(modified) from `tab{d}`")
			for d in (DOCTYPE, "Card Equipment")
		}
		writes = frappe.db.transaction_writes
		for user in (self.operator, self.manager):
			self._call(user, mm.list_maintenance_equipment)
			self._call(user, mm.get_maintenance_summary, equipment=self.eq)
			self._call(user, mm.list_maintenance, equipment=self.eq)
			self._call(user, mm.get_maintenance, name=name)
		self.assertEqual(frappe.db.transaction_writes, writes)
		self.assertEqual(
			{d: frappe.db.sql(f"select count(*), max(modified) from `tab{d}`") for d in snapshot}, snapshot
		)


class TestNextService(MaintenanceBase):
	"""The formula of ``card.maintenance_hours`` (module docstring): interval 300, baseline 1000 h on 2026-01-01."""

	def setUp(self):
		super().setUp()
		self._service(self.eq)

	def _next(self):
		return mh.next_service(self.eq)

	def test_not_configured_and_no_baseline(self):
		frappe.db.set_value("Card Equipment", self.eq, "service_interval_hours", 0)
		self.assertEqual(self._next()["state"], mh.NOT_CONFIGURED)
		self._service(self.eq, meter=0, date=None)
		self.assertEqual(self._next()["state"], mh.NO_BASELINE)

	def test_meter_basis(self):
		self._reading(self.eq, 1100, "2026-02-01 08:00:00")
		block = self._next()
		self.assertEqual(
			(block["state"], block["basis"], block["estimated"], block["warning"]),
			(mh.OK, "meter", False, False),
		)
		self.assertEqual(
			(block["current_hours"], block["hours_since_service"], block["remaining_hours"]), (1100, 100, 200)
		)
		self.assertEqual((block["baseline_hours"], block["next_service_hours"]), (1000, 1300))
		self.assertEqual(block["baseline_source"], "machine")

	def test_card_hours_after_the_reading_day_are_added_and_marked_estimated(self):
		self._reading(self.eq, 1100, "2026-02-01 08:00:00")
		self._card_day(self.eq, "2026-02-01", 5)  # the reading's own day is not added
		self._card_day(self.eq, "2026-02-05", 8)
		self._card_day(self.eq, "2026-02-06", 7, docstatus=2)  # a cancelled card never counts
		self._card_day(self.eq, "2026-02-07", 6, docstatus=0)  # nor a draft
		block = self._next()
		self.assertEqual(
			(block["current_hours"], block["remaining_hours"], block["estimated"]), (1108, 192, True)
		)

	def test_the_warning_window_edges(self):
		cases = (
			(1249, mh.OK, False),
			(1250, mh.WARNING, True),
			(1299, mh.WARNING, True),
			(1300, mh.WARNING, True),
			(1301, mh.OVERDUE, True),
		)
		for index, (hours, state, warning) in enumerate(cases):
			with self.subTest(hours=hours):
				self._reading(self.eq, hours, f"2026-03-{index + 1:02d} 08:00:00")
				block = self._next()
				self.assertEqual((block["state"], block["warning"]), (state, warning))
				self.assertEqual(block["remaining_hours"], 1300 - hours)
		self.assertEqual(mh.WARNING_HOURS, 50)

	def test_a_service_reading_does_not_reset_the_counter(self):
		self._reading(self.eq, 1250, "2026-03-01 08:00:00", source="Service reading")
		block = self._next()
		self.assertEqual((block["baseline_source"], block["remaining_hours"]), ("machine", 50))

	def test_a_meter_reset_after_the_baseline_gives_no_number(self):
		self._reading(self.eq, 1250, "2026-03-01 08:00:00")
		self._reading(self.eq, 40, "2026-03-08 08:00:00", is_meter_reset=1, reset_reason="New meter")
		block = self._next()
		self.assertEqual((block["state"], block["reason"]), (mh.NO_DATA, "meter_reset"))
		self.assertIsNone(block["remaining_hours"])

	def test_a_reset_before_the_closing_of_the_report_does_not_block(self):
		self._reading(self.eq, 1250, "2026-03-01 06:00:00")
		self._reading(self.eq, 40, "2026-03-08 08:00:00", is_meter_reset=1, reset_reason="New meter")
		self._raw_report(
			self.A,
			self.eq,
			maintenance_type="Preventive",
			status=CLOSED,
			closed_on="2026-03-08 15:00:00",
			hours_at_close=45,  # the stored snapshot is only a fallback: the baseline is 40, the reading of the reset
		)
		self._reading(self.eq, 60, "2026-03-10 08:00:00")
		block = self._next()
		self.assertEqual(
			(block["state"], block["baseline_source"], block["remaining_hours"]), (mh.OK, "report", 280)
		)

	def test_a_service_meter_newer_than_the_latest_reading_falls_back_to_card_hours(self):
		self._reading(self.eq, 900, "2026-02-01 08:00:00")
		self._card_day(self.eq, "2026-02-10", 30)
		block = self._next()
		self.assertEqual(
			(block["basis"], block["state"], block["hours_since_service"]), ("card_hours", mh.OK, 30)
		)
		self.assertEqual(block["remaining_hours"], 270)

	def test_a_service_meter_without_a_date_and_above_the_reading_gives_no_number(self):
		self._service(self.eq, date=None)
		self._reading(self.eq, 900, "2026-02-01 08:00:00")
		block = self._next()
		self.assertEqual((block["state"], block["reason"]), (mh.NO_DATA, "meter_below_baseline"))

	def test_a_zero_hour_value_at_the_close_is_kept(self):
		self._reading(self.eq, 0, "2026-03-01 08:00:00")
		report = self._raw_report(
			self.A,
			self.eq,
			maintenance_type="Preventive",
			status=CLOSED,
			closed_on="2026-03-05 10:00:00",
			hours_at_close=45,  # the stored snapshot is only a fallback
		)
		start = mh.baseline(self.eq)
		self.assertEqual((start["source"], start["hours"]), ("report", 0))
		self.assertTrue(report)

	def test_an_older_reset_does_not_block_a_baseline_without_a_date(self):
		self._reading(self.eq, 5000, "2026-01-05 08:00:00")
		self._reading(self.eq, 20, "2026-01-12 08:00:00", is_meter_reset=1, reset_reason="New meter")
		self._service(self.eq, meter=10, date=None)
		self._reading(self.eq, 120, "2026-02-01 08:00:00")
		block = self._next()
		self.assertEqual(
			(block["state"], block["hours_since_service"], block["remaining_hours"]), (mh.OK, 110, 190)
		)

	def test_card_days_submitted_after_the_close_do_not_count_since_the_service(self):
		"""A report closed on 20 November: its stored snapshot misses the card days that were not submitted yet. When
		the month is submitted later, the hours before the close must not count as hours since the service."""
		self._reading(self.eq, 1000, "2026-11-01 08:00:00")
		self._raw_report(
			self.A,
			self.eq,
			maintenance_type="Preventive",
			status=CLOSED,
			closed_on="2026-11-20 10:00:00",
			hours_at_close=1000,  # the stale snapshot: no card day was submitted yet
		)
		for day in range(2, 31):
			self._card_day(self.eq, f"2026-11-{day:02d}", 8)
		block = self._next()
		# 19 days (2 to 20 November) before the close, 10 after it
		self.assertEqual(block["baseline_source"], "report")
		self.assertEqual(block["baseline_hours"], 1152)
		self.assertEqual((block["hours_since_service"], block["remaining_hours"]), (80, 220))

	def test_card_hours_basis_without_a_reading(self):
		self._card_day(self.eq, "2026-01-01", 9)  # the baseline day itself is not counted
		self._card_day(self.eq, "2026-01-10", 120)
		block = self._next()
		self.assertEqual(
			(block["basis"], block["hours_since_service"], block["remaining_hours"]), ("card_hours", 120, 180)
		)
		self.assertIsNone(block["next_service_hours"])
		self.assertIsNone(block["current_hours"])

	def test_a_meter_baseline_without_a_date_or_reading_has_no_number(self):
		self._service(self.eq, date=None)
		block = self._next()
		self.assertEqual((block["state"], block["reason"]), (mh.NO_DATA, "no_reading"))

	def test_a_closed_preventive_report_is_the_newer_baseline(self):
		self._raw_report(
			self.A,
			self.eq,
			maintenance_type="Preventive",
			status=CLOSED,
			closed_on="2026-03-01 10:00:00",
			hours_at_close=1400,
		)
		self._raw_report(  # a closed corrective report is not a service
			self.A,
			self.eq,
			maintenance_type="Corrective",
			status=CLOSED,
			closed_on="2026-03-05 10:00:00",
			hours_at_close=1450,
		)
		self._reading(self.eq, 1450, "2026-03-10 08:00:00")
		block = self._next()
		self.assertEqual((block["baseline_source"], block["baseline_hours"]), ("report", 1400))
		self.assertEqual((block["remaining_hours"], block["next_service_hours"]), (250, 1700))

	def test_an_older_report_does_not_beat_the_machine_service(self):
		self._service(self.eq, date="2026-04-01")
		self._raw_report(
			self.A,
			self.eq,
			maintenance_type="Preventive",
			status=CLOSED,
			closed_on="2026-03-01 10:00:00",
			hours_at_close=1400,
		)
		self._reading(self.eq, 1100, "2026-04-02 08:00:00")
		self.assertEqual(self._next()["baseline_source"], "machine")

	def test_the_summary_endpoint_gives_the_operator_the_number_without_the_readings(self):
		self._reading(self.eq, 1100, "2026-02-01 08:00:00")
		block = self._as(self.operator, mm.get_maintenance_summary, equipment=self.eq)["next_service"]
		self.assertEqual(block["remaining_hours"], 200)
		self.assertNotIn("readings", block)
		self.assertEqual(money_keys_in(block), [])
