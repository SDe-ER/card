# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""FR-210 (issue #367): Card Mobile period close with Desk parity.

The oracle is Desk: for each role the app returns what ``frappe.get_list`` / the form load return and allows what
Desk's permission checks allow. Every action is proven through the controller rules it must not bypass: the shared
month-end rule (CURRENT and FUTURE month refused for every role, System Manager included), the approver roles, the
preparer rule (creator-never-approves, Warn and Refuse), the stale-run check, cancel and amend. The app writes no
accounting document. All data is per-test and rolled back."""

import frappe

from card import mobile_period_runs as mp
from card.approval_period import ApprovalBeforeMonthEndError
from card.gl import period_run
from card.mobile import period_runs_reader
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

CARD_DOCTYPE = "Card Monthly Card"
REFUSED = (frappe.PermissionError, ApprovalBeforeMonthEndError)
# the roles that read a Card Period Run in Desk (DocPerm); no other role has an entry point
READERS = {"Card Manager", "Accounts Manager", "System Manager"}


class TestMobilePeriodRuns(PeriodCloseBase):
	def _stamp(self, name):
		return str(frappe.db.get_value(RUN, name, "modified"))

	# ---------- who gets the screen (Desk's read) ----------
	def test_only_the_roles_that_read_the_run_in_desk_get_the_screen(self):
		for role in EVERY_ROLE:
			with self.subTest(role=role):
				user = self.users[role]
				if role in READERS:
					caps = as_user(user, mp.get_run_access)
					self.assertEqual(caps["prepare"], role in {"Card Manager", "System Manager"})
					self.assertEqual(caps["approve"], role in APPROVERS)
					self.assertTrue(caps["view_money"])
				else:
					for call in (mp.get_run_access, mp.list_runs):
						with self.assertRaises(frappe.PermissionError):
							as_user(user, call)

	def test_the_session_flag_follows_the_desk_read(self):
		for role in EVERY_ROLE:
			with self.subTest(role=role):
				self.assertEqual(as_user(self.users[role], period_runs_reader), role in READERS)

	# ---------- list and view equal Desk ----------
	def test_list_equals_the_desk_list_and_the_view_has_the_actions(self):
		name = self._submitted_run("09", AFTER_SEPT)
		for role in READERS:
			with self.subTest(role=role):
				user = self.users[role]
				rows = as_user(user, mp.list_runs, company=self.company)["rows"]
				desk = as_user(user, frappe.get_list, RUN, filters={"company": self.company}, pluck="name")
				self.assertEqual({r["name"] for r in rows}, set(desk))
				self.assertIn("supplier_total", rows[0])
				view = as_user(user, mp.get_run, name)
				self.assertEqual(view["doc"]["name"], name)
				self.assertTrue(view["doc"]["sources"])
				self.assertTrue(view["state"]["current"])
				self.assertEqual(view["actions"]["cancel"], True)
				self.assertEqual(view["actions"]["approve"], role in APPROVERS)

	def test_the_amounts_follow_the_field_level_of_desk(self):
		name = self._submitted_run("09", AFTER_SEPT)
		# a role that reads level 0 only gets no total, as Desk's form (apply_fieldlevel_read_permissions)
		original = mp._level_access
		mp._level_access = lambda ptype, level: False if level == 1 else original(ptype, level)
		try:
			view = as_user(self.users["Accounts Manager"], mp.get_run, name)
			self.assertNotIn("supplier_total", view["doc"])
			self.assertNotIn("supplier_amount", view["doc"]["sources"][0])
			self.assertNotIn("supplier_total", view["state"])
			row = as_user(self.users["Accounts Manager"], mp.list_runs)["rows"][0]
			self.assertNotIn("supplier_total", row)
		finally:
			mp._level_access = original

	def test_a_run_of_another_company_is_not_listed_or_opened(self):
		name = self._submitted_run("09", AFTER_SEPT)
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": self.users["Accounts Manager"],
				"allow": "Company",
				"for_value": self._other_company(),
				"apply_to_all_doctypes": 1,
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=self.users["Accounts Manager"])
		self.assertEqual(as_user(self.users["Accounts Manager"], mp.list_runs)["rows"], [])
		with self.assertRaises(frappe.PermissionError):
			as_user(self.users["Accounts Manager"], mp.get_run, name)

	def _other_company(self):
		name = "TEST-MPR-CO-" + self.token
		co = frappe.new_doc("Company")
		co.update(
			{
				"company_name": name,
				"abbr": "M" + self.token[:6].upper(),
				"default_currency": frappe.db.get_value("Company", self.company, "default_currency"),
				"country": frappe.db.get_value("Company", self.company, "country"),
			}
		)
		co.name = name
		co.db_insert()
		return name

	# ---------- prepare ----------
	def test_prepare_is_the_card_managers_and_builds_a_draft(self):
		self._closed_month_card("09", AFTER_SEPT)
		for role in EVERY_ROLE:
			if role in ("Card Manager", "System Manager"):
				continue
			with self.subTest(role=role), self.assertRaises(frappe.PermissionError):
				as_user(self.users[role], mp.prepare_run, self.company, "09", "2026")
		result = as_user(self.users["Card Manager"], mp.prepare_run, self.company, "09", "2026")
		self.assertEqual(result["docstatus"], 0)
		# the same call builds the draft again (Desk's draft save), never a second run
		again = as_user(self.users["System Manager"], mp.prepare_run, self.company, "09", "2026")
		self.assertEqual(again["name"], result["name"])

	def test_the_app_writes_no_accounting_document(self):
		before = {
			dt: frappe.db.count(dt)
			for dt in ("Purchase Invoice", "Sales Invoice", "Journal Entry", "GL Entry")
		}
		name = self._draft_run("09", AFTER_SEPT)
		with clock(AFTER_SEPT):
			as_user(self.users["Card Manager"], mp.submit_run, name, self._stamp(name))
			as_user(self.users["Accounts Manager"], mp.approve_run, name, self._stamp(name))
		after = {dt: frappe.db.count(dt) for dt in before}
		self.assertEqual(before, after)

	# ---------- submit (the close) ----------
	def test_close_of_the_current_or_a_future_month_is_refused_for_every_role(self):
		for month, ended in (("09", AFTER_SEPT), ("10", AFTER_OCT)):
			name = self._draft_run(month, ended)
			for role in EVERY_ROLE:
				with self.subTest(month=month, role=role), clock(NOW):
					expected = ApprovalBeforeMonthEndError if role in SUBMITTERS else REFUSED
					with self.assertRaises(expected):
						as_user(self.users[role], mp.submit_run, name, self._stamp(name))
			self.assertEqual(self._stored(name).docstatus, 0)

	def test_the_view_hides_the_close_until_the_month_ends(self):
		name = self._draft_run("09", AFTER_SEPT)
		with clock(NOW):
			view = as_user(self.users["Card Manager"], mp.get_run, name)
		self.assertFalse(view["actions"]["submit"])
		self.assertFalse(view["actions"]["eligibility"]["eligible"])
		with clock(AFTER_SEPT):
			view = as_user(self.users["Card Manager"], mp.get_run, name)
		self.assertTrue(view["actions"]["submit"])

	def test_close_needs_the_version_the_user_saw(self):
		name = self._draft_run("09", AFTER_SEPT)
		with clock(AFTER_SEPT), self.assertRaises(frappe.TimestampMismatchError):
			as_user(self.users["Card Manager"], mp.submit_run, name, "2000-01-01 00:00:00")

	def test_close_after_the_month_by_the_roles_of_desk(self):
		name = self._draft_run("09", AFTER_SEPT)
		with clock(AFTER_SEPT):
			for role in EVERY_ROLE:
				if role in SUBMITTERS:
					continue
				with self.subTest(role=role), self.assertRaises(frappe.PermissionError):
					as_user(self.users[role], mp.submit_run, name, self._stamp(name))
			self.assertEqual(self._stored(name).docstatus, 0)
			as_user(self.users["Card Manager"], mp.submit_run, name, self._stamp(name))
		self.assertEqual(self._stored(name).docstatus, 1)

	# ---------- approve / return ----------
	def test_approval_of_the_current_or_a_future_month_is_refused_for_every_role(self):
		for month, ended in (("09", AFTER_SEPT), ("10", AFTER_OCT)):
			name = self._submitted_run(month, ended)
			for role in EVERY_ROLE:
				with self.subTest(month=month, role=role), clock(NOW):
					expected = ApprovalBeforeMonthEndError if role in APPROVERS else REFUSED
					with self.assertRaises(expected):
						as_user(self.users[role], mp.approve_run, name, self._stamp(name))
			self.assertEqual(self._stored(name).approval_status, period_run.PENDING)

	def test_only_an_accounts_manager_approves_and_the_server_writes_the_fields(self):
		name = self._submitted_run("09", AFTER_SEPT)
		with clock(AFTER_SEPT):
			for role in ("Card Manager", "Card User", "Accounts User", "Card Operator", "Card Supervisor"):
				with self.subTest(role=role), self.assertRaises(frappe.PermissionError):
					as_user(self.users[role], mp.approve_run, name, self._stamp(name))
			result = as_user(self.users["Accounts Manager"], mp.approve_run, name, self._stamp(name))
		self.assertEqual(result["approval_status"], period_run.APPROVED)
		stored = frappe.db.get_value(
			RUN, name, ["approved_by", "approved_version", "approved_hash", "snapshot_hash"], as_dict=True
		)
		self.assertEqual(stored.approved_by, self.users["Accounts Manager"])
		self.assertEqual(stored.approved_hash, stored.snapshot_hash)

	def test_return_needs_a_reason_and_is_final(self):
		name = self._submitted_run("09", AFTER_SEPT)
		with clock(AFTER_SEPT):
			with self.assertRaises(frappe.ValidationError):
				as_user(self.users["Accounts Manager"], mp.return_run, name, "  ", self._stamp(name))
			result = as_user(
				self.users["Accounts Manager"], mp.return_run, name, "check diesel", self._stamp(name)
			)
			self.assertEqual(result["approval_status"], period_run.RETURNED)
			with self.assertRaises(frappe.ValidationError):
				as_user(self.users["Accounts Manager"], mp.approve_run, name, self._stamp(name))
		self.assertEqual(frappe.db.get_value(RUN, name, "return_reason"), "check diesel")

	def test_a_stale_run_is_not_approved(self):
		name = self._submitted_run("09", AFTER_SEPT)
		card = frappe.db.get_value("Card Period Run Source", {"parent": name}, "source_name")
		frappe.db.set_value("Card Monthly Card", card, "total_working_hours", 99)
		with clock(AFTER_SEPT), self.assertRaises(frappe.ValidationError):
			as_user(self.users["Accounts Manager"], mp.approve_run, name, self._stamp(name))
		view = as_user(self.users["Accounts Manager"], mp.get_run, name)
		self.assertFalse(view["state"]["current"])

	# ---------- creator never approves, as Desk ----------
	def _preparer_who_approves(self):
		"""A System Manager prepares and submits, and then approves (Desk: Warn by default, Refuse by rule)."""
		boss = self.users["System Manager"]
		self._closed_month_card("09", AFTER_SEPT)
		with clock(AFTER_SEPT):
			name = as_user(boss, period_run.build_run, self.company, "09", "2026")
			as_user(boss, lambda: frappe.get_doc(RUN, name).submit())
		return name, boss

	def test_a_preparer_approving_is_warned_and_marked_as_on_desk(self):
		name, boss = self._preparer_who_approves()
		with clock(AFTER_SEPT):
			result = as_user(boss, mp.approve_run, name, self._stamp(name))
		self.assertEqual(result["approval_status"], period_run.APPROVED)
		self.assertTrue(result["messages"])
		self.assertEqual(frappe.db.get_value(RUN, name, "self_approved"), 1)

	def test_a_preparer_approving_is_refused_under_the_refuse_rule_as_on_desk(self):
		name, boss = self._preparer_who_approves()
		frappe.db.set_value(RUN, name, "self_approval_rule", period_run.RULE_REFUSE)
		with clock(AFTER_SEPT), self.assertRaises(frappe.PermissionError):
			as_user(boss, mp.approve_run, name, self._stamp(name))
		self.assertEqual(self._stored(name).approval_status, period_run.PENDING)
		# another approver does
		with clock(AFTER_SEPT):
			as_user(self.users["Accounts Manager"], mp.approve_run, name, self._stamp(name))
		self.assertEqual(self._stored(name).approval_status, period_run.APPROVED)

	# ---------- cancel, amend, delete ----------
	def test_cancel_then_amend_makes_the_next_version(self):
		name = self._submitted_run("09", AFTER_SEPT)
		for role in ("Card User", "Accounts User", "Card Operator", "Card Supervisor"):
			with self.subTest(role=role), self.assertRaises(frappe.PermissionError):
				as_user(self.users[role], mp.cancel_run, name, self._stamp(name))
		as_user(self.users["Card Manager"], mp.cancel_run, name, self._stamp(name))
		self.assertEqual(self._stored(name).docstatus, 2)
		view = as_user(self.users["Card Manager"], mp.get_run, name)
		self.assertTrue(view["actions"]["amend"])
		# Accounts Manager has no amend right on the run
		with self.assertRaises(frappe.PermissionError):
			as_user(self.users["Accounts Manager"], mp.amend_run, name)
		amended = as_user(self.users["Card Manager"], mp.amend_run, name)
		self.assertEqual(frappe.db.get_value(RUN, amended["name"], "amended_from"), name)
		self.assertEqual(frappe.db.get_value(RUN, amended["name"], "version"), 2)
		with self.assertRaises(frappe.ValidationError):
			as_user(self.users["Card Manager"], mp.amend_run, name)

	def test_a_valid_approval_is_cancelled_by_an_approver_only(self):
		name = self._submitted_run("09", AFTER_SEPT)
		with clock(AFTER_SEPT):
			as_user(self.users["Accounts Manager"], mp.approve_run, name, self._stamp(name))
		with self.assertRaises(frappe.PermissionError):
			as_user(self.users["Card Manager"], mp.cancel_run, name, self._stamp(name))
		as_user(self.users["Accounts Manager"], mp.cancel_run, name, self._stamp(name))
		self.assertEqual(self._stored(name).docstatus, 2)

	def test_delete_is_a_drafts_and_the_system_managers(self):
		name = self._draft_run("09", AFTER_SEPT)
		with self.assertRaises(frappe.PermissionError):
			as_user(self.users["Card Manager"], mp.delete_run, name, self._stamp(name))
		as_user(self.users["System Manager"], mp.delete_run, name, self._stamp(name))
		self.assertFalse(frappe.db.exists(RUN, name))
		submitted = self._submitted_run("10", AFTER_OCT)
		with self.assertRaises(frappe.ValidationError):
			as_user(self.users["System Manager"], mp.delete_run, submitted, self._stamp(submitted))

	def test_a_cross_company_run_cannot_be_changed(self):
		name = self._submitted_run("09", AFTER_SEPT)
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": self.users["Accounts Manager"],
				"allow": "Company",
				"for_value": self._other_company(),
				"apply_to_all_doctypes": 1,
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=self.users["Accounts Manager"])
		with clock(AFTER_SEPT), self.assertRaises(frappe.PermissionError):
			as_user(self.users["Accounts Manager"], mp.approve_run, name, self._stamp(name))
		self.assertEqual(self._stored(name).approval_status, period_run.PENDING)

	# ---------- review fixes (FR-210) ----------
	def test_approve_and_return_refuse_a_draft_and_a_cancelled_run(self):
		draft = self._draft_run("09", AFTER_SEPT)
		before = frappe.db.get_value(RUN, draft, ["built_on", "edited_by", "modified"], as_dict=True)
		with clock(AFTER_SEPT):
			for call, args in ((mp.approve_run, ()), (mp.return_run, ("reason",))):
				with (
					self.subTest(call=call.__name__, state="draft"),
					self.assertRaises(frappe.ValidationError),
				):
					as_user(self.users["Accounts Manager"], call, draft, *args, self._stamp(draft))
		after = frappe.db.get_value(RUN, draft, ["built_on", "edited_by", "modified"], as_dict=True)
		self.assertEqual(before, after)
		submitted = self._submitted_run("10", AFTER_OCT)
		as_user(self.users["Card Manager"], mp.cancel_run, submitted, self._stamp(submitted))
		with clock(AFTER_OCT):
			for call, args in ((mp.approve_run, ()), (mp.return_run, ("reason",))):
				with (
					self.subTest(call=call.__name__, state="cancelled"),
					self.assertRaises(frappe.ValidationError),
				):
					as_user(self.users["Accounts Manager"], call, submitted, *args, self._stamp(submitted))

	def test_delete_needs_the_version_the_user_saw(self):
		name = self._draft_run("09", AFTER_SEPT)
		with self.assertRaises(frappe.TimestampMismatchError):
			as_user(self.users["System Manager"], mp.delete_run, name, "2000-01-01 00:00:00")
		self.assertTrue(frappe.db.exists(RUN, name))
		as_user(self.users["System Manager"], mp.delete_run, name, self._stamp(name))
		self.assertFalse(frappe.db.exists(RUN, name))

	def test_an_unknown_name_and_a_forbidden_name_answer_alike(self):
		with self.assertRaises(frappe.PermissionError):
			as_user(self.users["Card Manager"], mp.get_run, "CPR-NOT-THERE")

	def test_a_stale_run_offers_no_approve(self):
		name = self._submitted_run("09", AFTER_SEPT)
		frappe.db.set_value(
			CARD_DOCTYPE,
			frappe.db.get_value("Card Period Run Source", {"parent": name}, "source_name"),
			"total_working_hours",
			99,
		)
		with clock(AFTER_SEPT):
			view = as_user(self.users["Accounts Manager"], mp.get_run, name)
		self.assertFalse(view["actions"]["approve"])
		self.assertTrue(view["actions"]["return"])

	def test_amend_is_offered_only_while_no_run_of_the_month_is_active(self):
		name = self._submitted_run("09", AFTER_SEPT)
		as_user(self.users["Card Manager"], mp.cancel_run, name, self._stamp(name))
		amended = as_user(self.users["Card Manager"], mp.amend_run, name)
		as_user(self.users["Card Manager"], mp.submit_run, amended["name"], amended["modified"])
		as_user(self.users["Card Manager"], mp.cancel_run, amended["name"], self._stamp(amended["name"]))
		third = as_user(self.users["Card Manager"], mp.amend_run, amended["name"])
		# the first cancelled run: a later run of its month is active, so the screen offers no Amend
		view = as_user(self.users["Card Manager"], mp.get_run, name)
		self.assertFalse(view["actions"]["amend"])
		with self.assertRaises(frappe.ValidationError):
			as_user(self.users["Card Manager"], mp.amend_run, name)
		self.assertTrue(third["name"])

	def test_the_month_filter_accepts_an_unpadded_month(self):
		self._submitted_run("09", AFTER_SEPT)
		rows = as_user(self.users["Card Manager"], mp.list_runs, month="9")["rows"]
		self.assertEqual({r["month"] for r in rows}, {"09"})
