# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""FR-141 (#41): a dated rate agreement. The rules live in card.agreements. FR-206: a monthly card reads
the customer terms of an agreement that carries a customer rate type."""

from frappe.model.document import Document

from card.agreements import release_draft_cards, validate_agreement, validate_end_date_change


class CardRateAgreement(Document):
	def validate(self):
		validate_agreement(self)

	def before_update_after_submit(self):
		validate_end_date_change(self)

	def on_cancel(self):
		release_draft_cards(self)
