"""Fictitious payments for the Card Mobile Payments screens (issue #364, FR-212).

Run by .github/workflows/docs-screenshots.yml after the other shots, on the CI bench only. Two fictitious supplier
payments and one customer collection are tied to the demo monthly cards through a GL Posting Log (status Submitted)
with one GL Posting Source each, and a Payment Entry Reference to the fictitious document. One cash disbursement
points at a fictitious Journal Entry. Rows are written directly: this is a throw-away CI site with fictitious data
and nothing here runs outside the screenshot workflow.
"""

import frappe

COMPANY = "Example Contracting Co."
CODES = ("EX-01", "WL-02")
TAG = "DEMO-PAY"


def _raw(doctype, name, **values):
	doc = frappe.new_doc(doctype)
	doc.update(values)
	doc.name = name
	doc.db_insert()
	return doc


def _card_of(code):
	equipment = frappe.db.get_value("Card Equipment", {"equipment_name": ["like", f"%({code})%"]}, "name")
	if not equipment:
		return None, None
	card = frappe.db.get_value(
		"Card Monthly Card",
		{"equipment": equipment, "docstatus": ["<", 2]},
		"name",
		order_by="creation desc",
	)
	return equipment, card


def _recognise(party_type, doctype, document, card, label):
	log = _raw(
		"GL Posting Log",
		f"GLPL-{TAG}-{label}",
		company=COMPANY,
		party_type=party_type,
		party="Demo party",
		month="10",
		year=2026,
		posting_type=doctype,
		status="Submitted",
		posting_doctype=doctype,
		posting_doc=document,
	)
	_raw(
		"GL Posting Source",
		frappe.generate_hash(length=10),
		parent=log.name,
		parenttype="GL Posting Log",
		parentfield="sources",
		source_doctype="Card Monthly Card",
		source_name=card,
		amount=1,
	)


def _payment(label, payment_type, party_type, party_name, day, amount, doctype, document):
	name = f"ACC-PAY-{TAG}-{label}"
	_raw(
		"Payment Entry",
		name,
		company=COMPANY,
		payment_type=payment_type,
		party_type=party_type,
		party=party_name,
		party_name=party_name,
		posting_date=day,
		paid_amount=amount,
		base_paid_amount=amount,
		received_amount=amount,
		base_received_amount=amount,
		reference_no=f"TR-{label}",
		docstatus=1,
	)
	_raw(
		"Payment Entry Reference",
		frappe.generate_hash(length=10),
		parent=name,
		parenttype="Payment Entry",
		parentfield="references",
		reference_doctype=doctype,
		reference_name=document,
		allocated_amount=amount,
	)


def seed():
	pairs = [_card_of(code) for code in CODES]
	if not all(card for _eq, card in pairs):
		print("PAYMENTS_FAILED no demo cards")
		return
	(_eq1, card1), (eq2, card2) = pairs
	if frappe.db.exists("Payment Entry", f"ACC-PAY-{TAG}-1"):
		print("PAYMENTS_DONE")
		return
	_recognise("Supplier", "Purchase Invoice", f"ACC-PINV-{TAG}-1", card1, "1")
	_payment(
		"1",
		"Pay",
		"Supplier",
		"Example Rental Supplier",
		"2026-10-26",
		12500,
		"Purchase Invoice",
		f"ACC-PINV-{TAG}-1",
	)
	_recognise("Supplier", "Purchase Invoice", f"ACC-PINV-{TAG}-2", card2, "2")
	_payment(
		"2",
		"Pay",
		"Supplier",
		"Example Parts Supplier",
		"2026-10-19",
		4800,
		"Purchase Invoice",
		f"ACC-PINV-{TAG}-2",
	)
	_recognise("Customer", "Sales Invoice", f"ACC-SINV-{TAG}-3", card1, "3")
	_payment(
		"3",
		"Receive",
		"Customer",
		"Example Customer One",
		"2026-10-24",
		21000,
		"Sales Invoice",
		f"ACC-SINV-{TAG}-3",
	)
	_raw(
		"Journal Entry",
		f"ACC-JV-{TAG}-1",
		company=COMPANY,
		voucher_type="Journal Entry",
		posting_date="2026-10-22",
		total_debit=900,
		docstatus=1,
	)
	_raw(
		"Card Cash Disbursement",
		f"CCD-{TAG}-1",
		company=COMPANY,
		supplier="Example Parts Supplier",
		card=card2,
		adjustment_row="ROW-DEMO",
		equipment=eq2,
		amount=900,
		payment_date="2026-10-22",
		cash_account="Cash - DEMO",
		evidence="fictitious",
		status="Posted",
		journal_entry=f"ACC-JV-{TAG}-1",
		transaction_key=frappe.generate_hash(length=64),
	)
	frappe.db.commit()  # nosemgrep: frappe-manual-commit -- standalone CI bootstrap run outside a request
	print("PAYMENTS_DONE")


seed()
