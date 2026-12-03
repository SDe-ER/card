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
from frappe.query_builder import Order
from frappe.utils import cint, flt, getdate

from card.field_privacy import can_view_money
from card.report_access import permitted_companies, role_reads

PAGE_MAX = 50
PAGE_DEFAULT = 20
MAX_LINKS = 10  # cards named on one row; the total is sent too
CHUNK = 500
WALK_CHUNK = 100  # candidates checked per step while a page is filled
MAX_TEXT = 140  # longest search text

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
	return value.strip()[:MAX_TEXT] or None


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
	# an unknown name is refused like a machine the user may not read
	if equipment and not (
		frappe.db.exists("Card Equipment", equipment)
		and frappe.has_permission("Card Equipment", "read", equipment)
	):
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


# ---------- the candidate names (one parameterised query, names only) ----------
def _like(text):
	"""``%text%`` with the LIKE wildcards of ``text`` escaped with the default backslash escape of MariaDB (frappe's
	``like`` takes no ESCAPE clause); a backslash typed by the user is dropped so it cannot escape the pattern."""
	escaped = text.replace("\\", "").replace("%", "\\%").replace("_", "\\_")
	return f"%{escaped}%"


def _any_like(fields, text):
	"""OR of ``field LIKE %text%`` over the pypika ``fields``."""
	criteria = [field.like(_like(text)) for field in fields]
	result = criteria[0]
	for criterion in criteria[1:]:
		result = result | criterion
	return result


def _walk(names, load, start, size):
	"""The page of the readable rows among the ordered candidate ``names``. ``load(chunk)`` returns the rows of the
	chunk the user may read (``frappe.get_list``). Only the chunks needed for ``start + size + 1`` rows are loaded, so
	the heavy reads cost one page, not the whole history. Returns ``(rows, has_more)``."""
	wanted = start + size + 1
	found = []
	for i in range(0, len(names), WALK_CHUNK):
		chunk = names[i : i + WALK_CHUNK]
		rows = {row.name: row for row in load(chunk)}
		found.extend(rows[name] for name in chunk if name in rows)
		if len(found) >= wanted:
			break
	return found[start : start + size], len(found) > start + size


def _payment_names(cfg, companies, filters):
	"""Names of the Payment Entries that settle a document CARD recognised, newest first: submitted, of this payment
	and party type, in the permitted companies, matching the date and search filters. The user's own permissions are
	applied afterwards by ``frappe.get_list``; this query only selects candidates."""
	pe = frappe.qb.DocType("Payment Entry")
	ref = frappe.qb.DocType("Payment Entry Reference")
	log = frappe.qb.DocType("GL Posting Log")
	src = frappe.qb.DocType("GL Posting Source")
	card = frappe.qb.DocType(CARD)
	query = (
		frappe.qb.from_(pe)
		.join(ref)
		.on((ref.parent == pe.name) & (ref.parenttype == "Payment Entry"))
		.join(log)
		.on((log.posting_doctype == ref.reference_doctype) & (log.posting_doc == ref.reference_name))
		.left_join(src)
		.on((src.parent == log.name) & (src.parenttype == "GL Posting Log") & (src.source_doctype == CARD))
		.left_join(card)
		.on(card.name == src.source_name)
		.select(pe.name, pe.posting_date)
		.distinct()
		.where(
			(pe.docstatus == 1)
			& (pe.payment_type == cfg["payment_type"])
			& (pe.party_type == cfg["party_type"])
			& pe.company.isin(companies)
			& (log.status == "Submitted")
			& (log.party_type == cfg["party_type"])
			& log.company.isin(companies)
		)
		.orderby(pe.posting_date, order=Order.desc)
		.orderby(pe.name, order=Order.desc)
	)
	if filters["equipment"]:
		query = query.where(card.equipment == filters["equipment"])
	if filters["from_date"]:
		query = query.where(pe.posting_date >= filters["from_date"])
	if filters["to_date"]:
		query = query.where(pe.posting_date <= filters["to_date"])
	if filters["txt"]:
		query = query.where(
			_any_like(
				[
					pe.name,
					pe.party,
					pe.party_name,
					pe.reference_no,
					card.name,
					card.equipment,
					card.equipment_name,
				],
				filters["txt"],
			)
		)
	return [row[0] for row in query.run()]


def _cash_names(companies, filters):
	"""Names of the Card Cash Disbursements with a live Journal Entry, newest first, matching the filters."""
	ccd = frappe.qb.DocType("Card Cash Disbursement")
	je = frappe.qb.DocType("Journal Entry")
	equipment = frappe.qb.DocType("Card Equipment")
	query = (
		frappe.qb.from_(ccd)
		.join(je)
		.on(je.name == ccd.journal_entry)
		.left_join(equipment)
		.on(equipment.name == ccd.equipment)
		.select(ccd.name, ccd.payment_date)
		.where((je.docstatus == 1) & ccd.company.isin(companies))
		.orderby(ccd.payment_date, order=Order.desc)
		.orderby(ccd.name, order=Order.desc)
	)
	if filters["equipment"]:
		query = query.where(ccd.equipment == filters["equipment"])
	if filters["from_date"]:
		query = query.where(ccd.payment_date >= filters["from_date"])
	if filters["to_date"]:
		query = query.where(ccd.payment_date <= filters["to_date"])
	if filters["txt"]:
		query = query.where(
			_any_like(
				[
					ccd.name,
					ccd.supplier,
					ccd.card,
					ccd.equipment,
					ccd.journal_entry,
					equipment.equipment_name,
				],
				filters["txt"],
			)
		)
	return [row[0] for row in query.run()]


# ---------- Payment Entry (supplier payments, customer collections) ----------
def _page_links(cfg, companies, names):
	"""For the payments of ONE page: ``{payment: [Payment Entry Reference rows against a recognised document]}``,
	``{(doctype, name): [GL Posting Log names]}`` and ``{log: [source rows]}``."""
	refs = frappe.get_all(
		"Payment Entry Reference",
		filters={"parenttype": "Payment Entry", "parent": ["in", names]},
		fields=["parent", "reference_doctype", "reference_name"],
		limit_page_length=0,
	)
	documents = {}
	for log in frappe.get_list(
		"GL Posting Log",
		filters={
			"company": ["in", companies],
			"status": "Submitted",
			"party_type": cfg["party_type"],
			"posting_doc": ["in", sorted({ref.reference_name for ref in refs}) or [""]],
		},
		fields=["name", "posting_doctype", "posting_doc"],
		limit_page_length=0,
	):
		documents.setdefault((log.posting_doctype, log.posting_doc), []).append(log.name)
	by_payment = {}
	for ref in refs:
		if (ref.reference_doctype, ref.reference_name) in documents:
			by_payment.setdefault(ref.parent, []).append(ref)
	sources = {}
	log_names = sorted({name for logs in documents.values() for name in logs})
	for row in frappe.get_all(
		"GL Posting Source",
		filters={"parenttype": "GL Posting Log", "parent": ["in", log_names or [""]]},
		fields=["parent", "source_doctype", "source_name"],
		limit_page_length=0,
	):
		sources.setdefault(row.parent, []).append(row)
	return by_payment, documents, sources


def _card_sources(logs, sources):
	return [s.source_name for log in logs for s in sources.get(log, ()) if s.source_doctype == CARD]


def _payment_entries(cfg, filters):
	companies = _companies(cfg, filters["company"])
	names = _payment_names(cfg, companies, filters)
	fields = ["name", "posting_date", "company", "party", "party_name", "reference_no", cfg["amount"]]

	def load(chunk):
		return frappe.get_list(
			"Payment Entry", filters=[["name", "in", chunk]], fields=fields, limit_page_length=0
		)

	rows, more = _walk(names, load, filters["start"], filters["size"])
	if not rows:
		return [], False
	by_payment, documents, sources = _page_links(cfg, companies, [row.name for row in rows])
	cards = _cards(
		{
			card
			for refs in by_payment.values()
			for ref in refs
			for card in _card_sources(documents[(ref.reference_doctype, ref.reference_name)], sources)
		}
	)
	currencies = {}
	result = []
	for row in rows:
		card_names = []
		for ref in by_payment.get(row.name, ()):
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
				"cards": [_card_payload(cards[c]) for c in card_names[:MAX_LINKS]],
				"cards_total": len(card_names),
			}
		)
	return result, more


# ---------- Journal Entry of a Card Cash Disbursement ----------
def _readable_names(doctype, values):
	"""The subset of ``values`` (names of ``doctype``) the user may read (frappe.get_list)."""
	values = sorted({v for v in values if v})
	if not values:
		return set()
	return set(frappe.get_list(doctype, filters=[["name", "in", values]], pluck="name", limit_page_length=0))


def _cash_disbursements(cfg, filters):
	companies = _companies(cfg, filters["company"])
	names = _cash_names(companies, filters)
	fields = [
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
	]

	def load(chunk):
		rows = frappe.get_list(
			"Card Cash Disbursement", filters=[["name", "in", chunk]], fields=fields, limit_page_length=0
		)
		# the Journal Entry must be live and readable in Desk by this user
		readable = _readable_names("Journal Entry", [row.journal_entry for row in rows])
		return [row for row in rows if row.journal_entry in readable]

	rows, more = _walk(names, load, filters["start"], filters["size"])
	cards = _cards({row.card for row in rows if row.card})
	# a machine or project the user may not read is not named, as an unreadable card is not
	machines = {}
	if rows:
		machines = {
			machine.name: machine.equipment_name
			for machine in frappe.get_list(
				"Card Equipment",
				filters=[["name", "in", sorted({r.equipment for r in rows if r.equipment}) or [""]]],
				fields=["name", "equipment_name"],
				limit_page_length=0,
			)
		}
	projects = _readable_names("Project", [row.project for row in rows])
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
				"project": row.project if row.project in projects else None,
				"cards": [_card_payload(cards[row.card])] if row.card in cards else [],
				"cards_total": 1 if row.card in cards else 0,
				"equipment": row.equipment if row.equipment in machines else None,
				"equipment_name": machines.get(row.equipment),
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
		rows, more = _payment_entries(cfg, filters)
	return {"kind": kind, "rows": rows, "start": offset, "page_length": size, "has_more": more}
