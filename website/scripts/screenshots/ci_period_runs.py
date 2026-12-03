"""Seed one fictitious, submitted Card Period Run for the Card Mobile period close shots (issue #367, FR-210).

Run by .github/workflows/docs-screenshots.yml after the other shots, on the CI bench only. The October 2026 demo
cards come from seed_demo.py and that month has ended on the runner's date, so the run can be closed under the
month-end rule. The run is left Pending, so the review roles see its actions. All data is fictitious. Nothing here
runs outside the screenshot workflow."""

import frappe

COMPANY = "Example Contracting Co."
MONTH, YEAR = "10", 2026


def seed():
	"""Print PERIOD_RUN_DONE only when the run is submitted and Pending; otherwise PERIOD_RUN_FAILED and the reason,
	and the workflow step fails on its grep."""
	if frappe.db.exists(
		"Card Period Run", {"company": COMPANY, "month": MONTH, "year": YEAR, "docstatus": ["<", 2]}
	):
		print("PERIOD_RUN_DONE existing")
		return
	try:
		run = frappe.new_doc("Card Period Run")
		run.update({"company": COMPANY, "month": MONTH, "year": YEAR})
		run.insert()
		run.submit()
	except Exception as exc:
		print("PERIOD_RUN_FAILED", type(exc).__name__, str(exc)[:300])
		return
	frappe.db.commit()  # nosemgrep: frappe-manual-commit -- standalone CI bootstrap run outside a request
	state = frappe.db.get_value("Card Period Run", run.name, ["docstatus", "approval_status"], as_dict=True)
	if state.docstatus != 1:
		print("PERIOD_RUN_FAILED not submitted")
		return
	print(f"PERIOD_RUN_DONE {run.name} {state.approval_status}")


seed()
