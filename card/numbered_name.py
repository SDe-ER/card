# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Numbered equipment names (Owner 2026-12-02): an equipment type may carry a name
prefix (Card Equipment Type.numbered_name_prefix, for example "Crusher No."). Every
equipment of such a type is named "<prefix> N". N is unique in the company; a new
equipment takes the highest N of the company plus one. The name is plain data: it is
never translated and shows the same in every language.

The functions here only read; the Card Equipment controller applies the rule."""

import re

import frappe
from frappe.utils import cstr

TYPE_PREFIX_FIELD = "numbered_name_prefix"


def numbered_prefix(equipment_type):
	"""The name prefix of the equipment type, or None when the type is not numbered."""
	if not equipment_type or not frappe.get_meta("Card Equipment Type").has_field(TYPE_PREFIX_FIELD):
		return None
	prefix = frappe.db.get_value("Card Equipment Type", equipment_type, TYPE_PREFIX_FIELD)
	return cstr(prefix).strip() or None


def number_of(name, prefix):
	"""N of the name "<prefix> N", or None when the name is not a numbered name of this prefix."""
	match = re.fullmatch(re.escape(prefix) + r"\s*(\d+)", cstr(name).strip())
	return int(match.group(1)) if match else None


def numbered_name(prefix, number):
	return f"{prefix} {number}"


def used_numbers(company, prefix, exclude=None, for_update=False):
	"""{N: equipment} of every equipment of the company named "<prefix> N". Read without the
	user's permissions: a number is taken also when the user cannot read its equipment.
	``for_update`` makes it a locking read: a save that waited for the company lock then sees
	the rows the save before it committed (a plain read would use its older snapshot)."""
	like = prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
	equipment = frappe.qb.DocType("Card Equipment")
	query = (
		frappe.qb.from_(equipment)
		.select(equipment.name, equipment.equipment_name)
		.where(equipment.company == company)
		.where(equipment.equipment_name.like(like))
		.where(equipment.name != (exclude or ""))
		.orderby(equipment.creation)
	)
	if for_update:
		query = query.for_update()
	used = {}
	for row in query.run(as_dict=True):
		number = number_of(row.equipment_name, prefix)
		if number is not None:
			used.setdefault(number, row.name)
	return used
