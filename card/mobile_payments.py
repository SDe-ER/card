# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""CARD Mobile payments view, read only (issue #364, FR-212; Owner decision DEC-20261130-002).

Three lists of payments that CARD can tie to its own records, with the same access Desk gives the user:

- ``supplier``: Payment Entry (Pay, party type Supplier) that settles an invoice CARD recognised;
- ``customer``: Payment Entry (Receive, party type Customer) that settles an invoice CARD recognised;
- ``cash``: the Journal Entry of a posted Card Cash Disbursement (cash paid to a supplier for a card).

The only links used are the ones that exist today, none is created here:

- GL Posting Log (company, party, status Submitted, ``posting_doctype`` / ``posting_doc`` = the invoice or accrual
  entry) and its GL Posting Source rows (the Card Monthly Card or other source the invoice recognised);
- the standard Payment Entry Reference (``reference_doctype`` / ``reference_name``) of the payment to that document;
- Card Cash Disbursement (``card``, ``equipment``, ``project``, ``journal_entry``).

Access (all must hold, nothing is widened): the Card Mobile gate, the Card amount rule (the user's roles read
permlevel 1 of Card Monthly Card, ``card.field_privacy.can_view_money``; a Card Operator never passes), a role that
reads the payment document in Desk without an owner restriction (``role_reads``; a document share never counts) and
the CARD side of the link. Rows come from ``frappe.get_list`` (DocPerm, Company and other User Permissions as Desk);
a company the user may not see is refused. Every function here is a GET and writes nothing: no create, edit, submit,
cancel, posting or GL code exists in this module."""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate

from card.field_privacy import can_view_money
from card.report_access import permitted_companies, role_reads

PAGE_MAX = 50
PAGE_DEFAULT = 20
MAX_LINKS = 10  # cards and invoices named on one row; the total is sent too
CHUNK = 500

# kind -> what it reads. ``needs`` are the DocTypes a role must read (Desk) for the kind.
KINDS = {
	"supplier": {
		"doctype": "Payment Entry",
		"party_type": "Supplier",
		"payment_type": "Pay",
		"amount": "base_paid_amount",
		"needs": ("Payment Entry", "GL Posting Log"),
	},
	"customer": {
		"doctype": "Payment Entry",
		"party_type": "Customer",
		"payment_type": "Receive",
		"amount": "base_received_amount",
		"needs": ("Payment Entry", "GL Posting Log"),
	},
	"cash": {
		"doctype": "Journal Entry",
		"needs": ("Card Cash Disbursement", "Journal Entry"),
	},
}
CARD = "Card Monthly Card"
CARD_FIELDS = ["name", "equipment", "equipment_name", "project", "month", "year"]


def _refuse():
	frappe.throw(_("Not permitted"), frappe.PermissionError)


def allowed_kinds():
	"""The lists the session user may open, in a fixed order; empty for a user outside the Card Mobile gate, without
	the Card amount rule, or without the Desk read right on the payment documents."""
	from card.mobile import has_app_permission

	if frappe.session.user == "Guest" or not has_app_permission(require_employee=False):
		return []
	if not can_view_money():
		return []
	return [kind for kind, cfg in KINDS.items() if all(role_reads(doctype) for doctype in cfg["needs"])]


def _kind(kind):
	if not isinstance(kind, str) or kind not in allowed_kinds():
		_refuse()
	return KINDS[kind]


@frappe.whitelist(methods=["GET"])
def get_payments_access():
	"""The lists the user may open (``kinds``); a user with none is refused like every other endpoint here."""
	kinds = allowed_kinds()
	if not kinds:
		_refuse()
	return {"kinds": kinds, "view_money": True}


def _text(value):
	if value in (None, ""):
		return None
	if not isinstance(value, str):
		frappe.throw(_("Unsupported filter value"), frappe.ValidationError)
	return value.strip() or None


def _day(value):
	value = _text(value)
	if not value:
		return None
	try:
		return getdate(value)
	except Exception:
		frappe.throw(_("Unsupported filter value"), frappe.ValidationError)


def _page(start, page_length):
	return max(cint(start), 0), min(max(cint(page_length) or PAGE_DEFAULT, 1), PAGE_MAX)


def _companies(cfg, company):
	"""The companies the list may draw from: the requested one when the user may see it (else refused), otherwise every
	permitted company. Permitted for every DocType the kind reads."""
	allowed = permitted_companies(*cfg["needs"])
	if company:
		if company not in allowed:
			_refuse()
		return [company]
	if not allowed:
		_refuse()
	return allowed


def _equipment(equipment):
	equipment = _text(equipment)
	if equipment and not frappe.has_permission("Card Equipment", "read", equipment):
		_refuse()
	return equipment


def _chunks(values):
	values = list(values)
	for i in range(0, len(values), CHUNK):
		yield values[i : i + CHUNK]


def _cards(names):
	"""{name: card row} of the cards the user may read (frappe.get_list); an unreadable card is simply absent."""
	found = {}
	for part in _chunks(names):
		for row in frappe.get_list(
			CARD, filters=[["name", "in", part]], fields=CARD_FIELDS, limit_page_length=0
		):
			found[row.name] = row
	return found


def _card_payload(row):
	return {key: row.get(key) for key in CARD_FIELDS}


# ---------- Payment Entry (supplier payments, customer collections) ----------
def _linked_documents(cfg, companies):
	"""{(doctype, name): [GL Posting Log names]} of the documents CARD recognised for this party type, and the
	``{log: [card or other source names]}`` of their sources."""
	logs = frappe.get_list(
		"GL Posting Log",
		filters={
			"company": ["in", companies],
			"status": "Submitted",
			"party_type": cfg["party_type"],
			"posting_doc": ["is", "set"],
		},
		fields=["name", "posting_doctype", "posting_doc"],
		limit_page_length=0,
	)
	documents = {}
	for log in logs:
		documents.setdefault((log.posting_doctype, log.posting_doc), []).append(log.name)
	sources = {}
	for part in _chunks(log.name for log in logs):
		for row in frappe.get_all(
			"GL Posting Source",
			filters={"parenttype": "GL Posting Log", "parent": ["in", part]},
			fields=["parent", "source_doctype", "source_name"],
			limit_page_length=0,
		):
			sources.setdefault(row.parent, []).append(row)
	return documents, sources


def _references(documents):
	"""{payment: [Payment Entry Reference rows against a recognised document]} (the standard child table)."""
	by_payment = {}
	for part in _chunks({name for _doctype, name in documents}):
		for row in frappe.get_all(
			"Payment Entry Reference",
			filters={"parenttype": "Payment Entry", "reference_name": ["in", part]},
			fields=["parent", "reference_doctype", "reference_name", "allocated_amount"],
			limit_page_length=0,
		):
			if (row.reference_doctype, row.reference_name) in documents:
				by_payment.setdefault(row.parent, []).append(row)
	return by_payment


def _card_sources(logs, sources):
	return [s.source_name for log in logs for s in sources.get(log, ()) if s.source_doctype == CARD]


def _payment_entries(kind, cfg, filters):
	companies = _companies(cfg, filters["company"])
	documents, sources = _linked_documents(cfg, companies)
	by_payment = _references(documents)
	cards = {}
	if filters["equipment"]:
		# keep the payments of a document one of whose cards is this machine (cards the user may read only)
		cards = _cards({name for logs in documents.values() for name in _card_sources(logs, sources)})
		by_payment = {
			payment: refs
			for payment, refs in by_payment.items()
			if any(
				cards.get(card, {}).get("equipment") == filters["equipment"]
				for ref in refs
				for card in _card_sources(documents[(ref.reference_doctype, ref.reference_name)], sources)
			)
		}
	if not by_payment:
		return [], False
	query = [
		["name", "in", list(by_payment)],
		["docstatus", "=", 1],
		["payment_type", "=", cfg["payment_type"]],
		["party_type", "=", cfg["party_type"]],
		["company", "in", companies],
	]
	if filters["from_date"]:
		query.append(["posting_date", ">=", filters["from_date"]])
	if filters["to_date"]:
		query.append(["posting_date", "<=", filters["to_date"]])
	or_filters = None
	if filters["txt"]:
		like = f"%{filters['txt']}%"
		or_filters = [
			["name", "like", like],
			["party", "like", like],
			["party_name", "like", like],
			["reference_no", "like", like],
		]
	rows = frappe.get_list(
		"Payment Entry",
		filters=query,
		or_filters=or_filters,
		fields=["name", "posting_date", "company", "party", "party_name", "reference_no", cfg["amount"]],
		order_by="posting_date desc, name desc",
		limit_start=filters["start"],
		limit_page_length=filters["size"] + 1,
	)
	more = len(rows) > filters["size"]
	rows = rows[: filters["size"]]
	if not cards:
		cards = _cards(
			{
				card
				for row in rows
				for ref in by_payment[row.name]
				for card in _card_sources(documents[(ref.reference_doctype, ref.reference_name)], sources)
			}
		)
	currencies = {}
	result = []
	for row in rows:
		refs = by_payment[row.name]
		card_names = []
		for ref in refs:
			for card in _card_sources(documents[(ref.reference_doctype, ref.reference_name)], sources):
				if card in cards and card not in card_names:
					card_names.append(card)
		if row.company not in currencies:
			currencies[row.company] = frappe.get_cached_value("Company", row.company, "default_currency")
		result.append(
			{
				"doctype": "Payment Entry",
				"name": row.name,
				"posting_date": row.posting_date,
				"company": row.company,
				"party": row.party,
				"party_name": row.party_name,
				"reference_no": row.reference_no,
				"amount": flt(row.get(cfg["amount"])),
				"currency": currencies[row.company],
				"allocated": flt(sum(flt(ref.allocated_amount) for ref in refs)),
				"invoices": sorted({ref.reference_name for ref in refs})[:MAX_LINKS],
				"cards": [_card_payload(cards[c]) for c in card_names[:MAX_LINKS]],
				"cards_total": len(card_names),
			}
		)
	return result, more


# ---------- Journal Entry of a Card Cash Disbursement ----------
def _cash_disbursements(cfg, filters):
	companies = _companies(cfg, filters["company"])
	query = [["journal_entry", "is", "set"], ["company", "in", companies]]
	if filters["equipment"]:
		query.append(["equipment", "=", filters["equipment"]])
	if filters["from_date"]:
		query.append(["payment_date", ">=", filters["from_date"]])
	if filters["to_date"]:
		query.append(["payment_date", "<=", filters["to_date"]])
	or_filters = None
	if filters["txt"]:
		like = f"%{filters['txt']}%"
		or_filters = [
			[field, "like", like] for field in ("name", "supplier", "card", "equipment", "journal_entry")
		]
	candidates = frappe.get_list(
		"Card Cash Disbursement",
		filters=query,
		or_filters=or_filters,
		fields=["name", "journal_entry"],
		limit_page_length=0,
	)
	# the Journal Entry must be live and readable in Desk by this user, so a page is never short of rows
	readable = set()
	for part in _chunks({c.journal_entry for c in candidates}):
		readable.update(
			frappe.get_list(
				"Journal Entry",
				filters=[["name", "in", part], ["docstatus", "=", 1]],
				pluck="name",
				limit_page_length=0,
			)
		)
	names = [c.name for c in candidates if c.journal_entry in readable]
	if not names:
		return [], False
	rows = frappe.get_list(
		"Card Cash Disbursement",
		filters=[["name", "in", names]],
		fields=[
			"name",
			"company",
			"supplier",
			"card",
			"equipment",
			"project",
			"amount",
			"payment_date",
			"journal_entry",
			"status",
		],
		order_by="payment_date desc, name desc",
		limit_start=filters["start"],
		limit_page_length=filters["size"] + 1,
	)
	more = len(rows) > filters["size"]
	rows = rows[: filters["size"]]
	cards = _cards({row.card for row in rows if row.card})
	currencies = {}
	result = []
	for row in rows:
		if row.company not in currencies:
			currencies[row.company] = frappe.get_cached_value("Company", row.company, "default_currency")
		result.append(
			{
				"doctype": "Journal Entry",
				"name": row.journal_entry,
				"disbursement": row.name,
				"posting_date": row.payment_date,
				"company": row.company,
				"party": row.supplier,
				"party_name": None,
				"reference_no": row.name,
				"amount": flt(row.amount),
				"currency": currencies[row.company],
				"status": row.status,
				"project": row.project,
				"cards": [_card_payload(cards[row.card])] if row.card in cards else [],
				"cards_total": 1 if row.card in cards else 0,
				"equipment": row.equipment,
			}
		)
	return result, more


@frappe.whitelist(methods=["GET"])
def list_payments(
	kind: str,
	company: str | None = None,
	equipment: str | None = None,
	from_date: str | None = None,
	to_date: str | None = None,
	txt: str | None = None,
	start: int | None = None,
	page_length: int | None = None,
):
	"""One page of a payments list, newest first (``{"kind", "rows", "start", "page_length", "has_more"}``). Reads
	only; every row comes from ``frappe.get_list`` under the user's own permissions."""
	cfg = _kind(kind)
	offset, size = _page(start, page_length)
	filters = {
		"company": _text(company),
		"equipment": _equipment(equipment),
		"from_date": _day(from_date),
		"to_date": _day(to_date),
		"txt": _text(txt),
		"start": offset,
		"size": size,
	}
	if filters["from_date"] and filters["to_date"] and filters["to_date"] < filters["from_date"]:
		frappe.throw(_("Unsupported filter value"), frappe.ValidationError)
	if kind == "cash":
		rows, more = _cash_disbursements(cfg, filters)
	else:
		rows, more = _payment_entries(kind, cfg, filters)
	return {"kind": kind, "rows": rows, "start": offset, "page_length": size, "has_more": more}
