# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""WhatsApp intake (#52): messages of registered senders become draft CARD documents.

Optional integration. CARD depends on `frappe` and `erpnext` only: nothing here imports a WhatsApp app. The
site's WhatsApp integration provides the DocType "WhatsApp Message" (fields `type`, `from`, `content_type`,
`message`, `attach`); without it this module does nothing and every endpoint refuses.

* Queue. `sync_custom_fields` (after_migrate) adds the `card_intake_*` fields to WhatsApp Message.
  `install_queue_flow` creates one native Automation Flow (trigger "Doc Created", action "Set Field Value").
  The value is the Jinja method `card_whatsapp_intake_status`: Pending for a registered sender, Needs Review
  for a file of an unknown sender, Ignored for the rest.
* Processing. A client reads the queue (`get_pending`), reads each original file (`download_attachment`),
  and sends what it read (`submit_extraction`). The client is not trusted: the sender, the company, the
  supplier, the amounts, the dates, the litres and the source key are the server's. Projects and equipment
  are matched to existing records by their exact name; CARD never guesses a match and never creates a master.
* Result. One draft Project Diesel Fill or Equipment Transport per source key, with the original files of
  the messages (new File rows on the same stored file: the bytes are never written again). Nothing is
  submitted, approved or posted. A message that cannot become a draft is marked Needs Review with the reason.

Who may call: a user who may write WhatsApp Message and create the target document. No `ignore_permissions`."""

import base64
import hashlib
import json
import math

import frappe
from frappe import _
from frappe.utils import cint, cstr, flt, get_datetime, getdate, now_datetime

MESSAGE = "WhatsApp Message"
SENDER = "WhatsApp Intake Sender"
FILL = "Project Diesel Fill"
TRANSPORT = "Equipment Transport"
FLOW_TITLE = "WhatsApp Intake Queue"

PENDING, PROCESSED, NEEDS_REVIEW, IGNORED = "Pending", "Processed", "Needs Review", "Ignored"
STATUS_FIELD = "card_intake_status"
FILE_TYPES = ("image", "document", "audio", "video")
DIESEL, CRUSHER_TRANSPORT, UNIT_TRANSPORT = "Diesel", "Crusher Transport", "Generator & Room Transport"
# the item kind of a transport role when the message names none (a crusher transporter moves crushers)
DEFAULT_KIND = {CRUSHER_TRANSPORT: "Crusher", UNIT_TRANSPORT: ""}
KIND_DIESEL, KIND_TRANSPORT, KIND_INVOICE = "diesel", "transport", "invoice"
GROUP_MINUTES = 20
MAX_MESSAGES = 20
MAX_PENDING = 200
PRIVATE_PREFIX = "/private/files/"
SAVEPOINT = "card_whatsapp_intake"
COMPANY_BEARS = "Company bears the cost"
RESPONSIBILITY_REVIEW = "Responsibility needs review"
# ZATCA QR (TLV, base64): tag -> payload key
QR_TAGS = {1: "seller", 2: "vat_number", 3: "timestamp", 4: "total", 5: "vat"}

CUSTOM_FIELDS = {
	MESSAGE: [
		{
			"fieldname": "card_intake_section",
			"fieldtype": "Section Break",
			"label": "Card intake",
			"collapsible": 1,
		},
		{
			"fieldname": STATUS_FIELD,
			"fieldtype": "Select",
			"label": "Intake status",
			"options": "\nPending\nProcessed\nNeeds Review\nIgnored",
			"read_only": 1,
			"no_copy": 1,
			"in_standard_filter": 1,
			"search_index": 1,
		},
		{
			"fieldname": "card_intake_kind",
			"fieldtype": "Data",
			"label": "Intake kind",
			"read_only": 1,
			"no_copy": 1,
		},
		{
			"fieldname": "card_intake_doctype",
			"fieldtype": "Link",
			"label": "Intake document type",
			"options": "DocType",
			"read_only": 1,
			"no_copy": 1,
		},
		{
			"fieldname": "card_intake_docname",
			"fieldtype": "Dynamic Link",
			"label": "Intake document",
			"options": "card_intake_doctype",
			"read_only": 1,
			"no_copy": 1,
		},
		{
			"fieldname": "card_intake_processed_on",
			"fieldtype": "Datetime",
			"label": "Intake processed on",
			"read_only": 1,
			"no_copy": 1,
		},
		{
			"fieldname": "card_intake_error",
			"fieldtype": "Small Text",
			"label": "Intake review reason",
			"read_only": 1,
			"no_copy": 1,
		},
		{
			"fieldname": "card_extracted_text",
			"fieldtype": "Long Text",
			"label": "Extracted text",
			"read_only": 1,
			"no_copy": 1,
		},
	]
}


class IntakeReview(frappe.ValidationError):
	"""The messages cannot become a draft; they wait for a person with this reason."""


def digits(value) -> str:
	return "".join(ch for ch in cstr(value) if ch.isdigit())


def is_installed() -> bool:
	"""The site has a WhatsApp Message DocType that carries the intake fields."""
	return bool(frappe.db.exists("DocType", MESSAGE)) and frappe.get_meta(MESSAGE).has_field(STATUS_FIELD)


def sync_custom_fields():
	"""after_migrate: the intake fields on WhatsApp Message, only where that DocType exists."""
	if not frappe.db.exists("DocType", MESSAGE):
		return
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(CUSTOM_FIELDS, ignore_validate=True)


def registered_sender(number):
	"""The enabled sender row of a phone number, or None."""
	phone = digits(number)
	if not phone or not frappe.db.exists(SENDER, {"name": phone, "enabled": 1}):
		return None
	return frappe.get_cached_doc(SENDER, phone)


def card_whatsapp_intake_status(doc) -> str:
	"""Jinja method (hooks.py): the value of the queue flow's Set Field Value step. A reaction and a message
	of a history import (`is_history`, where the integration has it) are not new work."""
	if doc.get("type") != "Incoming" or doc.get("content_type") == "reaction" or cint(doc.get("is_history")):
		return IGNORED
	if registered_sender(doc.get("from")):
		return PENDING
	return NEEDS_REVIEW if doc.get("attach") or doc.get("content_type") in FILE_TYPES else IGNORED


def install_queue_flow(automation_user: str | None = None, enable: int = 0):
	"""Create the queue flow once (bench execute, System Manager). An existing flow is left as it is, so a
	site that changed or disabled it keeps its choice. Returns the flow name."""
	frappe.only_for("System Manager")
	if not is_installed():
		frappe.throw(_("The WhatsApp integration is not installed on this site."))
	existing = frappe.db.get_value("Automation Flow", {"title": FLOW_TITLE}, "name")
	if existing:
		return existing
	flow = frappe.new_doc("Automation Flow")
	flow.update(
		{
			"title": FLOW_TITLE,
			"document_type": MESSAGE,
			"trigger_type": "Doc Created",
			"condition": 'doc.type == "Incoming"',
			"run_as": "Automation User",
			"automation_user": automation_user or frappe.session.user,
			"stop_on_error": 1,
		}
	)
	flow.append(
		"actions",
		{
			"step_type": "Action",
			"action_type": "SetFieldValue",
			"params": json.dumps({"field": STATUS_FIELD, "value": "{{ card_whatsapp_intake_status(doc) }}"}),
		},
	)
	flow.enabled = cint(enable)
	flow.insert()
	return flow.name


# ---------------------------------------------------------------------------
# endpoints
# ---------------------------------------------------------------------------


def _require_access(ptype):
	if not is_installed():
		frappe.throw(_("The WhatsApp integration is not installed on this site."))
	frappe.has_permission(MESSAGE, ptype, throw=True)


@frappe.whitelist(methods=["GET"])
def get_pending(limit: int = 50):
	"""The queue, oldest first: the messages that wait for the processor. Reads only."""
	_require_access("read")
	names = frappe.get_list(
		MESSAGE,
		filters={STATUS_FIELD: PENDING, "type": "Incoming"},
		pluck="name",
		order_by="creation asc",
		limit_page_length=min(max(cint(limit), 1), MAX_PENDING),
	)
	rows = []
	for name in names:
		doc = frappe.get_doc(MESSAGE, name)
		sender = registered_sender(doc.get("from"))
		digest, file_error = None, None
		if doc.get("attach"):
			try:
				digest = _sha256(_file_bytes(_file_row(doc)))
			except frappe.ValidationError as error:
				# one unreadable file must not block the queue: the row says why, the processor sends it to review
				frappe.clear_messages()
				file_error = cstr(error)
		rows.append(
			{
				"name": doc.name,
				"from": doc.get("from"),
				"content_type": doc.get("content_type"),
				"message": doc.get("message"),
				"attach": doc.get("attach"),
				"sha256": digest,
				"file_error": file_error,
				"file_missing": _file_missing(doc),
				"creation": cstr(doc.creation),
				"sent_on": cstr(_time(doc)),
				"sender": sender and {"person_name": sender.person_name, "intake_role": sender.intake_role},
			}
		)
	return rows


@frappe.whitelist(methods=["GET"])
def download_attachment(message: str):
	"""The original file of one message, byte for byte."""
	_require_access("read")
	if not isinstance(message, str):
		frappe.throw(_("Send one message name."))
	doc = frappe.get_doc(MESSAGE, message)
	doc.check_permission("read")
	file_row = _file_row(doc)
	if not file_row:
		frappe.throw(_("Message {0} has no file.").format(doc.name), frappe.DoesNotExistError)
	frappe.local.response.filename = frappe.db.get_value("File", file_row, "file_name") or doc.name
	frappe.local.response.filecontent = _file_bytes(file_row)
	frappe.local.response.type = "download"


@frappe.whitelist(methods=["POST"])
def submit_extraction(
	message_names: str | list,
	kind: str,
	payload_json: str | dict | None = None,
	extracted_text: str | None = None,
):
	"""Turn one group of queued messages into one draft, or mark them Needs Review with the reason.

	A second call with the same messages returns the draft of the first call. See the module docstring for
	what is taken from the client and what is not."""
	_require_access("write")
	names = _parse(message_names)
	if isinstance(names, str):
		names = [names]
	if (
		not isinstance(names, list)
		or not names
		or len(names) > MAX_MESSAGES
		or not all(isinstance(name, str) and name for name in names)
	):
		frappe.throw(_("Send 1 to {0} message names.").format(MAX_MESSAGES))
	names = sorted(set(names))
	payload = _parse(payload_json) if payload_json else {}
	if not isinstance(payload, dict):
		frappe.throw(_("The payload must be a JSON object."))
	kind = cstr(kind).strip().lower()
	text = cstr(extracted_text)

	messages = [_locked_message(name) for name in names]
	done = {
		(m.get(STATUS_FIELD), m.get("card_intake_doctype"), m.get("card_intake_docname")) for m in messages
	}
	if len(done) == 1:
		status, doctype, docname = next(iter(done))
		if docname and status in (PROCESSED, NEEDS_REVIEW):
			return _result(status, doctype, docname, existing=True)
	if any(m.get(STATUS_FIELD) != PENDING for m in messages):
		frappe.throw(_("Only pending messages are processed; one of these messages is not pending."))

	frappe.db.savepoint(SAVEPOINT)
	try:
		sender = _one_sender(messages)
		_check_window(messages)
		waiting = [m.name for m in messages if _file_missing(m)]
		if waiting:
			raise IntakeReview(_("The file of message {0} is not stored.").format(", ".join(waiting)))
		key = source_key(messages)
		if kind == KIND_DIESEL:
			doc = _existing(FILL, "source_key", key) or _draft_fill(messages, sender, payload, key)
		elif kind == KIND_TRANSPORT:
			doc = _existing(TRANSPORT, "intake_source_key", key) or _draft_transport(
				messages, sender, payload, key
			)
		elif kind == KIND_INVOICE:
			raise IntakeReview(_review_invoice(payload))
		else:
			raise IntakeReview(_("Messages of kind {0} are read by a person.").format(kind or "-"))
	except frappe.PermissionError:
		raise
	except frappe.ValidationError as error:
		frappe.db.rollback(save_point=SAVEPOINT)
		frappe.clear_messages()
		_mark(messages, NEEDS_REVIEW, kind, text, error=cstr(error))
		return _result(NEEDS_REVIEW, error=cstr(error))
	reason = doc.flags.get("intake_review_reason") or _kept_reason(messages, doc)
	if reason:
		# a draft exists, and a person must finish it (an item kind without a rate): the messages keep its link
		_mark(messages, NEEDS_REVIEW, kind, text, doc=doc, error=reason)
		return _result(NEEDS_REVIEW, doc.doctype, doc.name, error=reason)
	_mark(messages, PROCESSED, kind, text, doc=doc)
	return _result(PROCESSED, doc.doctype, doc.name, review_status=doc.get("review_status"))


# ---------------------------------------------------------------------------
# messages and files
# ---------------------------------------------------------------------------


def _locked_message(name):
	"""The message, with its row locked until the request ends: two calls for the same messages run in turn.
	The document itself is the locking read, so the second call sees what the first one committed (a plain
	read after the lock would still show this transaction's older snapshot)."""
	doc = frappe.get_doc(MESSAGE, name, for_update=True)
	doc.check_permission("write")
	if doc.get("type") != "Incoming":
		frappe.throw(_("Message {0} is not an incoming message.").format(name))
	return doc


def _file_row(message):
	"""The private File row of the message's file. Only a row attached to this message counts: a message
	whose `attach` names the file of another record gives no access to that file."""
	url = cstr(message.get("attach"))
	if not url:
		return None
	if not url.startswith(PRIVATE_PREFIX):
		frappe.throw(_("The file of message {0} is not a private file.").format(message.name))
	row = frappe.db.get_value(
		"File",
		{
			"file_url": url,
			"is_private": 1,
			"is_folder": 0,
			"attached_to_doctype": MESSAGE,
			"attached_to_name": message.name,
		},
		"name",
	)
	if not row:
		frappe.throw(_("The file of message {0} was not found.").format(message.name))
	return row


def _file_bytes(file_row) -> bytes:
	try:
		content = frappe.get_doc("File", file_row).get_content(encodings=())
		if not isinstance(content, bytes):
			raise ValueError("not bytes")
	except Exception:
		frappe.throw(_("The attached file could not be read."))
	return content


def _file_missing(message) -> bool:
	"""A photo, document, voice or video message whose file the integration has not stored (yet)."""
	return message.get("content_type") in FILE_TYPES and not message.get("attach")


def _parse(value):
	try:
		return frappe.parse_json(value)
	except ValueError:
		frappe.throw(_("The request holds text that is not valid JSON."))


def _sha256(content: bytes) -> str:
	return hashlib.sha256(content).hexdigest()


def _hashes(messages) -> dict:
	"""{message name: SHA-256 of its file} for the messages that have a file."""
	return {m.name: _sha256(_file_bytes(_file_row(m))) for m in messages if m.get("attach")}


def source_key(messages) -> str:
	"""Identity of a group: the sorted message names with the SHA-256 of each file."""
	hashes = _hashes(messages)
	identity = [[m.name, hashes.get(m.name) or ""] for m in sorted(messages, key=lambda m: m.name)]
	return "wa:" + _sha256(json.dumps(identity, separators=(",", ":")).encode())


def _link_original(message, doc, fieldname=None):
	"""A new File row for `doc` on the stored file of the message. Nothing is written to disk; the bytes of
	the new row are checked against the original. Returns the file URL."""
	source = _file_row(message)
	original = _sha256(_file_bytes(source))
	row = frappe.get_doc(
		{
			"doctype": "File",
			"file_url": message.get("attach"),
			"file_name": frappe.db.get_value("File", source, "file_name"),
			"is_private": 1,
			"attached_to_doctype": doc.doctype,
			"attached_to_name": doc.name,
			"attached_to_field": fieldname,
		}
	).insert()
	if row.file_url != message.get("attach") or _sha256(_file_bytes(row.name)) != original:
		frappe.throw(_("The file of message {0} changed while it was attached.").format(message.name))
	return row.file_url


def _mark(messages, status, kind, text, doc=None, error=None):
	values = {
		STATUS_FIELD: status,
		"card_intake_kind": kind[:140] or None,
		"card_intake_doctype": doc.doctype if doc else None,
		"card_intake_docname": doc.name if doc else None,
		"card_intake_processed_on": now_datetime(),
		"card_intake_error": error,
		"card_extracted_text": text or None,
	}
	for message in messages:
		# the caller's write permission on each message was checked; the fields are CARD's own
		frappe.db.set_value(MESSAGE, message.name, values, update_modified=False)


def _kept_reason(messages, doc):
	"""The review reason that these messages already carry for this draft. Messages that were put back in the
	queue keep the reason of their unfinished draft: a second run must not turn them into Processed."""
	if any(m.get("card_intake_docname") != doc.name for m in messages):
		return None
	reasons = {cstr(m.get("card_intake_error")).strip() for m in messages}
	return reasons.pop() if len(reasons) == 1 else None


def _result(status, doctype=None, name=None, **more):
	return {"status": status, "doctype": doctype, "name": name, **more}


def _existing(doctype, fieldname, key):
	# a locking read: it sees a draft that another request committed after this transaction began
	name = frappe.db.get_value(doctype, {fieldname: key, "docstatus": ["<", 2]}, "name", for_update=True)
	return frappe.get_doc(doctype, name) if name else None


def _one_sender(messages):
	numbers = {digits(m.get("from")) for m in messages}
	if len(numbers) != 1:
		raise IntakeReview(_("The messages are from different senders."))
	sender = registered_sender(numbers.pop())
	if not sender:
		raise IntakeReview(_("The sender is not a registered intake sender."))
	return sender


def _time(message):
	"""When the message was sent (the integration's `message_timestamp` when it has one), else stored."""
	return get_datetime(message.get("message_timestamp") or message.creation)


def _check_window(messages):
	times = [_time(m) for m in messages]
	if (max(times) - min(times)).total_seconds() > GROUP_MINUTES * 60:
		raise IntakeReview(
			_("The messages are more than {0} minutes apart; they are not one event.").format(GROUP_MINUTES)
		)


def _rows(payload, key) -> list:
	rows = payload.get(key) or []
	if not isinstance(rows, list):
		raise IntakeReview(_("The value of {0} must be a list.").format(key))
	return rows


def _caption(messages, payload):
	texts = [cstr(m.get("message")).strip() for m in sorted(messages, key=_time)]
	return "\n".join(t for t in texts if t) or cstr(payload.get("caption")).strip() or None


# ---------------------------------------------------------------------------
# matching: exact names only
# ---------------------------------------------------------------------------


def _match(doctype, value, company, fields):
	"""The one record of `company` whose id or one of `fields` equals `value` (case and outer spaces
	ignored); None when there is none or more than one."""
	value = cstr(value).strip()
	if not value:
		return None
	found = set()
	for field in ("name", *fields):
		found.update(
			frappe.get_all(doctype, filters={field: value, "company": company}, pluck="name", limit=2)
		)
	return found.pop() if len(found) == 1 else None


def _project(payload, company):
	reported = cstr(payload.get("project")).strip()
	project = _match("Project", reported, company, ("project_name",))
	if not project:
		raise IntakeReview(
			_("Project {0} does not match one project of the company.").format(reported or "-")
		)
	return project


# ---------------------------------------------------------------------------
# diesel
# ---------------------------------------------------------------------------


def _draft_fill(messages, sender, payload, key):
	if sender.intake_role != DIESEL:
		raise IntakeReview(_("This sender is not registered for diesel."))
	by_name = {m.name: m for m in messages}
	sides = {side: by_name.get(cstr(payload.get(f"{side}_message"))) for side in ("opening", "closing")}
	closing = sides["closing"]
	if not closing or not closing.get("attach"):
		raise IntakeReview(_("The closing meter photo is missing."))
	if payload.get("opening_message") and not (sides["opening"] and sides["opening"].get("attach")):
		raise IntakeReview(_("The opening meter photo is not one of these messages."))
	if sides["opening"] is closing:
		raise IntakeReview(_("The opening and closing meter photos are the same message."))
	if not sender.supplier:
		raise IntakeReview(_("The sender has no supplier."))
	opening_reading, closing_reading = (
		flt(payload.get("opening_reading")),
		flt(payload.get("closing_reading")),
	)
	if not (math.isfinite(opening_reading) and math.isfinite(closing_reading)):
		raise IntakeReview(_("The meter readings do not give the litres."))
	if opening_reading < 0 or closing_reading <= 0 or closing_reading <= opening_reading:
		raise IntakeReview(_("The meter readings do not give the litres."))

	hashes = _hashes(messages)
	notes = []
	doc = frappe.new_doc(FILL)
	doc.flags.diesel_import = True  # the source fields are the server's (ProjectDieselFill._guard_source)
	doc.update(
		{
			"company": sender.company,
			"project": _project(payload, sender.company),
			"supplier": sender.supplier,
			"date": getdate(_time(closing)),
			"opening_reading": opening_reading,
			"closing_reading": closing_reading,
			"litres": closing_reading - opening_reading,
			"closing_totalizer": cstr(payload.get("closing_totalizer")).strip() or None,
			"closing_photo_time": _time(closing),
			"photo_location": cstr(payload.get("photo_location")).strip()[:140] or None,
			"source_key": key,
			"source_messages": "\n".join(
				f"{m.name} SHA-256 {hashes.get(m.name) or '-'}"
				for m in sorted(messages, key=lambda m: m.name)
			),
			"source_caption": _caption(messages, payload),
		}
	)
	if sides["opening"]:
		doc.opening_totalizer = cstr(payload.get("opening_totalizer")).strip() or None
		doc.opening_photo_time = _time(sides["opening"])
	else:
		notes.append(_("No opening meter photo."))
	for reported in _rows(payload, "equipment"):
		reported = cstr(reported).strip()
		if not reported:
			continue
		equipment = _match("Card Equipment", reported, sender.company, ("equipment_name", "plate_no"))
		if not equipment:
			notes.append(_("Equipment {0} is not matched.").format(reported))
		doc.append(
			"equipment_filled",
			{
				"card_equipment": equipment,
				"reported_name": reported[:140],
				"match_status": "Matched" if equipment else "Unmatched",
			},
		)
	if notes:
		doc.review_status = NEEDS_REVIEW
	doc.review_notes = "\n".join([*notes, cstr(sender.review_note).strip()]).strip() or None
	doc.insert()
	for side, message in sides.items():
		if message:
			doc.set(f"{side}_photo", _link_original(message, doc, f"{side}_photo"))
	doc.save()
	return doc


# ---------------------------------------------------------------------------
# transport
# ---------------------------------------------------------------------------


def _draft_transport(messages, sender, payload, key):
	if sender.intake_role not in DEFAULT_KIND:
		raise IntakeReview(_("This sender is not registered for transport."))
	# the amounts are the sender row's: a kind without a rate row is never priced from another kind
	rates = {cstr(row.item_kind).strip().lower(): flt(row.fixed_amount) for row in sender.rates}
	items, notes, amount, unpriced = [], [], 0, []
	for row in _rows(payload, "items"):
		row = row if isinstance(row, dict) else {"equipment": row}
		reported = cstr(row.get("equipment")).strip()
		equipment = _match("Card Equipment", reported, sender.company, ("equipment_name", "plate_no"))
		if not equipment:
			raise IntakeReview(
				_("Equipment {0} does not match one equipment of the company.").format(reported or "-")
			)
		# plain text only: the kind is shown in the reason, the remarks and the ToDo
		kind = cstr(row.get("kind")).replace("<", "").replace(">", "").strip()[:140]
		kind = kind or DEFAULT_KIND[sender.intake_role]
		rate = rates.get(kind.lower()) if kind else 0
		if rate and rate > 0:
			amount += rate
		elif (kind or _("not stated")) not in unpriced:
			unpriced.append(kind or _("not stated"))
		items.append({"card_equipment": equipment})
	if not items:
		raise IntakeReview(_("The message names no equipment."))
	project = _project(payload, sender.company)

	priced = not unpriced
	reason = None
	if unpriced:
		reason = _("New item kind - price not set: {0}").format(", ".join(unpriced))
		notes.append(reason)
	costed = bool(priced and sender.supplier and cint(sender.charge_destination_project))
	if priced and not costed:
		notes.append(
			_("Configured amount: {0}. The cost responsibility is chosen by the reviewer.").format(amount)
		)
	if not sender.supplier:
		notes.append(_("The sender has no supplier."))
	first = min(messages, key=_time)
	doc = frappe.new_doc(TRANSPORT)
	doc.update(
		{
			"company": sender.company,
			"date": getdate(_time(first)),
			"destination_type": "Project",
			"project": project,
			"items": items,
			"transport_method": sender.transport_method,
			"transport_supplier": sender.supplier,
			"responsibility": COMPANY_BEARS if costed else RESPONSIBILITY_REVIEW,
			"cost_project": project if costed else None,
			"amount": amount if costed else 0,
			"intake_channel": "WhatsApp",
			"intake_source_key": key,
			"intake_received_on": _time(first),
			"remarks": "\n".join(
				[*notes, cstr(sender.review_note).strip(), cstr(_caption(messages, payload))]
			).strip()
			or None,
		}
	)
	doc.insert()
	if reason:
		doc.flags.intake_review_reason = reason
		_notify_reviewer(sender, doc, reason)
	files = [m for m in sorted(messages, key=_time) if m.get("attach")]
	for index, message in enumerate(files):
		url = _link_original(message, doc, "intake_evidence" if index == 0 else None)
		if index == 0:
			doc.intake_evidence = url
	if files:
		doc.save()
	return doc


def _notify_reviewer(sender, doc, reason):
	"""One ToDo for the sender row's review user, linked to the draft. A ToDo row sends no email and no
	message; without a review user the reason stays on the draft and on the messages only."""
	if not sender.review_user:
		return
	frappe.get_doc(
		{
			"doctype": "ToDo",
			"allocated_to": sender.review_user,
			"assigned_by": frappe.session.user,
			"reference_type": doc.doctype,
			"reference_name": doc.name,
			"description": reason,
		}
	).insert()


# ---------------------------------------------------------------------------
# invoices: read, checked against the QR, never booked here
# ---------------------------------------------------------------------------


def decode_zatca_qr(value) -> dict:
	"""The five seller fields of a ZATCA QR (base64 TLV). Raises ValueError for anything else."""
	data = base64.b64decode(cstr(value).strip(), validate=True)
	fields, position = {}, 0
	while position + 2 <= len(data):
		tag, length = data[position], data[position + 1]
		chunk = data[position + 2 : position + 2 + length]
		if len(chunk) != length:
			raise ValueError("truncated")
		if tag in QR_TAGS:
			fields[QR_TAGS[tag]] = chunk.decode("utf-8")
		position += 2 + length
	if set(fields) != set(QR_TAGS.values()):
		raise ValueError("incomplete")
	return fields


def _review_invoice(payload) -> str:
	"""The reason an invoice waits for a person. CARD books no invoice from a message; when the client sends
	the QR text, the read values are compared with it and every difference is named."""
	if not payload.get("qr"):
		return _("Supplier invoice: no QR was read. Enter it by hand.")
	try:
		qr = decode_zatca_qr(payload.get("qr"))
	except Exception:
		return _("Supplier invoice: the QR is not a valid ZATCA QR. Enter it by hand.")
	different = []
	if cstr(payload.get("vat_number")).strip() != qr["vat_number"]:
		different.append("vat_number")
	for field in ("total", "vat"):
		if payload.get(field) in (None, "") or flt(payload.get(field), 2) != flt(qr[field], 2):
			different.append(field)
	if cstr(payload.get("date")).strip()[:10] != qr["timestamp"][:10]:
		different.append("date")
	if different:
		return _("Supplier invoice: the read values differ from the QR ({0}). Enter it by hand.").format(
			", ".join(different)
		)
	return _(
		"Supplier invoice of {0}, total {1}, VAT {2}: the read values match the QR. Enter it by hand."
	).format(qr["vat_number"], qr["total"], qr["vat"])
