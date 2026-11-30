"""Fictitious diesel data for the Card Mobile diesel screen (issue #361).

Run by .github/workflows/docs-screenshots.yml after the other shots, on the CI bench only.

The machine EX-01 gets a standard of 28 L/h and a tank of 900 L, 30 operating hours on the last three days (one
submitted monthly card) and two submitted fills of 480 L, so its actual burn is 32 L/h, +14.3 % against the
standard: above the default threshold of 10 %, so the warning shows. One more fill of 300 L stays a draft, to show
the draft badge. Rows are written directly: this is a throw-away CI site with fictitious data and nothing here runs
outside the screenshot workflow.
"""

import frappe
from frappe.utils import add_days, nowdate

CARD = "CARD-DEMO-DSL-0001"
FILLS = (("DSL-DEMO-0001", 480, 1, 3), ("DSL-DEMO-0002", 480, 1, 2), ("DSL-DEMO-0003", 300, 0, 1))


def _equipment(code):
	return frappe.db.get_value("Card Equipment", {"equipment_name": ["like", f"%({code})%"]}, "name")


def _raw(doctype, name, **values):
	doc = frappe.new_doc(doctype)
	doc.update(values)
	doc.name = name
	doc.db_insert()
	return doc


def seed():
	equipment = _equipment("EX-01")
	project = frappe.db.get_value("Project", {"project_name": "Valley Road Upgrade"}, "name")
	if not (equipment and project):
		print("DIESEL_SKIPPED no demo equipment or project")
		return
	company = frappe.db.get_value("Card Equipment", equipment, "company")
	today = frappe.utils.getdate(nowdate())
	frappe.db.set_value(
		"Card Equipment", equipment, {"expected_consumption": 28, "tank_capacity": 900}, update_modified=False
	)
	if not frappe.db.exists("Card Monthly Card", CARD):
		_raw(
			"Card Monthly Card",
			CARD,
			equipment=equipment,
			company=company,
			project=project,
			month=f"{today.month:02d}",
			year=today.year,
			docstatus=1,
		)
		for idx, days_ago in enumerate((1, 2, 3), 1):
			_raw(
				"Card Monthly Card Day",
				frappe.generate_hash(length=12),
				parent=CARD,
				parenttype="Card Monthly Card",
				parentfield="days",
				idx=idx,
				operation_date=add_days(today, -days_ago),
				day_status="عمل",
				working_hours=10,
				docstatus=1,
			)
	for name, litres, docstatus, days_ago in FILLS:
		if not frappe.db.exists("Project Diesel Fill", name):
			_raw(
				"Project Diesel Fill",
				name,
				company=company,
				project=project,
				date=add_days(today, -days_ago),
				card_equipment=equipment,
				litres=litres,
				docstatus=docstatus,
			)
	frappe.db.commit()  # nosemgrep: frappe-manual-commit -- standalone CI bootstrap run outside a request
	print("DIESEL_DONE")


seed()
