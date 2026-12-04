"""Owner 2026-12-02: a submitted monthly card keeps the equipment name it copied when it was
saved. After the crushers were named "Crusher No. N", their submitted cards still showed the
old names. This patch writes the current name of a numbered equipment on its submitted cards.

Only the display field ``equipment_name`` is written, directly (no save, no submit, no
workflow, no accounting document). Each change is recorded as a Version of the card, as a
normal edit would be. Cards of equipment without a numbered name are not touched. Idempotent:
a second run finds no card to change."""

import frappe

from card.numbered_name import TYPE_PREFIX_FIELD, number_of


def execute():
	frappe.reload_doc("card", "doctype", "card_equipment_type")
	# a prefix of blanks is no prefix, as in the controller (card.numbered_name.numbered_prefix)
	prefixes = {
		row.name: row.get(TYPE_PREFIX_FIELD).strip()
		for row in frappe.get_all(
			"Card Equipment Type",
			filters={TYPE_PREFIX_FIELD: ["is", "set"]},
			fields=["name", TYPE_PREFIX_FIELD],
		)
		if row.get(TYPE_PREFIX_FIELD).strip()
	}
	changed = []
	for equipment in frappe.get_all(
		"Card Equipment",
		filters={"equipment_type": ["in", list(prefixes) or [""]]},
		fields=["name", "equipment_name", "equipment_type"],
		order_by="name asc",
	):
		if number_of(equipment.equipment_name, prefixes[equipment.equipment_type]) is None:
			continue
		for card in frappe.get_all(
			"Card Monthly Card",
			filters={"equipment": equipment.name, "docstatus": 1},
			fields=["name", "equipment_name"],
			order_by="name asc",
		):
			if card.equipment_name == equipment.equipment_name:
				continue
			frappe.db.set_value(
				"Card Monthly Card",
				card.name,
				"equipment_name",
				equipment.equipment_name,
				update_modified=False,
			)
			_record_version(card.name, card.equipment_name, equipment.equipment_name)
			changed.append((card.name, equipment.name, card.equipment_name, equipment.equipment_name))
	# the log carries the count and the card IDs only: names of equipment stay out of deploy logs (the old and
	# the new name are in the Version of each card)
	for card, *_rest in changed:
		print(f"card {card}: equipment name refreshed")
	print(f"submitted cards updated: {len(changed)}")
	return changed


def _record_version(card, old, new):
	frappe.get_doc(
		{
			"doctype": "Version",
			"ref_doctype": "Card Monthly Card",
			"docname": card,
			"data": frappe.as_json(
				{"added": [], "changed": [["equipment_name", old, new]], "removed": [], "row_changed": []}
			),
		}
	).insert(ignore_permissions=True)
