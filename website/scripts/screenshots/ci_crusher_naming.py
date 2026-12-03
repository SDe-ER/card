"""Fictitious data for the review images of the numbered crusher names and the statement shift column (PR #403).

Run by .github/workflows/docs-screenshots.yml after the other shots, on the CI bench only (a throw-away site with
fictitious data). One rented crusher of the demo supplier gets two submitted monthly cards of October 2026, a day
card and a night card, so the supplier statement shows the Shift column and the equipment name.

The same script runs on code before and after the feature: when Card Equipment Type has the field
numbered_name_prefix, the type "Mobile Crusher" gets the prefix "Crusher No." and the crusher is saved without a
name (it takes "Crusher No. 1"); without the field the crusher is named by hand "Crusher 1", as before.
"""

import frappe

COMPANY = "Example Contracting Co."
SUPPLIER = "Desert Equipment Rentals"
PROJECT = "Valley Road Upgrade"
CRUSHER_TYPE = "Mobile Crusher"


def _days(hours):
	return [
		{"operation_date": f"2026-10-{day:02d}", "day_status": "عمل", "working_hours": hours}
		for day in range(1, 9)
	]


def seed():
	project = frappe.db.get_value("Project", {"project_name": PROJECT}, "name")
	if not (
		project
		and frappe.db.exists("Supplier", SUPPLIER)
		and frappe.db.exists("Card Equipment Type", CRUSHER_TYPE)
	):
		print("CRUSHER_SKIPPED no demo project, supplier or crusher type")
		return
	numbered = frappe.get_meta("Card Equipment Type").has_field("numbered_name_prefix")
	if numbered:
		frappe.db.set_value("Card Equipment Type", CRUSHER_TYPE, "numbered_name_prefix", "Crusher No.")
	crusher = frappe.get_doc(
		{
			"doctype": "Card Equipment",
			"company": COMPANY,
			"ownership": "إيجار",
			"rental_direction": "مستأجَرة من مورد",
			"equipment_type": CRUSHER_TYPE,
			"equipment_name": "" if numbered else "Crusher 1",
			"supplier": SUPPLIER,
			"rate_type": "باليوم",
			"rate": 2200,
			"operator_on": "المؤجر",
			"الوقود_على": "الشركة",
			"plate_no": "CR-9001",
			"meter_type": "ساعات",
			"daily_hours": 10,
			"status": "نشطة",
		}
	).insert()
	frappe.get_doc(
		{
			"doctype": "Card Equipment Assignment",
			"equipment": crusher.name,
			"project": project,
			"from_date": "2026-09-05",
			"site_location": "Valley Road Site",
			"cost_center": frappe.get_cached_value("Company", COMPANY, "cost_center"),
		}
	).insert()
	for shift, hours in (("نهاري", 10), ("ليلي", 8)):
		card = frappe.get_doc(
			{
				"doctype": "Card Monthly Card",
				"company": COMPANY,
				"equipment": crusher.name,
				"project": project,
				"month": "10",
				"year": 2026,
				"shift": shift,
				"days": _days(hours),
			}
		).insert()
		card.submit()
	frappe.db.commit()  # nosemgrep: frappe-manual-commit -- standalone CI bootstrap run outside a request
	print("CRUSHER_DONE", crusher.name, frappe.db.get_value("Card Equipment", crusher.name, "equipment_name"))


seed()
