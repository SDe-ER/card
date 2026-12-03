# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""CARD Mobile needs review (issue #368, FR-209): the review side of the operators' equipment requests.

Desk has two steps, and Card Mobile gives exactly those two, through the same controller code:

1. A Card Supervisor, Card Manager or System Manager reviews a request: ``review_request`` makes an Equipment
   Needs Review of that one request (the lines are copied by ``card.materials.review_line_values``, as the Desk
   "Get requests" button does) with the lines to accept and the lines to reject (approved quantity 0), a note, and
   submits it. The request is then "In review".
2. A Card Manager or System Manager who did not prepare that review approves it: ``approve_needs_review`` calls
   ``card.materials.approve_review``, which makes the draft Material Requests and tool handovers and sets the
   request "Approved", or "Rejected" when every line of it was rejected. Nobody who reviewed, edited or submitted
   a review approves it (FR-121), whatever the role.

Permissions are Desk's: the DocPerms of Equipment Needs Review (create, submit), the Company User Permission
rule of its controller, and the controller checks again on every call. A Card Operator and a Card User are
refused every endpoint here; an operator keeps submitting and reading his own requests only. The lists use the
scope helpers of ``card.mobile_scope`` (permitted companies and Project User Permissions, as the other review
screens). No amount is read or returned: the lines carry quantities only. No schema, role or DocPerm change.
"""

import frappe
from frappe import _

from card import materials
from card.materials import APPROVER_ROLES, has_any_role
from card.mobile_management import MAX_ROWS, _capped, _require_reviewer
from card.mobile_scope import scoped_rows
from card.settings import store_warehouse

REQUEST = "Equipment Needs Request"
REVIEW = "Equipment Needs Review"
ITEM = "Equipment Needs Request Item"
REVIEW_ITEM = "Equipment Needs Review Item"
PENDING = "Pending"
IN_REVIEW = "In review"
APPROVE, REJECT = "approve", "reject"
DECISIONS = (APPROVE, REJECT)
NOTE_LENGTH = 500

REQUEST_FIELDS = [
	"name",
	"equipment",
	"equipment_name",
	"operator",
	"operator_name",
	"project",
	"company",
	"request_date",
	"review_status",
	"notes",
]
LINE_FIELDS = [
	"name",
	"parent",
	"kind",
	"item_code",
	"description",
	"qty",
	"uom",
	"reason",
	"fit_status",
	"fit_reason",
	"repeat_flag",
]
REVIEW_LINE_FIELDS = [
	"parent",
	"request",
	"description",
	"item_code",
	"requested_qty",
	"approved_qty",
	"route",
	"warehouse",
]
REVIEW_FIELDS = [
	"name",
	"docstatus",
	"approval_status",
	"project",
	"company",
	"owner",
	"supervisor",
	"submitted_by",
	"edited_by",
]


def _visible(doctype, name, fields):
	"""The row of one record inside the user's permitted companies and projects. An unknown name and another
	company's record answer alike (PermissionError)."""
	rows = scoped_rows(doctype, fields, {"name": name}, project_field="project", limit=1)
	if not rows:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return rows[0]


def _reviews_of(request_names):
	"""``({request: [review rows]}, {review: [its lines]})`` for the draft or submitted reviews that hold a line of
	each request, inside the user's scope. A review that is not visible to him is left out. A request may be held
	by several reviews (its lines are held one by one), and a review may hold the lines of several requests."""
	if not request_names:
		return {}, {}
	holders = frappe.get_all(
		REVIEW_ITEM,
		filters={"request": ["in", request_names], "parenttype": REVIEW},
		fields=["request", "parent"],
	)
	if not holders:
		return {}, {}
	reviews = {
		r.name: r
		for r in scoped_rows(
			REVIEW,
			REVIEW_FIELDS,
			{"name": ["in", sorted({h.parent for h in holders})], "docstatus": ["<", 2]},
			project_field="project",
		)
	}
	held = {}
	for holder in holders:
		found = held.setdefault(holder.request, [])
		if holder.parent in reviews and reviews[holder.parent] not in found:
			found.append(reviews[holder.parent])
	lines = {}
	if reviews:
		for line in frappe.get_all(
			REVIEW_ITEM,
			filters={"parent": ["in", sorted(reviews)], "parenttype": REVIEW},
			fields=REVIEW_LINE_FIELDS,
			order_by="parent asc, idx asc",
		):
			lines.setdefault(line.pop("parent"), []).append(line)
	return held, lines


def _shared(request, reviews, lines):
	"""True when the request is not alone in its review: it is split over several reviews, or its review also holds
	lines of another request. Such a review is approved in Desk, where all its lines are on the screen."""
	if len(reviews) != 1:
		return bool(reviews)
	return {line.request for line in lines.get(reviews[0].name, [])} != {request.name}


def _actions(request, reviews, lines):
	"""A hint for the buttons, from the same rules the actions check again: ``review`` for a pending request no review
	holds, ``approve`` for a submitted, unapproved review of this request alone that the user did not prepare."""
	user = frappe.session.user
	if not reviews:
		if request.review_status == PENDING and frappe.has_permission(REVIEW, "create"):
			return ["review"]
		return []
	review = reviews[0]
	if (
		not _shared(request, reviews, lines)
		and review.docstatus == 1
		and review.approval_status == PENDING
		and has_any_role(APPROVER_ROLES)
		and user not in materials.review_preparers(review)
		and frappe.has_permission("Material Request", "create")
	):
		return ["approve"]
	return []


@frappe.whitelist(methods=["GET"])
def list_requests_to_review():
	"""The submitted requests still open (Pending or In review) in the user's permitted companies and projects,
	oldest first, with their lines, the review that holds each one and the actions offered, as ``{"rows",
	"truncated"}``. Only requests the Desk list shows to the same user (including an Employee User Permission).
	Reads only; quantities only, no amount."""
	_require_reviewer()
	filters = {"docstatus": 1, "review_status": ["in", [PENDING, IN_REVIEW]]}
	rows = scoped_rows(
		REQUEST,
		REQUEST_FIELDS,
		filters,
		project_field="project",
		order_by="request_date asc, creation asc",
		limit=MAX_ROWS + 1,
	)
	# the scope helper bypasses the Employee User Permission on purpose (management views); a request that Desk
	# hides from this user stays hidden here, so no button is offered that the review insert would refuse
	allowed = set(frappe.get_list(REQUEST, filters=filters, pluck="name", limit_page_length=MAX_ROWS + 1))
	page = _capped([r for r in rows if r.name in allowed])
	names = [r.name for r in page["rows"]]
	lines = {}
	if names:
		for line in frappe.get_all(
			ITEM,
			filters={"parent": ["in", names], "parenttype": REQUEST},
			fields=LINE_FIELDS,
			order_by="parent asc, idx asc",
		):
			lines.setdefault(line.pop("parent"), []).append(line)
	held, review_lines = _reviews_of(names)
	for row in page["rows"]:
		reviews = sorted(held.get(row.name, []), key=lambda r: r.name)
		row.items = lines.get(row.name, [])
		shared = _shared(row, reviews, review_lines)
		row.review = (
			{
				"name": reviews[0].name,
				"approved": reviews[0].approval_status == "Approved",
				"shared": shared,
				# what the approver confirms: the approved quantities and routes of the review of this request alone
				"lines": [] if shared else review_lines.get(reviews[0].name, []),
			}
			if reviews
			else None
		)
		row.review_submitted = bool(reviews and reviews[0].docstatus == 1)
		row.actions = _actions(row, reviews, review_lines)
	return page


def _note(note):
	return (note or "").strip()[:NOTE_LENGTH]


def _line_names(rejected_lines):
	"""The names of the request lines the reviewer rejects, from a JSON list or a list."""
	try:
		value = frappe.parse_json(rejected_lines) if isinstance(rejected_lines, str) else rejected_lines
	except ValueError:
		frappe.throw(_("Invalid lines"), frappe.ValidationError)
	if value in (None, ""):
		return set()
	if not isinstance(value, list | tuple) or any(not isinstance(v, str) for v in value):
		frappe.throw(_("Invalid lines"), frappe.ValidationError)
	return set(value)


@frappe.whitelist(methods=["POST"])
def review_request(
	request: str, decision: str, note: str | None = None, rejected_lines: str | list | None = None
):
	"""Review one pending request as a Card Supervisor, Card Manager or System Manager: make the Equipment Needs
	Review of that request and submit it, exactly the Desk steps (Get requests, set the approved quantities,
	submit). ``decision`` is ``approve`` (every line accepted at the requested quantity, except ``rejected_lines``)
	or ``reject`` (every line rejected: approved quantity 0). A rejection needs a ``note``; the note is kept on the
	review. The approval that makes the Material Requests is the second step (``approve_needs_review``)."""
	_require_reviewer()
	if decision not in DECISIONS:
		frappe.throw(_("Unsupported decision"), frappe.ValidationError)
	row = _visible(REQUEST, request, REQUEST_FIELDS)
	note = _note(note)
	# the row lock makes a second mobile reviewer of the same request wait, then see it is no longer pending; the
	# Desk "Get requests" path is serialised with it by the locking read of card.materials.active_review_rows
	stored = frappe.db.get_value(
		REQUEST, request, ["review_status", "docstatus"], as_dict=True, for_update=True
	)
	if not stored or stored.docstatus != 1 or stored.review_status != PENDING:
		frappe.throw(_("This request is not waiting for review."), frappe.ValidationError)
	doc = frappe.get_doc(REQUEST, request)
	doc.check_permission("read")  # as the Desk list: the Employee User Permission applies
	rejected = _line_names(rejected_lines)
	names = {line.name for line in doc.items}
	if rejected - names:
		frappe.throw(_("Invalid lines"), frappe.ValidationError)
	# a rejection of every line needs the reason, however it is sent
	if (decision == REJECT or rejected >= names) and not note:
		frappe.throw(_("Enter the reason for rejecting the request."), frappe.ValidationError)
	review = frappe.new_doc(REVIEW)
	review.update({"project": row.project, "notes": note or None})
	store = store_warehouse(row.company)
	for line in doc.items:
		values = materials.review_line_values(doc, line, store)
		if decision == REJECT or line.name in rejected:
			values["approved_qty"] = 0
		review.append("items", values)
	review.insert()  # create right and the company rule of the review, as Desk
	review.check_permission("submit")
	review.submit()
	accepted = sum(1 for line in review.items if line.approved_qty > 0)
	return {"review": review.name, "accepted": accepted, "rejected": len(review.items) - accepted}


def _alone(review):
	"""The review holds the lines of exactly one request and no other active review holds a line of it: the
	approver of the phone sees that request, so he approves nothing else. Anything wider is approved in Desk."""
	lines = frappe.get_all(REVIEW_ITEM, filters={"parent": review, "parenttype": REVIEW}, pluck="request")
	requests = {r for r in lines if r}
	elsewhere = []
	if requests:
		elsewhere = frappe.get_all(
			REVIEW_ITEM,
			filters={"request": ["in", sorted(requests)], "parent": ["!=", review], "parenttype": REVIEW},
			pluck="parent",
		)
	split = bool(elsewhere) and bool(
		frappe.get_all(REVIEW, filters={"name": ["in", elsewhere], "docstatus": ["<", 2]}, limit=1)
	)
	if len(requests) != 1 or split:
		frappe.throw(
			_("This review covers several requests or a split request. Approve it in Desk."),
			frappe.ValidationError,
		)


@frappe.whitelist(methods=["POST"])
def approve_needs_review(review: str):
	"""The management approval of a submitted review, as the Desk Approve button: ``card.materials.approve_review``
	(Card Manager or System Manager, Material Request create right, never a preparer of the review, the lines
	matched to an Item) after the scope check. Returns the draft Material Requests it made."""
	_require_reviewer()
	# the role and the Material Request right first (as approve_review): an unauthorised role learns nothing
	# about the shape of the review
	if not has_any_role(APPROVER_ROLES):
		frappe.throw(_("Only Card Manager may approve equipment needs."), frappe.PermissionError)
	if not frappe.has_permission("Material Request", "create"):
		frappe.throw(
			_("You also need permission to create Material Requests in ERPNext (for example Stock User)."),
			frappe.PermissionError,
		)
	_visible(REVIEW, review, ["name", "project"])
	_alone(review)
	return {"review": review, "material_requests": materials.approve_review(review)}
