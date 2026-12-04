"""Owner 2026-12-02: every crusher shows as "Crusher No. N". The rule is the name prefix of the
equipment type (Card Equipment Type.numbered_name_prefix). This patch sets "Crusher No." on the
type "كسارة" when the site has that type and its prefix is empty. A site without the type, or
with a prefix already set, is not changed. No equipment is renamed here."""

import frappe

CRUSHER_TYPE = "كسارة"
CRUSHER_PREFIX = "Crusher No."


def execute():
	frappe.reload_doc("card", "doctype", "card_equipment_type")
	if not frappe.db.exists("Card Equipment Type", CRUSHER_TYPE):
		return
	if frappe.db.get_value("Card Equipment Type", CRUSHER_TYPE, "numbered_name_prefix"):
		return
	frappe.db.set_value(
		"Card Equipment Type", CRUSHER_TYPE, "numbered_name_prefix", CRUSHER_PREFIX, update_modified=False
	)
