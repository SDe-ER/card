"""Fictitious maintenance data for the Card Mobile maintenance screens (issue #362).

Run by .github/workflows/docs-screenshots.yml after the other shots, on the CI bench only.

The machine EX-01 gets a service interval of 300 h, a last service of 1000 h two months ago, a meter reading of
1260 h five days ago and one submitted monthly card with 8 operating hours the day before, so its next service is
due at 1300 h with 32 h left (the warning window is 50 h) and the figure is an estimate. Three reports show the
three statuses: one reported, one under repair, one closed. Rows are written directly: this is a throw-away CI
site with fictitious data and nothing here runs outside the screenshot workflow.
"""

import frappe
from frappe.utils import add_days, now_datetime, nowdate

OPERATOR = "operator@example.com"
MANAGER = "demo.manager@example.com"
CARD = "CARD-DEMO-MNT-0001"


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
		print("MAINTENANCE_SKIPPED no demo equipment or project")
		return
	company = frappe.db.get_value("Card Equipment", equipment, "company")
	name = frappe.db.get_value("Card Equipment", equipment, "equipment_name")
	today = frappe.utils.getdate(nowdate())
	frappe.db.set_value(
		"Card Equipment",
		equipment,
		{
			"service_interval_hours": 300,
			"last_service_meter": 1000,
			"last_service_date": add_days(today, -60),
		},
		update_modified=False,
	)
	if not frappe.db.exists("Equipment Meter Reading", "EMR-DEMO-MNT-0001"):
		_raw(
			"Equipment Meter Reading",
			"EMR-DEMO-MNT-0001",
			equipment=equipment,
			company=company,
			reading_datetime=f"{add_days(today, -5)} 08:00:00",
			engine_hours=1260,
			source="Weekly reading",
			docstatus=1,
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
		_raw(
			"Card Monthly Card Day",
			frappe.generate_hash(length=12),
			parent=CARD,
			parenttype="Card Monthly Card",
			parentfield="days",
			idx=1,
			operation_date=add_days(today, -1),
			day_status="عمل",
			working_hours=8,
			docstatus=1,
		)
	base = {
		"equipment": equipment,
		"equipment_name": name,
		"company": company,
		"project": project,
		"reported_by": OPERATOR,
	}
	reports = (
		(
			"CMR-DEMO-0001",
			{
				"maintenance_type": "Corrective",
				"status": "Under repair",
				"machine_stopped": 1,
				"description": "Hydraulic oil leak at the boom cylinder",
				"reported_on": f"{add_days(today, -3)} 07:30:00",
				"hours_at_report": 1244,
				"repair_started_by": MANAGER,
				"repair_started_on": f"{add_days(today, -2)} 09:00:00",
			},
		),
		(
			"CMR-DEMO-0002",
			{
				"maintenance_type": "Preventive",
				"status": "Closed",
				"description": "Engine oil and filter change",
				"reported_on": f"{add_days(today, -52)} 08:00:00",
				"hours_at_report": 996,
				"repair_started_by": MANAGER,
				"repair_started_on": f"{add_days(today, -51)} 08:00:00",
				"closed_by": MANAGER,
				"closed_on": f"{add_days(today, -50)} 15:00:00",
				"hours_at_close": 1000,
				"closing_notes": "Oil and filters changed",
			},
		),
		(
			"CMR-DEMO-0003",
			{
				"maintenance_type": "Corrective",
				"status": "Reported",
				"description": "The cabin air conditioner does not cool",
				"reported_on": f"{now_datetime()}",
				"hours_at_report": 1268,
			},
		),
	)
	for report, values in reports:
		if not frappe.db.exists("Card Maintenance Report", report):
			_raw("Card Maintenance Report", report, **base, **values)
	frappe.db.commit()  # nosemgrep: frappe-manual-commit -- standalone CI bootstrap run outside a request
	print("MAINTENANCE_DONE")


seed()
