# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Shared builders of the period close tests (FR-210): Desk path (test_period_run_month_end) and Card Mobile
(test_mobile_period_runs). Not collected by the runner (no test_* methods).

The Riyadh business date is frozen with ``card.approval_period.riyadh_today`` (the month-end rule's only clock):
``NOW`` is in September 2026, so September is the CURRENT month and October the FUTURE month; ``AFTER_SEPT`` and
``AFTER_OCT`` are the first days on which those months have ended (cards and runs are built then)."""

from datetime import date
from unittest.mock import patch

import frappe

from card.gl import period_run
from card.tests.test_controllers import _days
from card.tests.test_customer import _CustomerCardsBase

RUN = "Card Period Run"
CARD = "Card Monthly Card"
NOW = date(2026, 9, 15)
AFTER_SEPT = date(2026, 10, 1)
AFTER_OCT = date(2026, 11, 1)
YEAR = 2026
EVERY_ROLE = (
	"Card Operator",
	"Card User",
	"Card Supervisor",
	"Card Manager",
	"Accounts User",
	"Accounts Manager",
	"System Manager",
)
# the roles of the Desk form: prepare and submit by Card Manager, approve by Accounts Manager, both by System Manager
SUBMITTERS = {"Card Manager", "Accounts Manager", "System Manager"}
APPROVERS = {"Accounts Manager", "System Manager"}


def clock(day):
	return patch("card.approval_period.riyadh_today", return_value=day)


def as_user(user, fn, *args, **kwargs):
	frappe.set_user(user)
	try:
		return fn(*args, **kwargs)
	finally:
		frappe.set_user("Administrator")


class PeriodCloseBase(_CustomerCardsBase):
	def setUp(self):
		super().setUp()
		self.users = {role: self._user(role) for role in EVERY_ROLE}

	def tearDown(self):
		frappe.set_user("Administrator")
		super().tearDown()

	def _user(self, role):
		email = f"pc-{role.lower().replace(' ', '')}-{frappe.generate_hash(length=6)}@example.com"
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": "FR-210 " + role,
				"send_welcome_email": 0,
				"roles": [{"role": role}],
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=email)
		return email

	def _closed_month_card(self, month, ended):
		"""A submitted rented-in card of ``month`` (submitted on ``ended``, a day after the month's end)."""
		card = frappe.new_doc(CARD)
		card.update(
			{
				"equipment": self._equipment().name,
				"project": self.project,
				"shift": "نهاري",
				"month": month,
				"year": YEAR,
			}
		)
		for row in _days([8, 8], year=YEAR, month=int(month)):
			card.append("days", row)
		card.insert(ignore_permissions=True)
		with clock(ended):
			card.submit()
		return card.name

	def _draft_run(self, month="09", ended=AFTER_SEPT):
		"""A draft run of ``month`` of the test company, built as a Card Manager (the month's card exists)."""
		self._closed_month_card(month, ended)
		with clock(ended):
			return as_user(self.users["Card Manager"], period_run.build_run, self.company, month, str(YEAR))

	def _submitted_run(self, month="09", ended=AFTER_SEPT):
		"""A submitted, pending run of ``month`` (closed on ``ended``, after the month, as the rule requires)."""
		name = self._draft_run(month, ended)
		with clock(ended):
			as_user(self.users["Card Manager"], lambda: frappe.get_doc(RUN, name).submit())
		return name

	def _stored(self, name):
		return frappe.db.get_value(RUN, name, ["docstatus", "approval_status"], as_dict=True)
