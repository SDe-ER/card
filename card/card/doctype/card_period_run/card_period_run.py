# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""FR-147: Card Period Run controller. The rules live in card.gl.period_run; company isolation of the record is the
generic FR-131 scope (card.company_scope, registered in hooks.py for this DocType)."""

import frappe
from frappe.model.document import Document

from card.gl import period_run


class CardPeriodRun(Document):
	def validate(self):
		period_run.prepare_run(self)

	def before_submit(self):
		period_run.record_submitter(self)

	def on_submit(self):
		# FR-210: the month-end rule again where ``flags.ignore_validate`` does not reach (it skips before_submit)
		period_run.check_close_allowed(self)

	def before_update_after_submit(self):
		period_run.check_transition(self)

	def on_update_after_submit(self):
		period_run.check_approval_month(self)

	def before_cancel(self):
		period_run.check_cancel(self)


def on_doctype_update():
	"""One version number per company-month (backs the locked version count of card.gl.period_run)."""
	frappe.db.add_unique(
		"Card Period Run",
		["company", "month", "year", "version"],
		constraint_name="unique_company_month_version",
	)
