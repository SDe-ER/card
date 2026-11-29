"""Name the demo operator on two fictitious monthly cards for the Card Mobile "My monthly cards" shots (issue #359).

Run by .github/workflows/docs-screenshots.yml after seed_demo.py and ci_operator.py, on the CI bench only. The demo
cards come from seed_demo.py; this script only writes the card's own ``operator`` link (the hours stay as seeded), so
the operator screen has something to list. All data is fictitious. Nothing here runs outside the screenshot workflow.
"""

import frappe

EMPLOYEE_NAME = ("Ali", "Example")
CODES = ("EX-01", "WL-02")


def seed():
	employee = frappe.db.get_value(
		"Employee",
		{"first_name": EMPLOYEE_NAME[0], "last_name": EMPLOYEE_NAME[1]},
		["name", "employee_name"],
		as_dict=True,
	)
	if not employee:
		print("MY_CARDS_SKIPPED no demo operator")
		return
	done = 0
	for code in CODES:
		equipment = frappe.db.get_value("Card Equipment", {"equipment_name": ["like", f"%({code})%"]}, "name")
		card = frappe.db.get_value(
			"Card Monthly Card",
			{"equipment": equipment, "docstatus": ["<", 2]},
			"name",
			order_by="creation desc",
		)
		if not card:
			continue
		frappe.db.set_value(
			"Card Monthly Card",
			card,
			{"operator": employee.name, "operator_name": employee.employee_name},
			update_modified=False,
		)
		done += 1
	frappe.db.commit()  # nosemgrep: frappe-manual-commit -- standalone CI bootstrap run outside a request
	print(f"MY_CARDS_DONE {done}")


seed()
