"""One fictitious pending equipment request for the Card Mobile needs review screens (issue #368).

Run by .github/workflows/docs-screenshots.yml after seed_demo.py, on the CI bench only. The request is written
directly as a submitted, Pending request of the demo operator for the machine EX-01, with two lines that name no
Item, so the review sheet has lines to tick. All data is fictitious; nothing here runs outside the screenshot
workflow.
"""

import frappe

NAME = "ENR-DEMO-REVIEW-0001"
OPERATOR_NAME = ("Ali", "Example")


def _raw(doctype, name, **values):
	doc = frappe.new_doc(doctype)
	doc.update(values)
	doc.name = name
	doc.db_insert()


def seed():
	equipment = frappe.db.get_value("Card Equipment", {"equipment_name": ["like", "%(EX-01)%"]}, "name")
	project = frappe.db.get_value("Project", {"project_name": "Valley Road Upgrade"}, "name")
	employee = frappe.db.get_value(
		"Employee", {"first_name": OPERATOR_NAME[0], "last_name": OPERATOR_NAME[1]}, "name"
	)
	if not (equipment and project and employee):
		print("NEEDS_REVIEW_SKIPPED no demo equipment, project or operator")
		return
	if not frappe.db.exists("Equipment Needs Request", NAME):
		values = frappe.db.get_value("Card Equipment", equipment, ["company", "equipment_name"], as_dict=True)
		_raw(
			"Equipment Needs Request",
			NAME,
			company=values.company,
			equipment=equipment,
			equipment_name=values.equipment_name,
			project=project,
			operator=employee,
			operator_name=frappe.db.get_value("Employee", employee, "employee_name"),
			request_date="2026-11-04",
			entered_by="operator@example.com",
			review_status="Pending",
			notes="Hydraulic hose is leaking.",
			docstatus=1,
		)
		for idx, (description, qty) in enumerate((("Hydraulic hose 1/2 inch", 2), ("Hose clamps", 6)), 1):
			_raw(
				"Equipment Needs Request Item",
				frappe.generate_hash(length=10),
				parent=NAME,
				parenttype="Equipment Needs Request",
				parentfield="items",
				idx=idx,
				kind="Part",
				description=description,
				qty=qty,
				uom="Nos",
			)
	frappe.db.commit()  # nosemgrep: frappe-manual-commit -- standalone CI bootstrap run outside a request
	print("NEEDS_REVIEW_DONE")


seed()
