# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE

import frappe
from frappe import _
from frappe.model.document import Document

from card.whatsapp_intake import digits


class WhatsAppIntakeSender(Document):
	def autoname(self):
		self.phone = digits(self.phone)
		self.name = self.phone

	def validate(self):
		self.phone = digits(self.phone)
		if not self.phone:
			frappe.throw(_("Enter the phone number with its country code, digits only."))
		if self.supplier and frappe.db.get_value("Supplier", self.supplier, "disabled"):
			frappe.throw(_("Supplier {0} is disabled.").format(self.supplier))
		kinds = [row.item_kind for row in self.rates]
		if len(kinds) != len(set(kinds)):
			frappe.throw(_("Each item kind has one rate row."))
