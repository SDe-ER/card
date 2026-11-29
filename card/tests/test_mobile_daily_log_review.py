# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Issue #359 (CARD Mobile phase 3): a review role registers a daily log for any equipment and approves or
returns the logs of every operator, through Frappe's standard document routes.

Proven here, with the exact routes the phone uses (``frappe.api.v1`` create, update, read):

- a Card Supervisor and a Card Manager, with no Employee record, register and submit a daily log for equipment
  nobody of them operates (the DocPerms already allow it; no role or grant was added);
- a user who is only a Card Operator is refused (PermissionError) for equipment he does not operate, with or
  without an Employee, and keeps the equipment already on his draft after a reassignment;
- returning a log needs a reason, and the operator reads it; an approval by a Card Supervisor is refused;
- back-fill (DEC-20261129-003): an operator saves a past day only for equipment he operates in that month (month level: the
  operator of that month's monthly card; in the current month the equipment link counts from its assignment date), and no
  operator save (today included) is accepted while a submitted monthly card exists for that equipment and month; a future day stays refused; a review role is
  not limited by that rule;
- the three mobile reads (entry projects, entry equipment, logs to review, review actions) refuse a non-reviewer,
  stay inside the permitted company, and return no amount.

All data is per-test and rolled back; no role is widened."""

import frappe
from frappe.api import v1
from frappe.utils import add_days, get_first_day, getdate, nowdate

from card import mobile_daily_log
from card.tests import test_daily_log as daily_log_tests
from card.tests.test_customer import _CustomerCardsBase
from card.tests.test_mobile_home import money_keys_in

LOG = "Card Daily Log"
PENDING = "Pending"
RETURNED = "Returned for correction"


class TestMobileDailyLogReview(_CustomerCardsBase):
	_user = daily_log_tests.TestDailyLog._user
	_company_b = daily_log_tests.TestDailyLog._company_b

	def setUp(self):
		super().setUp()
		# the operator-equipment rule is the subject of this class: it runs for real
		self.operator_scope_patch.stop()
		# a day of the current month, so the equipment link of the operator applies (month-level back-fill rule)
		self.day = max(getdate(add_days(nowdate(), -2)), getdate(get_first_day(nowdate())))
		self.eq = self._equipment()
		frappe.db.set_value("Card Equipment", self.eq.name, "current_project", self.project)
		self.supervisor = self._user("rsup", ("Card Supervisor",), company=self.company)
		self.manager = self._user("rmgr", ("Card Manager",), company=self.company)
		self.operator = self._user("rop", ("Card Operator",))

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.form_dict = frappe._dict()
		super().tearDown()

	# ---------- helpers ----------
	def _as(self, user, fn, *args, form=None, data=None):
		frappe.set_user(user)
		frappe.local.form_dict = frappe._dict(form or {})
		if data is not None:
			frappe.local.form_dict.data = frappe.as_json(data)
		try:
			return fn(*args)
		finally:
			frappe.set_user("Administrator")
			frappe.local.form_dict = frappe._dict()

	def _employee(self, user):
		if not frappe.db.exists("Gender", "Male"):
			frappe.get_doc({"doctype": "Gender", "gender": "Male"}).insert(ignore_permissions=True)
		return frappe.get_doc(
			{
				"doctype": "Employee",
				"first_name": f"Rev {self.token}",
				"gender": "Male",
				"date_of_birth": "1990-01-01",
				"date_of_joining": "2020-01-01",
				"company": self.company,
				"status": "Active",
				"user_id": user,
			}
		).insert(ignore_permissions=True)

	def _operate(self, equipment, employee):
		frappe.db.set_value("Card Equipment", equipment, "operator", employee)

	def _body(self, equipment=None, **extra):
		return {
			"company": self.company,
			"project": self.project,
			"log_date": self.day,
			"rows": [{"equipment": equipment or self.eq.name, "day_hours": 8, "stopped_hours": 1}],
			**extra,
		}

	def _create(self, user, **kwargs):
		return self._as(user, v1.create_doc, LOG, data=self._body(**kwargs))

	def _submit(self, user, name):
		stamp = str(frappe.db.get_value(LOG, name, "modified"))
		return self._as(user, v1.update_doc, LOG, name, data={"docstatus": 1, "modified": stamp})

	def _review(self, user, name, **values):
		stamp = str(frappe.db.get_value(LOG, name, "modified"))
		return self._as(user, v1.update_doc, LOG, name, data={**values, "modified": stamp})

	def _stored(self, name):
		return frappe.get_doc(LOG, name)

	# ---------- a reviewer registers any equipment ----------
	def test_reviewers_register_and_submit_for_any_equipment(self):
		for user in (self.supervisor, self.manager):
			with self.subTest(user=user):
				eq = self._equipment()
				doc = self._create(user, equipment=eq.name)
				self.assertEqual(self._stored(doc.name).owner, user)
				self._submit(user, doc.name)
				stored = self._stored(doc.name)
				self.assertEqual((stored.docstatus, stored.approval_status), (1, PENDING))
				self.assertEqual(stored.submitted_by, user)

	# ---------- an operator keeps his own machines ----------
	def test_operator_refused_for_equipment_he_does_not_operate(self):
		self._operate(self.eq.name, self._employee(self.operator).name)
		foreign = self._equipment()
		with self.assertRaises(frappe.PermissionError):
			self._create(self.operator, equipment=foreign.name)
		with self.assertRaises(frappe.PermissionError):
			self._create(self.operator, rows=[{"equipment": self.eq.name}, {"equipment": foreign.name}])
		self.assertEqual(self._stored(self._create(self.operator).name).rows[0].equipment, self.eq.name)

	def test_operator_without_employee_is_refused(self):
		with self.assertRaises(frappe.PermissionError):
			self._create(self.operator)

	def test_a_saved_row_survives_a_reassignment(self):
		employee = self._employee(self.operator)
		self._operate(self.eq.name, employee.name)
		doc = self._create(self.operator)
		self._operate(self.eq.name, None)
		stored = self._stored(doc.name)
		body = {"notes": "kept", "rows": [{"name": stored.rows[0].name, "equipment": self.eq.name}]}
		body["modified"] = str(stored.modified)
		self._as(self.operator, v1.update_doc, LOG, doc.name, data=body)
		self.assertEqual(self._stored(doc.name).notes, "kept")

	def test_an_extra_read_role_does_not_lift_the_operator_rule(self):
		user = self._user("opuser", ("Card Operator", "Card User"))
		self._operate(self.eq.name, self._employee(user).name)
		with self.assertRaises(frappe.PermissionError):
			self._create(user, equipment=self._equipment().name)
		self.assertTrue(self._create(user).name)

	def test_a_review_role_that_is_also_an_operator_is_not_limited(self):
		user = self._user("both", ("Card Operator", "Card Supervisor"), company=self.company)
		self.assertTrue(self._create(user).name)

	def _cancel(self, user, name):
		stamp = str(frappe.db.get_value(LOG, name, "modified"))
		return self._as(user, v1.update_doc, LOG, name, data={"docstatus": 2, "modified": stamp})

	def test_amending_a_foreign_log_does_not_lift_the_rule(self):
		# a Card User reads every log of the company; amending a log he did not prepare keeps no machine
		name = self._create(self.supervisor).name
		self._submit(self.supervisor, name)
		self._cancel(self.supervisor, name)
		user = self._user("opuser2", ("Card Operator", "Card User"))
		self._operate(self._equipment().name, self._employee(user).name)
		with self.assertRaises(frappe.PermissionError):
			self._create(user, amended_from=name)

	def test_a_changed_date_or_project_drops_the_kept_rows(self):
		employee = self._employee(self.operator)
		self._operate(self.eq.name, employee.name)
		doc = self._create(self.operator)
		self._operate(self.eq.name, None)
		stored = self._stored(doc.name)
		row = {"name": stored.rows[0].name, "equipment": self.eq.name}
		earlier = {"log_date": add_days(self.day, -1), "rows": [row], "modified": str(stored.modified)}
		with self.assertRaises(frappe.PermissionError):
			self._as(self.operator, v1.update_doc, LOG, doc.name, data=earlier)

	def test_the_returned_correction_keeps_the_reassigned_machine(self):
		employee = self._employee(self.operator)
		self._operate(self.eq.name, employee.name)
		name = self._create(self.operator).name
		self._submit(self.operator, name)
		self._review(self.manager, name, approval_status=RETURNED, return_reason="Too high")
		self._operate(self.eq.name, None)
		self._cancel(self.operator, name)
		amended = self._create(self.operator, amended_from=name)
		self.assertEqual(self._stored(amended.name).rows[0].equipment, self.eq.name)

	def test_an_amendment_with_another_date_is_not_a_correction(self):
		employee = self._employee(self.operator)
		self._operate(self.eq.name, employee.name)
		name = self._create(self.operator).name
		self._submit(self.operator, name)
		self._review(self.manager, name, approval_status=RETURNED, return_reason="Too high")
		self._operate(self.eq.name, None)
		self._cancel(self.operator, name)
		with self.assertRaises(frappe.PermissionError):
			self._create(self.operator, amended_from=name, log_date=add_days(self.day, -1))

	def test_a_row_without_equipment_is_a_validation_error(self):
		self._employee(self.operator)
		with self.assertRaises(frappe.ValidationError):
			self._as(
				self.operator,
				v1.create_doc,
				LOG,
				data={**self._body(), "rows": [{"equipment": None, "day_hours": 1}]},
			)

	# ---------- back-fill (DEC-20261129-003) ----------
	def _month_card(self, equipment, day, docstatus, operator=None):
		card = frappe.new_doc("Card Monthly Card")
		card.update(
			{
				"equipment": equipment,
				"company": self.company,
				"operator": operator,
				"month": f"{day.month:02d}",
				"year": day.year,
				"docstatus": docstatus,
			}
		)
		card.name = f"TEST-BF-{docstatus}-{self.token}-{frappe.generate_hash(length=5)}"
		card.db_insert()

	def test_operator_backfills_an_assigned_day_in_an_open_month(self):
		employee = self._employee(self.operator)
		self._operate(self.eq.name, employee.name)
		first = get_first_day(nowdate())  # a day of the current month: the operator link applies
		self.assertTrue(self._create(self.operator, log_date=first).name)
		# a draft monthly card does not close the month
		self._month_card(self.eq.name, getdate(first), 0)
		other = self._equipment()
		self._operate(other.name, employee.name)
		self.assertTrue(self._create(self.operator, equipment=other.name, log_date=first).name)

	def test_operator_link_alone_does_not_open_a_past_month(self):
		# Card Equipment.operator keeps no history: a newly linked operator cannot back-fill last month
		self._operate(self.eq.name, self._employee(self.operator).name)
		last_month = add_days(get_first_day(nowdate()), -1)
		with self.assertRaises(frappe.PermissionError):
			self._create(self.operator, log_date=last_month)
		self.assertTrue(self._create(self.operator, log_date=get_first_day(nowdate())).name)

	def test_current_month_link_counts_only_from_the_assignment_date(self):
		self._operate(self.eq.name, self._employee(self.operator).name)
		first = get_first_day(nowdate())
		today = getdate(nowdate())
		if today == first:
			self.skipTest("needs a day of the current month before today")
		frappe.db.set_value("Card Equipment", self.eq.name, "assignment_date", today)
		with self.assertRaises(frappe.PermissionError):
			self._create(self.operator, log_date=first)
		self.assertTrue(self._create(self.operator, log_date=today).name)

	def test_operator_backfill_needs_the_assignment_of_that_month(self):
		employee = self._employee(self.operator)
		last_month = add_days(get_first_day(nowdate()), -1)
		# he operates it only through the card of the current month: not an assignment on a day of the last month
		self._month_card(self.eq.name, getdate(nowdate()), 0, operator=employee.name)
		with self.assertRaises(frappe.PermissionError):
			self._create(self.operator, log_date=last_month)
		# the card of that month names him: allowed
		self._month_card(self.eq.name, getdate(last_month), 0, operator=employee.name)
		self.assertTrue(self._create(self.operator, log_date=last_month).name)

	def test_operator_save_refused_when_the_monthly_card_is_submitted(self):
		employee = self._employee(self.operator)
		self._operate(self.eq.name, employee.name)
		first = get_first_day(nowdate())
		self._month_card(self.eq.name, getdate(first), 1)
		for day in (first, nowdate()):  # a past day of the month and today: the month is closed either way
			with self.subTest(day=str(day)), self.assertRaises(frappe.ValidationError):
				self._create(self.operator, log_date=day)
		# a past month closed by a submitted card that names him
		last_month = add_days(first, -1)
		self._month_card(self.eq.name, getdate(last_month), 1, operator=employee.name)
		with self.assertRaises(frappe.ValidationError):
			self._create(self.operator, log_date=last_month)
		# a cancelled card does not close the month
		other = self._equipment()
		self._operate(other.name, employee.name)
		self._month_card(other.name, getdate(first), 2)
		self.assertTrue(self._create(self.operator, equipment=other.name, log_date=first).name)

	def test_operator_backfill_of_a_future_day_is_refused(self):
		self._operate(self.eq.name, self._employee(self.operator).name)
		with self.assertRaises(frappe.ValidationError):
			self._create(self.operator, log_date=add_days(nowdate(), 2))
		with self.assertRaises(frappe.ValidationError):  # no hours either
			self._create(self.operator, log_date=add_days(nowdate(), 2), rows=[{"equipment": self.eq.name}])

	def test_a_review_role_is_not_limited_by_the_backfill_rule(self):
		self._month_card(self.eq.name, getdate(self.day), 1)
		self.assertTrue(self._create(self.supervisor).name)

	# ---------- approve and return ----------
	def _pending_log(self):
		doc = self._create(self.supervisor)
		self._submit(self.supervisor, doc.name)
		return doc.name

	def test_return_needs_a_reason_and_the_operator_reads_it(self):
		self._operate(self.eq.name, self._employee(self.operator).name)
		name = self._create(self.operator).name
		self._submit(self.operator, name)
		for reason in (None, "", "   "):
			with self.assertRaises(frappe.ValidationError):
				self._review(self.manager, name, approval_status=RETURNED, return_reason=reason)
		self.assertEqual(self._stored(name).approval_status, PENDING)
		self._review(self.manager, name, approval_status=RETURNED, return_reason="Hours too high")
		seen = self._as(self.operator, v1.read_doc, LOG, name)
		self.assertEqual((seen.approval_status, seen.return_reason), (RETURNED, "Hours too high"))
		self.assertEqual(seen.returned_by, self.manager)

	def test_a_return_reason_has_a_length_limit(self):
		name = self._pending_log()
		with self.assertRaises(frappe.ValidationError):
			self._review(self.manager, name, approval_status=RETURNED, return_reason="x" * 501)
		self._review(self.manager, name, approval_status=RETURNED, return_reason="x" * 500)
		self.assertEqual(len(self._stored(name).return_reason), 500)

	def test_manager_approves_and_a_supervisor_cannot(self):
		name = self._pending_log()
		with self.assertRaises(frappe.PermissionError):
			self._review(self.supervisor, name, approval_status="Approved")
		self.assertEqual(self._stored(name).approval_status, PENDING)
		self._review(self.manager, name, approval_status="Approved")
		self.assertEqual(self._stored(name).approval_status, "Approved")

	def test_an_operator_cannot_approve_or_return(self):
		self._operate(self.eq.name, self._employee(self.operator).name)
		name = self._create(self.operator).name
		self._submit(self.operator, name)
		for values in ({"approval_status": "Approved"}, {"approval_status": RETURNED, "return_reason": "x"}):
			with self.assertRaises(frappe.PermissionError):
				self._review(self.operator, name, **values)

	def test_review_actions_follow_the_role(self):
		name = self._pending_log()
		by_user = {
			self.manager: ["approve", "return"],
			self.supervisor: [],  # default mode: a supervisor neither approves nor returns
		}
		for user, expected in by_user.items():
			with self.subTest(user=user):
				answer = self._as(user, mobile_daily_log.get_review_actions, name)
				self.assertEqual(answer["actions"], expected)

	# ---------- the reads ----------
	def test_reads_refuse_a_non_reviewer(self):
		for fn in (
			mobile_daily_log.list_entry_projects,
			mobile_daily_log.list_entry_equipment,
			mobile_daily_log.list_logs_to_review,
		):
			with self.assertRaises(frappe.PermissionError):
				self._as(self.operator, fn)
		with self.assertRaises(frappe.PermissionError):
			self._as(self.operator, mobile_daily_log.get_review_actions, self._pending_log())

	def test_entry_reads_list_any_machine_of_the_permitted_company_only(self):
		projects = self._as(self.supervisor, mobile_daily_log.list_entry_projects)
		self.assertEqual(set(projects), {"rows", "truncated"})
		# the company is the Project's, one row per project
		self.assertEqual(
			[r for r in projects["rows"] if r["project"] == self.project],
			[{"project": self.project, "company": self.company}],
		)
		answer = self._as(self.supervisor, mobile_daily_log.list_entry_equipment, self.project)
		self.assertEqual(set(answer), {"rows", "truncated"})
		self.assertIn(self.eq.name, [r.name for r in answer["rows"]])
		# no permlevel 1 field of Card Equipment (its company) for a Card Supervisor
		self.assertTrue(all("company" not in r for r in answer["rows"]))
		found = self._as(
			self.supervisor, mobile_daily_log.list_entry_equipment, None, self.eq.equipment_name[-6:]
		)
		self.assertEqual([r.name for r in found["rows"]], [self.eq.name])
		# the same machine in another company leaves the supervisor's lists
		frappe.db.set_value("Card Equipment", self.eq.name, "company", self._company_b())
		answer = self._as(self.supervisor, mobile_daily_log.list_entry_equipment, self.project)
		self.assertNotIn(self.eq.name, [r.name for r in answer["rows"]])

	def test_search_text_is_taken_literally(self):
		for txt in ("%", "_", "\\"):
			with self.subTest(txt=txt):
				answer = self._as(self.supervisor, mobile_daily_log.list_entry_equipment, None, txt)
				self.assertEqual(answer["rows"], [])
		answer = self._as(self.supervisor, mobile_daily_log.list_entry_equipment, None, "TEST-CUST-EQ")
		self.assertIn(self.eq.name, [r.name for r in answer["rows"]])

	def test_review_actions_answer_an_unknown_log_like_a_foreign_one(self):
		with self.assertRaises(frappe.PermissionError):
			self._as(self.supervisor, mobile_daily_log.get_review_actions, "CDL-NO-SUCH-LOG")

	def test_logs_to_review_match_the_home_count_and_carry_no_money(self):
		name = self._pending_log()
		answer = self._as(self.manager, mobile_daily_log.list_logs_to_review)
		self.assertIn(name, [r.name for r in answer["rows"]])
		self.assertEqual(money_keys_in(answer), [])
		from card.mobile import daily_logs_to_act_on

		count = self._as(self.manager, daily_logs_to_act_on)
		self.assertEqual(count, len(answer["rows"]))
		# a pending log is not for a supervisor in the default mode
		self.assertEqual(self._as(self.supervisor, mobile_daily_log.list_logs_to_review)["rows"], [])
