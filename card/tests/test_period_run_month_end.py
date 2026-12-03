# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""FR-210 (#367, Owner guardrail): ONE month-end rule for the period close. A Card Period Run is not closed
(submitted) and not approved before its accounting month has ended in Riyadh, from every Desk route, for every role,
System Manager and Administrator included. The rule lives in the controller (``card.approval_period``), next to the
card approval's own; the Card Mobile endpoints reach the same code (see test_mobile_period_runs). A draft may be
prepared and saved before the month ends."""

import frappe
from frappe.client import set_value as rest_set_value
from frappe.client import submit as rest_submit

from card.approval_period import ApprovalBeforeMonthEndError
from card.gl import period_run
from card.tests.period_close import (
	AFTER_OCT,
	AFTER_SEPT,
	APPROVERS,
	EVERY_ROLE,
	NOW,
	RUN,
	SUBMITTERS,
	PeriodCloseBase,
	as_user,
	clock,
)

REFUSED = (frappe.PermissionError, ApprovalBeforeMonthEndError)


class TestPeriodRunMonthEnd(PeriodCloseBase):
	# ---------- submit (the close) ----------
	def _assert_close_refused(self, name):
		for role in EVERY_ROLE:
			with self.subTest(role=role), clock(NOW):
				expected = ApprovalBeforeMonthEndError if role in SUBMITTERS else REFUSED
				with self.assertRaises(expected):
					as_user(self.users[role], lambda: frappe.get_doc(RUN, name).submit())
		with self.subTest(role="Administrator"), clock(NOW):
			with self.assertRaises(ApprovalBeforeMonthEndError):
				frappe.get_doc(RUN, name).submit()
		self.assertEqual(self._stored(name).docstatus, 0)

	def test_closing_the_current_month_is_refused_for_every_role(self):
		self._assert_close_refused(self._draft_run("09", AFTER_SEPT))

	def test_closing_a_future_month_is_refused_for_every_role(self):
		self._assert_close_refused(self._draft_run("10", AFTER_OCT))

	def test_the_rest_submit_route_is_refused_too(self):
		name = self._draft_run("09", AFTER_SEPT)
		with clock(NOW), self.assertRaises(ApprovalBeforeMonthEndError):
			as_user(self.users["System Manager"], rest_submit, frappe.get_doc(RUN, name).as_json())
		self.assertEqual(self._stored(name).docstatus, 0)

	def test_a_draft_is_prepared_and_saved_before_the_month_ends(self):
		self._closed_month_card("09", AFTER_SEPT)
		with clock(NOW):
			name = as_user(self.users["Card Manager"], period_run.build_run, self.company, "09", "2026")
			as_user(self.users["Card Manager"], lambda: frappe.get_doc(RUN, name).save())
		self.assertEqual(self._stored(name).docstatus, 0)

	def test_the_month_closes_once_it_has_ended(self):
		name = self._draft_run("09", AFTER_SEPT)
		with clock(AFTER_SEPT):
			as_user(self.users["Card Manager"], lambda: frappe.get_doc(RUN, name).submit())
		self.assertEqual(self._stored(name).docstatus, 1)

	# ---------- approve (the close of a submitted run) ----------
	def _approve(self, name):
		doc = frappe.get_doc(RUN, name)
		doc.approval_status = period_run.APPROVED
		doc.save()

	def _assert_approval_refused(self, name):
		for role in EVERY_ROLE:
			with self.subTest(role=role), clock(NOW):
				expected = ApprovalBeforeMonthEndError if role in APPROVERS else REFUSED
				with self.assertRaises(expected):
					as_user(self.users[role], self._approve, name)
		with self.subTest(role="Administrator"), clock(NOW):
			with self.assertRaises(ApprovalBeforeMonthEndError):
				self._approve(name)
		self.assertEqual(self._stored(name).approval_status, period_run.PENDING)

	def test_approving_a_run_of_the_current_month_is_refused_for_every_role(self):
		# a run closed on a later date (a run submitted before the rule existed), looked at inside the month
		self._assert_approval_refused(self._submitted_run("09", AFTER_SEPT))

	def test_approving_a_run_of_a_future_month_is_refused_for_every_role(self):
		self._assert_approval_refused(self._submitted_run("10", AFTER_OCT))

	def test_the_rest_set_value_route_cannot_approve_early(self):
		name = self._submitted_run("09", AFTER_SEPT)
		with clock(NOW), self.assertRaises(ApprovalBeforeMonthEndError):
			as_user(
				self.users["System Manager"],
				rest_set_value,
				RUN,
				name,
				"approval_status",
				period_run.APPROVED,
			)
		self.assertEqual(self._stored(name).approval_status, period_run.PENDING)

	def test_an_ended_month_is_approved_by_an_accounts_manager(self):
		name = self._submitted_run("09", AFTER_SEPT)
		with clock(AFTER_SEPT):
			as_user(self.users["Accounts Manager"], self._approve, name)
		self.assertEqual(self._stored(name).approval_status, period_run.APPROVED)

	def test_return_is_not_a_close_and_is_not_held_by_the_month(self):
		name = self._submitted_run("09", AFTER_SEPT)

		def go():
			doc = frappe.get_doc(RUN, name)
			doc.approval_status = period_run.RETURNED
			doc.return_reason = "check the diesel"
			doc.save()

		with clock(NOW):
			as_user(self.users["Accounts Manager"], go)
		self.assertEqual(self._stored(name).approval_status, period_run.RETURNED)
