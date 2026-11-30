"""Two fictitious daily logs for the Card Mobile review screens (issue #359).

Run by .github/workflows/docs-screenshots.yml after seed_demo.py and ci_operator.py, on the CI bench only.

- "Card demo - pending review": submitted, waiting for the demo manager (he did not prepare it).
- "Card demo - returned": submitted, owned by the demo operator, returned by the demo manager with a reason, so the
  operator screen shows the reason.

All data is fictitious. Nothing here runs outside the screenshot workflow.
"""

import frappe

OPERATOR = "operator@example.com"
MANAGER = "demo.manager@example.com"
PROJECT_NAME = "Valley Road Upgrade"
PENDING = ("2026-11-03", "Card demo - pending review")
RETURNED = ("2026-11-04", "Card demo - returned")
REASON = "The night hours look too high. Please check the meter and send the log again."


def _as_user(user):
	# nosemgrep: frappe-setuser -- standalone CI script, demo users only
	frappe.set_user(user)


def _equipment(code):
	return frappe.db.get_value("Card Equipment", {"equipment_name": ["like", f"%({code})%"]}, "name")


def _make(project, company, log_date, notes):
	existing = frappe.db.get_value("Card Daily Log", {"notes": notes}, "name")
	if existing:
		return frappe.get_doc("Card Daily Log", existing)
	doc = frappe.get_doc(
		{
			"doctype": "Card Daily Log",
			"company": company,
			"project": project,
			"log_date": log_date,
			"notes": notes,
			"rows": [
				{"equipment": _equipment("EX-01"), "day_hours": 9, "night_hours": 0},
				{"equipment": _equipment("WL-02"), "day_hours": 8, "night_hours": 0, "stopped_hours": 1},
			],
		}
	)
	doc.insert()
	doc.submit()
	return doc


def seed():
	project = frappe.db.get_value("Project", {"project_name": PROJECT_NAME}, "name")
	if not project:
		print("DAILY_LOGS_SKIPPED no demo project")
		return
	company = frappe.db.get_value("Project", project, "company")
	_make(project, company, *PENDING)
	returned = _make(project, company, *RETURNED)
	if returned.approval_status != "Returned for correction":
		frappe.db.set_value("Card Daily Log", returned.name, "owner", OPERATOR, update_modified=False)
		frappe.db.commit()  # nosemgrep: frappe-manual-commit -- standalone CI bootstrap run outside a request
		# the return notification is written in the recipient's language: Arabic for the review shots, then restored
		language = frappe.db.get_value("User", OPERATOR, "language")
		frappe.db.set_value("User", OPERATOR, "language", "ar", update_modified=False)
		_as_user(MANAGER)
		try:
			doc = frappe.get_doc("Card Daily Log", returned.name)
			doc.approval_status = "Returned for correction"
			doc.return_reason = REASON
			doc.save()
		finally:
			_as_user("Administrator")
			frappe.db.set_value("User", OPERATOR, "language", language, update_modified=False)
		frappe.db.commit()  # nosemgrep: frappe-manual-commit -- standalone CI bootstrap run outside a request
	print("DAILY_LOGS_DONE")


seed()
