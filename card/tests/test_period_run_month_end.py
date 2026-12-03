# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""FR-210 (#367, Owner guardrail): ONE month-end rule for the period close. A Card Period Run is not closed
(submitted) and not approved before its accounting month has ended in Riyadh, from every Desk route, for every role,
System Manager and Administrator included. The rule lives in the controller (``card.approval_period``), next to the
card approval's own; the Card Mobile endpoints reach the same code (see test_mobile_period_runs). A draft may be
prepared and saved before the month ends."""

from unittest.mock import patch

import frappe
from frappe.client import set_value as rest_set_value
from frappe.client import submit as rest_submit

from card.approval_period import ApprovalBeforeMonthEndError
from card.gl import period_gate, period_run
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

	# ---------- every route of the rule (FR-210 review N1) ----------
	def _actors(self):
		"""The two strongest actors: System Manager and Administrator (None = the session's Administrator)."""
		return (self.users["System Manager"], None)

	def _run_as(self, actor, fn, *args, **kwargs):
		return as_user(actor, fn, *args, **kwargs) if actor else fn(*args, **kwargs)

	def test_every_route_refuses_to_close_the_current_month(self):
		from frappe.client import save as rest_save
		from frappe.desk.doctype.bulk_update.bulk_update import submit_cancel_or_update_docs
		from frappe.desk.form.save import savedocs

		name = self._draft_run("09", AFTER_SEPT)
		as_dict = frappe.get_doc(RUN, name).as_dict()
		as_dict.docstatus = 1
		routes = {
			"client.save docstatus 1": lambda: rest_save(frappe.as_json(as_dict)),
			"savedocs Submit": lambda: savedocs(
				frappe.as_json(frappe.get_doc(RUN, name).as_dict()), "Submit"
			),
		}
		for actor in self._actors():
			for label, route in routes.items():
				with self.subTest(route=label, actor=actor), clock(NOW):
					with self.assertRaises(ApprovalBeforeMonthEndError):
						self._run_as(actor, route)
			with self.subTest(route="bulk submit", actor=actor), clock(NOW):
				with patch.object(frappe.db, "commit"), patch.object(frappe.db, "rollback"):
					failed = self._run_as(actor, submit_cancel_or_update_docs, RUN, [name], "submit")
				self.assertEqual(failed, [name])
		self.assertEqual(self._stored(name).docstatus, 0)

	def test_a_rest_insert_with_docstatus_1_is_refused(self):
		from frappe.client import insert as rest_insert

		self._closed_month_card("09", AFTER_SEPT)
		data = {"doctype": RUN, "company": self.company, "month": "09", "year": 2026, "docstatus": 1}
		for actor in self._actors():
			with self.subTest(actor=actor), clock(NOW), self.assertRaises(ApprovalBeforeMonthEndError):
				self._run_as(actor, rest_insert, frappe.as_json(data))
		self.assertFalse(frappe.db.exists(RUN, {"company": self.company, "docstatus": 1}))

	def test_savedocs_update_cannot_approve_early(self):
		from frappe.desk.form.save import savedocs

		name = self._submitted_run("09", AFTER_SEPT)
		doc = frappe.get_doc(RUN, name).as_dict()
		doc.approval_status = period_run.APPROVED
		for actor in self._actors():
			with self.subTest(actor=actor), clock(NOW), self.assertRaises(ApprovalBeforeMonthEndError):
				self._run_as(actor, savedocs, frappe.as_json(doc), "Update")
		self.assertEqual(self._stored(name).approval_status, period_run.PENDING)

	def test_an_amended_draft_is_closed_only_after_the_month(self):
		name = self._submitted_run("09", AFTER_SEPT)
		as_user(self.users["Card Manager"], lambda: frappe.get_doc(RUN, name).cancel())
		copy = frappe.copy_doc(frappe.get_doc(RUN, name))
		copy.docstatus = 0
		copy.amended_from = name
		copy.insert(ignore_permissions=True)
		for actor in self._actors():
			with self.subTest(actor=actor), clock(NOW), self.assertRaises(ApprovalBeforeMonthEndError):
				self._run_as(actor, lambda: frappe.get_doc(RUN, copy.name).submit())
		self.assertEqual(self._stored(copy.name).docstatus, 0)

	# ---------- a flag of a server caller does not skip the rule (review S1) ----------
	def test_ignore_validate_does_not_skip_the_close(self):
		name = self._draft_run("09", AFTER_SEPT)
		frappe.db.savepoint("fr210_close")
		doc = frappe.get_doc(RUN, name)
		doc.flags.ignore_validate = True
		with clock(NOW), self.assertRaises(ApprovalBeforeMonthEndError):
			doc.submit()
		frappe.db.rollback(save_point="fr210_close")
		self.assertEqual(self._stored(name).docstatus, 0)

	def test_ignore_validate_does_not_skip_the_approval(self):
		name = self._submitted_run("09", AFTER_SEPT)
		frappe.db.savepoint("fr210_approve")
		doc = frappe.get_doc(RUN, name)
		doc.approval_status = period_run.APPROVED
		doc.flags.ignore_validate = True
		with clock(NOW), self.assertRaises(ApprovalBeforeMonthEndError):
			doc.save()
		frappe.db.rollback(save_point="fr210_approve")
		self.assertEqual(self._stored(name).approval_status, period_run.PENDING)

	# ---------- an early close is not a valid close (review S2) ----------
	def test_a_run_approved_before_the_month_ended_is_not_a_valid_close(self):
		name = self._submitted_run("09", AFTER_SEPT)
		with clock(AFTER_SEPT):
			as_user(self.users["Accounts Manager"], self._approve, name)
			self.assertEqual(period_run.approved_run(self.company, "09", "2026"), name)
		with clock(NOW):
			run = frappe.get_doc(RUN, name)
			self.assertIsNone(period_run.approved_run(self.company, "09", "2026"))
			self.assertFalse(period_run.run_state(run).approval_valid)
			reason = period_gate.status_refusal(self.company, "09", 2026, run)
			self.assertIn("cannot be closed before the end of its accounting month", reason)
		with clock(AFTER_OCT):
			self.assertEqual(period_run.approved_run(self.company, "09", "2026"), name)
			self.assertIsNone(period_gate.status_refusal(self.company, "09", 2026, frappe.get_doc(RUN, name)))

	def test_an_early_approval_stays_protected_from_a_cancel_by_a_preparer(self):
		name = self._submitted_run("09", AFTER_SEPT)
		with clock(AFTER_SEPT):
			as_user(self.users["Accounts Manager"], self._approve, name)
		with clock(NOW), self.assertRaises(frappe.PermissionError):
			as_user(self.users["Card Manager"], lambda: frappe.get_doc(RUN, name).cancel())
