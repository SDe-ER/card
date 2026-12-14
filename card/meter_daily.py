# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""FR-217: the daily engine-hour meter readings of the field supervisors (owner request 2026-12-14).

A field supervisor records, once a day, the hour meter of every working machine he can see, with a photo of the meter,
or marks the machine as stopped for the day. The very first reading of a machine is its opening reading (the starting
point). Every reading is saved as a DRAFT ``Equipment Meter Reading`` owned by the supervisor; a Card Supervisor or Card
Manager submits (approves) it in Desk. The rules (one daily reading a day, one opening reading, the stopped machine
repeating its latest reading, the photo before submit, the sequence of the readings) live in the DocType controller,
so the page, Desk and REST obey the same rules.

The meter photo is kept byte for byte as it was sent: Frappe's own upload re-encodes a JPEG when the System Setting
``strip_exif_metadata_from_uploaded_images`` is on (``File.save_file``), so this module writes the bytes itself through
``File.write_file`` and inserts the File row as an already written file (``flags.copy_from_existing_file``, the flag
Frappe's own ``create_attachment_copy`` uses), then reads the file back and refuses a copy whose hash differs.

Who may call: a user with ``create`` on Equipment Meter Reading (Card Meter Recorder, Card Supervisor, Card Manager,
System Manager). The machines are read through ``frappe.get_list`` (DocPerms, Company User Permissions); a machine the
user may not read answers like one that does not exist. The daily state of those machines is read without the
reading DocPerms (see ``get_daily_meter_status``). The read (GET) writes nothing; no ``ignore_permissions`` is used.
Nothing here touches an Asset, the monthly card, stock or the GL."""

import math

import frappe
from frappe import _
from frappe.core.doctype.file.utils import generate_file_name, get_content_hash
from frappe.query_builder.functions import Max
from frappe.utils import cint, cstr, flt, getdate, now_datetime, nowdate

from card.attachment_validator import IMAGE_KINDS, PRIVATE_PREFIX, check_content
from card.card.doctype.equipment_meter_reading.equipment_meter_reading import (
	DAILY,
	DOCTYPE,
	OPENING,
	day_bounds,
)
from card.constants import EQUIPMENT_STATUS_ENDED, METER_TYPE_HOURS

EQUIPMENT = "Card Equipment"
MAX_MACHINES = 500
MAX_NOTES = 500
PHOTO_FIELD = "photo"
EXTENSIONS = {"jpeg": "jpg", "png": "png", "webp": "webp"}

DRAFT = "draft"
APPROVED = "approved"
MISSING = "missing"


def _refuse():
	frappe.throw(_("Not permitted"), frappe.PermissionError)


def _gate():
	if frappe.session.user == "Guest" or not frappe.has_permission(DOCTYPE, "create"):
		_refuse()


def _machine(equipment):
	"""The machine row, or the same refusal for an unknown machine and one the user may not read."""
	name = cstr(equipment).strip()
	if not name or not frappe.db.exists(EQUIPMENT, name):
		_refuse()
	if not frappe.has_permission(EQUIPMENT, "read", doc=name):
		_refuse()
	return frappe.db.get_value(
		EQUIPMENT, name, ["name", "equipment_name", "meter_type", "status"], as_dict=True
	)


def _daily_machines():
	"""The machines the user may read that take a daily reading (an engine-hour meter, not ended), through DocPerms."""
	return frappe.get_list(
		EQUIPMENT,
		filters={"meter_type": METER_TYPE_HOURS, "status": ["!=", EQUIPMENT_STATUS_ENDED]},
		fields=["name", "equipment_name", "current_project"],
		order_by="name asc",
		limit_page_length=MAX_MACHINES,
	)


def _latest_before(names, start):
	"""``{equipment: (engine_hours, reading_datetime)}``: the latest non-cancelled reading of each machine before
	``start`` (two queries for all the machines)."""
	reading = frappe.qb.DocType(DOCTYPE)
	latest = (
		frappe.qb.from_(reading)
		.select(reading.equipment, Max(reading.reading_datetime).as_("at"))
		.where(reading.equipment.isin(names) & (reading.docstatus < 2) & (reading.reading_datetime < start))
		.groupby(reading.equipment)
		.run(as_dict=True)
	)
	if not latest:
		return {}
	at = {row.equipment: row.at for row in latest}
	out = {}
	for row in frappe.get_all(
		DOCTYPE,
		filters={
			"equipment": ["in", list(at)],
			"docstatus": ["<", 2],
			"reading_datetime": ["in", list(set(at.values()))],
		},
		fields=["equipment", "engine_hours", "reading_datetime"],
		order_by="creation asc",
	):
		if row.reading_datetime == at.get(row.equipment):
			out[row.equipment] = (flt(row.engine_hours), row.reading_datetime)  # the latest creation wins
	return out


@frappe.whitelist(methods=["GET"])
def get_daily_meter_status(date: str | None = None):
	"""Today's (or ``date``'s) daily reading state of each machine the user may read: ``missing``, ``draft`` (saved,
	waiting for approval) or ``approved`` (submitted), with the latest earlier reading and whether the machine has its
	opening reading. Read only.

	The machines come from ``frappe.get_list`` (the user's DocPerms and Company User Permissions). Their readings are
	read without the reading DocPerms, because a Card Meter Recorder reads only its own readings (``if_owner``) and
	must still see that another supervisor already read a machine today: only the state, the hours and the stopped
	flag of the machines the user may read are returned, and a reading's name only for the user's own reading."""
	_gate()
	day = getdate(date) if date else getdate(nowdate())
	start, end = day_bounds(day)
	machines = _daily_machines()
	names = [m.name for m in machines]
	today, openings, last = {}, set(), {}
	if names:
		for row in frappe.get_all(
			DOCTYPE,
			filters={
				"equipment": ["in", names],
				"source": DAILY,
				"docstatus": ["<", 2],
				"reading_datetime": ["between", [start, end]],
			},
			fields=[
				"name",
				"owner",
				"equipment",
				"engine_hours",
				"machine_stopped",
				"docstatus",
				"attachment",
			],
			order_by="creation asc",
		):
			today[row.equipment] = row
		openings = set(
			frappe.get_all(
				DOCTYPE,
				filters={"equipment": ["in", names], "source": OPENING, "docstatus": ["<", 2]},
				pluck="equipment",
			)
		)
		last = _latest_before(names, start)
	user = frappe.session.user
	out = []
	for machine in machines:
		reading = today.get(machine.name)
		previous = last.get(machine.name)
		out.append(
			{
				"equipment": machine.name,
				"equipment_name": machine.equipment_name,
				"project": machine.current_project,
				"state": MISSING if not reading else APPROVED if reading.docstatus == 1 else DRAFT,
				"reading": {
					"name": reading.name if reading.owner == user else None,
					"mine": reading.owner == user,
					"engine_hours": flt(reading.engine_hours),
					"machine_stopped": cint(reading.machine_stopped),
					"has_photo": bool(reading.attachment),
				}
				if reading
				else None,
				"has_opening": machine.name in openings,
				"last_engine_hours": previous[0] if previous else None,
				"last_reading_date": str(getdate(previous[1])) if previous else None,
			}
		)
	done = sum(1 for row in out if row["state"] != MISSING)
	# the list stops at MAX_MACHINES machines: ``truncated`` tells the page that more were left out
	return {
		"date": str(day),
		"total": len(out),
		"done": done,
		"truncated": len(machines) >= MAX_MACHINES,
		"machines": out,
	}


def _uploaded_photo():
	"""The bytes of the meter photo sent with the request (multipart field ``photo``), or None."""
	files = getattr(frappe.request, "files", None) if frappe.request else None
	upload = files.get(PHOTO_FIELD) if files else None
	if not upload:
		return None
	content = upload.stream.read()
	return content or None


def save_original_photo(content, kind, doctype, name, fieldname):
	"""Store ``content`` unchanged as a private File attached to ``doctype`` ``name`` and return its URL.

	Frappe's ``File.save_file`` would re-encode a JPEG when EXIF stripping is on, so the bytes are written through
	``File.write_file`` and the row is inserted as an already written file. The insert runs as the session user
	(File permissions and the write check on the attached record apply). A rollback deletes the written file."""
	if frappe.get_hooks("write_file"):
		# another app stores files elsewhere (e.g. object storage): its writer may change the bytes
		frappe.throw(
			_("This site stores files through another app; the original meter photo cannot be kept as sent.")
		)
	digest = get_content_hash(content)
	file_name = generate_file_name(
		name=f"{frappe.scrub(name)}-meter-{digest[-8:]}.{EXTENSIONS[kind]}", is_private=True
	)
	file_doc = frappe.new_doc("File")
	file_doc.update(
		{
			"file_name": file_name,
			"file_url": f"{PRIVATE_PREFIX}{file_name}",
			"is_private": 1,
			"attached_to_doctype": doctype,
			"attached_to_name": name,
			"attached_to_field": fieldname,
			"content_hash": digest,
			"file_size": len(content),
		}
	)
	file_doc._content = content
	file_doc.flags.new_file = True  # File.on_rollback deletes the written file if the request fails
	file_doc.write_file()
	# the blob is on disk: insert the row without File.save_file, which would rewrite (re-encode) it
	file_doc.flags.copy_from_existing_file = True
	frappe.form_dict.pop("file_size", None)  # File.validate prefers a request value over the real size
	file_doc.insert()
	# the path is built here (scrubbed record name, content hash, fixed extension), never from the request
	with open(file_doc.get_full_path(), "rb") as stored:  # nosemgrep
		if get_content_hash(stored.read()) != digest:
			frappe.throw(_("The meter photo was not stored as sent. Try again."))
	return file_doc.file_url


@frappe.whitelist(methods=["POST"])
def save_daily_reading(
	equipment: str,
	engine_hours: str | float | None = None,
	machine_stopped: int | str = 0,
	opening: int | str = 0,
	notes: str | None = None,
):
	"""Save today's daily reading (or, with ``opening``, the opening reading) of ``equipment`` as a DRAFT owned by the
	user, with the meter photo sent as the multipart file ``photo``. A stopped machine sends no hours and no photo:
	the server repeats its latest earlier reading. Nothing is submitted here."""
	_gate()
	machine = _machine(equipment)
	stopped = cint(machine_stopped)
	is_opening = cint(opening)
	if is_opening and stopped:
		frappe.throw(
			_("An opening reading needs the meter hours and its photo; it cannot be a stopped machine.")
		)
	notes = cstr(notes).strip() or None
	if notes and len(notes) > MAX_NOTES:
		frappe.throw(_("Notes are limited to {0} characters.").format(MAX_NOTES))
	content = _uploaded_photo()
	kind = None
	if stopped:
		hours = 0
	else:
		if engine_hours in (None, ""):
			frappe.throw(_("Enter the meter hours."))
		try:
			hours = float(engine_hours)
		except (TypeError, ValueError):
			frappe.throw(_("Enter the meter hours as a number."))
		if not math.isfinite(hours):
			frappe.throw(_("Enter the meter hours as a number."))
		if hours < 0:
			frappe.throw(_("Engine hours cannot be negative."))
		if not content:
			frappe.throw(_("Take a photo of the meter."))
	if content:
		kind = check_content(content, "", IMAGE_KINDS)

	doc = frappe.get_doc(
		{
			"doctype": DOCTYPE,
			"equipment": machine.name,
			"reading_datetime": now_datetime(),
			"engine_hours": hours,
			"source": OPENING if is_opening else DAILY,
			"machine_stopped": 0 if is_opening else stopped,
			"notes": notes,
		}
	)
	doc.insert()
	if content:
		doc.attachment = save_original_photo(content, kind, DOCTYPE, doc.name, "attachment")
		doc.save()
	return {
		"name": doc.name,
		"source": doc.source,
		"engine_hours": flt(doc.engine_hours),
		"machine_stopped": cint(doc.machine_stopped),
		"has_photo": bool(doc.attachment),
		"docstatus": doc.docstatus,
	}
