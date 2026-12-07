# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""WhatsApp intake (#52): queued messages of registered senders become draft fills and transports.

The site's WhatsApp integration is not a dependency of CARD, so the tests use a stand-in "WhatsApp Message"
DocType with the fields CARD reads. On a site that has a real one the tests are skipped: they never write
real messages."""

import base64
import hashlib
import importlib.util
import io
import os

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_to_date, getdate, now_datetime
from PIL import Image

from card import whatsapp_intake as intake
from card.tests.diesel_price import set_diesel_price
from card.tests.http_methods import declared_methods
from card.tests.test_controllers import _ensure_masters
from card.tests.test_settings_wiring import _role_user, _set

MESSAGE = intake.MESSAGE
LEDGER = ("Purchase Invoice", "Payment Entry", "Journal Entry", "GL Entry")


def _ensure_message_doctype():
	"""True when the stand-in is in place, False when the site has a real WhatsApp Message."""
	if frappe.db.exists("DocType", MESSAGE):
		return bool(frappe.db.get_value("DocType", MESSAGE, "custom"))
	frappe.get_doc(
		{
			"doctype": "DocType",
			"name": MESSAGE,
			"module": "Custom",
			"custom": 1,
			"autoname": "hash",
			"fields": [
				{"fieldname": "type", "fieldtype": "Data", "label": "Type"},
				{"fieldname": "from", "fieldtype": "Data", "label": "From"},
				{"fieldname": "content_type", "fieldtype": "Data", "label": "Content Type"},
				{"fieldname": "message", "fieldtype": "Small Text", "label": "Message"},
				{"fieldname": "attach", "fieldtype": "Attach", "label": "Attach"},
				{"fieldname": "message_timestamp", "fieldtype": "Datetime", "label": "Message Timestamp"},
				{"fieldname": "is_history", "fieldtype": "Check", "label": "Is History"},
			],
			"permissions": [{"role": "System Manager", "read": 1, "write": 1, "create": 1, "delete": 1}],
		}
	).insert(ignore_permissions=True)
	return True


def _sha(content):
	return hashlib.sha256(content).hexdigest()


def _qr(
	seller="Test Seller",
	vat_number="300000000000003",
	timestamp="2026-12-07T10:00:00Z",
	total="115.00",
	vat="15.00",
):
	data = b""
	for tag, value in enumerate((seller, vat_number, timestamp, total, vat), start=1):
		raw = value.encode()
		data += bytes([tag, len(raw)]) + raw
	return base64.b64encode(data).decode()


class TestWhatsAppIntake(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._m = _ensure_masters()
		cls.stand_in = _ensure_message_doctype()
		if cls.stand_in:
			intake.sync_custom_fields()
			frappe.db.commit()  # nosemgrep -- test bootstrap: the DocType and its fields are schema

	def setUp(self):
		if not self.stand_in:
			self.skipTest("the site has a real WhatsApp Message DocType")
		frappe.set_user("Administrator")
		self.token = frappe.generate_hash(length=8)
		self.company = self._m["company"]
		_set("period_lock_date", None)
		_set("diesel_supplier", None)
		_set("diesel_supplier_policy", "متغير")
		set_diesel_price(self.company, 1.79)
		self.project = self._project()
		supplier = frappe.new_doc("Supplier")
		supplier.supplier_name = "TEST-WAI-SUP-" + self.token
		supplier.supplier_group = self._m["supplier_group"]
		self.supplier = supplier.insert(ignore_permissions=True).name
		self.reviewer = _role_user("Card Manager")
		self.diesel = self._sender(
			"9665" + self.token[:4] + "0001", intake.DIESEL, review_note="Check the delivery charge."
		)
		self.crusher = self._sender(
			"9665" + self.token[:4] + "0002",
			intake.CRUSHER_TRANSPORT,
			transport_method="Truck Head",
			rates=[{"item_kind": "Crusher", "fixed_amount": 1200}],
		)
		self.winch = self._sender(
			"9665" + self.token[:4] + "0003",
			intake.UNIT_TRANSPORT,
			transport_method="Winch",
			rates=[{"item_kind": "Generator", "fixed_amount": 700}],
			review_user=self.reviewer,
		)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		# the rollback removes the File rows, not the files written to the site folder
		folder = frappe.get_site_path("private", "files")
		for name in os.listdir(folder):
			if self.token in name:
				os.remove(os.path.join(folder, name))

	# ---------- helpers ----------
	def _project(self):
		project = frappe.new_doc("Project")
		project.project_name = "TEST-WAI-PRJ-" + frappe.generate_hash(length=8)
		project.company = self.company
		project.cost_center = frappe.db.get_value("Company", self.company, "cost_center")
		return project.insert(ignore_permissions=True).name

	def _equipment(self):
		equipment = frappe.new_doc("Card Equipment")
		equipment.company = self.company
		equipment.equipment_type = self._m["etype"]
		equipment.equipment_name = "TEST-WAI-EQ-" + frappe.generate_hash(length=8)
		equipment.ownership = "ملك"  # owned: no supplier needed
		equipment.rate_type = "باليوم"
		equipment.rate = 750
		equipment.daily_hours = 10
		equipment.insert(ignore_permissions=True)
		return equipment

	def _sender(self, phone, role, **values):
		return frappe.get_doc(
			{
				"doctype": intake.SENDER,
				"phone": phone,
				"person_name": "Test sender " + role,
				"company": self.company,
				"intake_role": role,
				"supplier": self.supplier,
				**values,
			}
		).insert()

	def _photo(self, label):
		buffer = io.BytesIO()
		seed = hashlib.sha256(f"{label}{self.token}".encode()).digest()
		# PNG: Frappe may rewrite an uploaded JPEG (EXIF strip), a PNG is stored as sent
		Image.new("RGB", (8, 8), tuple(seed[:3])).save(buffer, "PNG")
		return buffer.getvalue()

	def _message(
		self, sender, content=None, text="", minutes_ago=0, content_type=None, status=intake.PENDING
	):
		doc = frappe.get_doc(
			{
				"doctype": MESSAGE,
				"type": "Incoming",
				"from": sender.phone if hasattr(sender, "phone") else sender,
				"content_type": content_type or ("image" if content else "text"),
				"message": text,
				"message_timestamp": add_to_date(now_datetime(), minutes=-minutes_ago),
			}
		).insert()
		if content:
			file = frappe.get_doc(
				{
					"doctype": "File",
					"file_name": f"wai-{self.token}-{frappe.generate_hash(length=6)}.png",
					"content": content,
					"is_private": 1,
					"attached_to_doctype": MESSAGE,
					"attached_to_name": doc.name,
					"attached_to_field": "attach",
				}
			).insert()
			doc.db_set("attach", file.file_url)
		doc.db_set(intake.STATUS_FIELD, status)
		return doc

	def _fill_messages(self, gap=5):
		opening, closing = self._photo("o"), self._photo("c")
		first = self._message(self.diesel, opening, minutes_ago=30 + gap)
		second = self._message(self.diesel, closing, "3 excavators", minutes_ago=30)
		return first, second, opening, closing

	def _fill_payload(self, first, second, **more):
		return {
			"opening_message": first.name,
			"closing_message": second.name,
			"opening_reading": 0,
			"closing_reading": 1702,
			"project": self.project,
			**more,
		}

	def _submit(self, messages, kind, payload=None, text="read by the test"):
		return intake.submit_extraction(
			frappe.as_json([m.name for m in messages]), kind, frappe.as_json(payload or {}), text
		)

	def _status(self, message):
		return frappe.db.get_value(
			MESSAGE,
			message.name,
			[
				intake.STATUS_FIELD,
				"card_intake_doctype",
				"card_intake_docname",
				"card_intake_error",
				"card_extracted_text",
			],
			as_dict=True,
		)

	def _file_hash(self, doctype, name, url):
		row = frappe.db.get_value(
			"File", {"attached_to_doctype": doctype, "attached_to_name": name, "file_url": url}
		)
		return _sha(frappe.get_doc("File", row).get_content(encodings=()))

	# ---------- queue ----------
	def test_status_of_a_new_message(self):
		status = intake.card_whatsapp_intake_status
		known, unknown = self.diesel.phone, "966500000000"
		message = lambda **values: frappe._dict(type="Incoming", content_type="text", **values)  # noqa: E731
		self.assertEqual(status(message(**{"from": known})), intake.PENDING)
		self.assertEqual(status(message(**{"from": "+" + known[:3] + " " + known[3:]})), intake.PENDING)
		self.assertEqual(status(message(**{"from": unknown})), intake.IGNORED)
		self.assertEqual(
			status(frappe._dict(type="Incoming", content_type="image", **{"from": unknown})),
			intake.NEEDS_REVIEW,
		)
		self.assertEqual(status(frappe._dict(type="Outgoing", content_type="text", to=known)), intake.IGNORED)
		self.assertEqual(status(message(is_history=1, **{"from": known})), intake.IGNORED)
		self.assertEqual(
			status(frappe._dict(type="Incoming", content_type="reaction", **{"from": known})), intake.IGNORED
		)
		self.diesel.enabled = 0
		self.diesel.save()
		self.assertEqual(status(message(**{"from": known})), intake.IGNORED)

	def test_the_queue_flow_sets_the_status(self):
		if not importlib.util.find_spec("frappe.automation_engine"):
			self.skipTest("this Frappe version has no Automation Flow")
		from frappe.automation_engine.registry import clear_automation_cache
		from frappe.automation_engine.runner import execute_automation

		flow = intake.install_queue_flow("Administrator", enable=1)
		self.assertEqual(intake.install_queue_flow("Administrator"), flow)  # created once
		clear_automation_cache()
		doc = frappe.get_doc(
			{"doctype": MESSAGE, "type": "Incoming", "from": self.diesel.phone, "content_type": "image"}
		).insert()
		row = frappe.db.get_value(
			"Automation Trigger Queue", {"automation": flow, "ref_name": doc.name}, "name"
		)
		self.assertTrue(row)
		execute_automation(row)
		self.assertEqual(frappe.db.get_value(MESSAGE, doc.name, intake.STATUS_FIELD), intake.PENDING)
		self.assertTrue(frappe.db.exists("Automation Run", {"automation": flow}))
		clear_automation_cache()

	def test_get_pending_lists_the_queue_and_writes_nothing(self):
		first, second, opening, _closing = self._fill_messages()
		self._message(self.diesel, text="done", status=intake.PROCESSED)
		before = frappe.db.get_value(MESSAGE, first.name, "modified")
		rows = [row for row in intake.get_pending(200) if row["from"] == self.diesel.phone]
		self.assertEqual([row["name"] for row in rows], [first.name, second.name])
		self.assertEqual(rows[0]["sha256"], _sha(opening))
		self.assertEqual(rows[0]["sender"]["intake_role"], intake.DIESEL)
		self.assertEqual(frappe.db.get_value(MESSAGE, first.name, "modified"), before)
		self.assertEqual(self._status(first)[intake.STATUS_FIELD], intake.PENDING)
		intake.download_attachment(first.name)
		self.assertEqual(frappe.local.response.filecontent, opening)

	def test_http_methods(self):
		self.assertEqual(declared_methods(intake.get_pending), ["GET"])
		self.assertEqual(declared_methods(intake.download_attachment), ["GET"])
		self.assertEqual(declared_methods(intake.submit_extraction), ["POST"])

	# ---------- diesel ----------
	def test_diesel_messages_become_one_draft_fill_with_the_original_photos(self):
		ledger = {doctype: frappe.db.count(doctype) for doctype in LEDGER}
		first, second, opening, closing = self._fill_messages()
		out = self._submit([first, second], "diesel", self._fill_payload(first, second, equipment=[]))
		self.assertEqual((out["status"], out["doctype"]), (intake.PROCESSED, intake.FILL))
		fill = frappe.get_doc(intake.FILL, out["name"])
		self.assertEqual((fill.docstatus, fill.review_status), (0, "Draft"))
		self.assertEqual(
			(fill.company, fill.project, fill.supplier), (self.company, self.project, self.supplier)
		)
		self.assertEqual((fill.litres, fill.date), (1702, getdate(second.message_timestamp)))
		self.assertTrue(fill.source_key.startswith("wa:"))
		self.assertIn(f"{first.name} SHA-256 {_sha(opening)}", fill.source_messages)
		self.assertEqual(fill.source_caption, "3 excavators")
		self.assertEqual(fill.review_notes, "Check the delivery charge.")
		# the same stored files, byte for byte
		self.assertEqual(
			(fill.opening_photo, fill.closing_photo), (first.reload().attach, second.reload().attach)
		)
		self.assertEqual(self._file_hash(intake.FILL, fill.name, fill.opening_photo), _sha(opening))
		self.assertEqual(self._file_hash(intake.FILL, fill.name, fill.closing_photo), _sha(closing))
		for message in (first, second):
			status = self._status(message)
			self.assertEqual(
				(status[intake.STATUS_FIELD], status.card_intake_doctype, status.card_intake_docname),
				(intake.PROCESSED, intake.FILL, fill.name),
			)
			self.assertEqual(status.card_extracted_text, "read by the test")
		self.assertEqual({doctype: frappe.db.count(doctype) for doctype in LEDGER}, ledger)

	def test_a_second_call_returns_the_first_draft(self):
		first, second, _o, _c = self._fill_messages()
		payload = self._fill_payload(first, second)
		out = self._submit([first, second], "diesel", payload)
		again = self._submit([second, first], "diesel", {**payload, "closing_reading": 9999})
		self.assertEqual((again["name"], again["existing"]), (out["name"], True))
		self.assertEqual(frappe.db.count(intake.FILL, {"project": self.project}), 1)
		self.assertEqual(frappe.db.get_value(intake.FILL, out["name"], "litres"), 1702)
		# the same key also stops a draft when the messages were put back in the queue
		for message in (first, second):
			frappe.db.set_value(MESSAGE, message.name, intake.STATUS_FIELD, intake.PENDING)
		third = self._submit([first, second], "diesel", payload)
		self.assertEqual(third["name"], out["name"])
		self.assertEqual(frappe.db.count(intake.FILL, {"project": self.project}), 1)

	def test_photos_more_than_20_minutes_apart_are_not_one_fill(self):
		first, second, _o, _c = self._fill_messages(gap=21)
		out = self._submit([first, second], "diesel", self._fill_payload(first, second))
		self.assertEqual(out["status"], intake.NEEDS_REVIEW)
		self.assertIn("20 minutes", out["error"])
		self.assertEqual(frappe.db.count(intake.FILL, {"project": self.project}), 0)
		status = self._status(first)
		self.assertEqual(
			(status[intake.STATUS_FIELD], status.card_intake_docname), (intake.NEEDS_REVIEW, None)
		)
		self.assertIn("20 minutes", status.card_intake_error)
		# a message that waits for a person is not processed again
		self.assertRaises(frappe.ValidationError, self._submit, [first, second], "diesel", {})

	def test_an_unknown_project_makes_no_draft_and_unknown_equipment_a_review(self):
		first, second, _o, _c = self._fill_messages()
		out = self._submit(
			[first, second], "diesel", self._fill_payload(first, second, project="No such project")
		)
		self.assertEqual(out["status"], intake.NEEDS_REVIEW)
		self.assertEqual(frappe.db.count(intake.FILL, {"supplier": self.supplier}), 0)
		self.assertFalse(frappe.db.exists("Project", {"project_name": "No such project"}))

		third, fourth, _o, _c = self._fill_messages()
		equipment = self._equipment()
		payload = self._fill_payload(
			third, fourth, equipment=[equipment.equipment_name.lower(), "blue loader"]
		)
		out = self._submit([third, fourth], "diesel", payload)
		fill = frappe.get_doc(intake.FILL, out["name"])
		self.assertEqual(
			(out["status"], fill.docstatus, fill.review_status), (intake.PROCESSED, 0, "Needs Review")
		)
		self.assertEqual(
			[(row.card_equipment, row.match_status) for row in fill.equipment_filled],
			[(equipment.name, "Matched"), (None, "Unmatched")],
		)
		self.assertIn("blue loader", fill.review_notes)

	def test_a_fill_needs_the_closing_photo_and_a_diesel_sender(self):
		first, second, _o, _c = self._fill_messages()
		out = self._submit(
			[first], "diesel", {"closing_message": second.name, "closing_reading": 5, "project": self.project}
		)
		self.assertEqual(out["status"], intake.NEEDS_REVIEW)
		photo = self._message(self.crusher, self._photo("x"))
		out = self._submit(
			[photo], "diesel", {"closing_message": photo.name, "closing_reading": 5, "project": self.project}
		)
		self.assertEqual(out["status"], intake.NEEDS_REVIEW)
		self.assertEqual(frappe.db.count(intake.FILL, {"project": self.project}), 0)

	# ---------- transport ----------
	def test_a_crusher_move_takes_method_and_amount_from_the_sender(self):
		equipment = self._equipment()
		content = self._photo("t")
		message = self._message(self.crusher, content, "crusher to the new site")
		payload = {"items": [{"equipment": equipment.equipment_name}], "project": self.project}
		out = self._submit([message], "transport", payload)
		move = frappe.get_doc(intake.TRANSPORT, out["name"])
		self.assertEqual((out["status"], move.docstatus), (intake.PROCESSED, 0))
		self.assertEqual(
			(move.transport_method, move.project, move.intake_channel),
			("Truck Head", self.project, "WhatsApp"),
		)
		self.assertEqual([row.card_equipment for row in move.items], [equipment.name])
		# the cost responsibility is the reviewer's: the configured amount is a note, nothing is costed
		self.assertEqual((move.responsibility, move.amount), (intake.RESPONSIBILITY_REVIEW, 0))
		self.assertIn("1200", move.remarks)
		self.assertTrue(move.intake_source_key.startswith("wa:"))
		self.assertEqual(
			(move.intake_evidence, move.intake_evidence_hash), (message.reload().attach, _sha(content))
		)
		self.assertEqual(self._submit([message], "transport", payload)["name"], move.name)

	def test_a_sender_may_charge_the_destination_project(self):
		self.crusher.charge_destination_project = 1
		self.crusher.save()
		equipment = self._equipment()
		message = self._message(self.crusher, text="crusher to the new site")
		out = self._submit([message], "transport", {"items": [equipment.name], "project": self.project})
		move = frappe.get_doc(intake.TRANSPORT, out["name"])
		self.assertEqual((move.responsibility, move.amount), (intake.COMPANY_BEARS, 1200))
		self.assertEqual((move.cost_project, move.transport_supplier), (self.project, self.supplier))
		self.assertEqual((move.docstatus, move.intake_evidence), (0, None))

	def _move(self, sender, kind=None, project=None):
		"""One text message of `sender` about one machine of `kind`; returns (result, message, transport)."""
		equipment = self._equipment()
		message = self._message(sender, text="move")
		item = {"equipment": equipment.name, **({"kind": kind} if kind else {})}
		out = self._submit([message], "transport", {"items": [item], "project": project or self._project()})
		return out, message, frappe.get_doc(intake.TRANSPORT, out["name"])

	def _todos(self, move):
		return frappe.get_all(
			"ToDo",
			filters={"reference_type": intake.TRANSPORT, "reference_name": move.name},
			fields=["allocated_to", "description", "status"],
		)

	def test_a_generator_costs_700_and_a_crusher_1200(self):
		for sender in (self.winch, self.crusher):
			sender.charge_destination_project = 1
			sender.save()
		emails = frappe.db.count("Email Queue")
		out, message, move = self._move(self.winch, "Generator")
		self.assertEqual(
			(out["status"], move.amount, move.transport_method), (intake.PROCESSED, 700, "Winch")
		)
		self.assertEqual(self._status(message)[intake.STATUS_FIELD], intake.PROCESSED)
		out, _message, move = self._move(self.crusher)  # a crusher sender: the kind need not be stated
		self.assertEqual(
			(out["status"], move.amount, move.responsibility), (intake.PROCESSED, 1200, intake.COMPANY_BEARS)
		)
		out, _message, move = self._move(self.winch, "generator")  # the kind is matched without case
		self.assertEqual(move.amount, 700)
		self.assertEqual(self._todos(move), [])
		self.assertEqual(frappe.db.count("Email Queue"), emails)

	def test_a_kind_without_a_rate_gives_a_draft_without_an_amount_and_a_todo(self):
		self.winch.charge_destination_project = 1
		self.winch.save()
		emails = frappe.db.count("Email Queue")
		for kind, named in (("Room", "Room"), ("Water tank", "Water tank"), (None, "not stated")):
			out, message, move = self._move(self.winch, kind)
			reason = f"New item kind - price not set: {named}"
			self.assertEqual(
				(out["status"], out["doctype"], out["error"]), (intake.NEEDS_REVIEW, intake.TRANSPORT, reason)
			)
			self.assertEqual(
				(move.docstatus, move.amount, move.responsibility, move.cost_project),
				(0, 0, intake.RESPONSIBILITY_REVIEW, None),
			)
			self.assertIn(reason, move.remarks)
			status = self._status(message)
			self.assertEqual(
				(status[intake.STATUS_FIELD], status.card_intake_docname, status.card_intake_error),
				(intake.NEEDS_REVIEW, move.name, reason),
			)
			todos = self._todos(move)
			self.assertEqual([(t.allocated_to, t.status) for t in todos], [(self.reviewer, "Open")])
			self.assertIn(reason, todos[0].description)
			# a second call returns the same draft and adds no second ToDo
			again = self._submit([message], "transport", {"items": [move.items[0].card_equipment]})
			self.assertEqual((again["name"], again["existing"]), (move.name, True))
			self.assertEqual(len(self._todos(move)), 1)
		self.assertEqual(frappe.db.count("Email Queue"), emails)

	def test_a_mixed_move_is_not_priced_from_the_known_kind(self):
		self.winch.charge_destination_project = 1
		self.winch.save()
		generator, room = self._equipment(), self._equipment()
		message = self._message(self.winch, text="generator and room")
		items = [{"equipment": generator.name, "kind": "Generator"}, {"equipment": room.name, "kind": "Room"}]
		out = self._submit([message], "transport", {"items": items, "project": self.project})
		move = frappe.get_doc(intake.TRANSPORT, out["name"])
		self.assertEqual((out["status"], move.amount), (intake.NEEDS_REVIEW, 0))
		self.assertEqual(out["error"], "New item kind - price not set: Room")

	def test_a_new_rate_row_prices_the_next_message(self):
		self.winch.charge_destination_project = 1
		self.winch.save()
		out, first, move = self._move(self.winch, "Room")
		self.assertEqual((out["status"], move.amount), (intake.NEEDS_REVIEW, 0))
		self.winch.append("rates", {"item_kind": "Room", "fixed_amount": 450})
		self.winch.save()
		out, _message, later = self._move(self.winch, "Room")
		self.assertEqual((out["status"], later.amount), (intake.PROCESSED, 450))
		self.assertEqual(self._todos(later), [])
		# the first draft keeps its empty amount: a person finishes it. Put back in the queue, its message
		# returns to Needs Review with the same reason, not to Processed, and no second ToDo is made
		frappe.db.set_value(MESSAGE, first.name, intake.STATUS_FIELD, intake.PENDING)
		again = self._submit([first], "transport", {"items": [move.items[0].card_equipment]})
		self.assertEqual((again["status"], again["name"]), (intake.NEEDS_REVIEW, move.name))
		self.assertIn("Room", again["error"])
		self.assertEqual(len(self._todos(move)), 1)
		self.assertEqual(frappe.db.get_value(intake.TRANSPORT, move.name, "amount"), 0)

	def test_a_rate_row_needs_a_kind_and_an_amount(self):
		self.winch.append("rates", {"item_kind": "Room", "fixed_amount": 0})
		self.assertRaises(frappe.ValidationError, self.winch.save)
		self.winch.reload()
		self.winch.append("rates", {"item_kind": "generator", "fixed_amount": 5})
		self.assertRaises(frappe.ValidationError, self.winch.save)

	def test_unknown_equipment_makes_no_transport(self):
		message = self._message(self.crusher, text="crusher")
		out = self._submit([message], "transport", {"items": ["No such machine"], "project": self.project})
		self.assertEqual(out["status"], intake.NEEDS_REVIEW)
		self.assertEqual(frappe.db.count(intake.TRANSPORT, {"project": self.project}), 0)
		self.assertFalse(frappe.db.exists("Card Equipment", {"equipment_name": "No such machine"}))

	# ---------- other kinds ----------
	def test_invoices_and_voice_messages_wait_for_a_person(self):
		ledger = {doctype: frappe.db.count(doctype) for doctype in LEDGER}
		invoice = self._message(self.diesel, self._photo("i"), content_type="document")
		payload = {
			"qr": _qr(),
			"vat_number": "300000000000003",
			"total": 115,
			"vat": "15.00",
			"date": "2026-12-07",
		}
		out = self._submit([invoice], "invoice", payload)
		self.assertEqual(out["status"], intake.NEEDS_REVIEW)
		self.assertIn("match the QR", out["error"])
		other = self._message(self.diesel, self._photo("j"), content_type="document")
		out = self._submit([other], "invoice", {**payload, "total": 120})
		self.assertIn("differ from the QR (total)", out["error"])
		voice = self._message(self.diesel, self._photo("v"), content_type="audio")
		self.assertEqual(self._submit([voice], "audio")["status"], intake.NEEDS_REVIEW)
		self.assertEqual({doctype: frappe.db.count(doctype) for doctype in LEDGER}, ledger)
		self.assertRaises(ValueError, intake.decode_zatca_qr, base64.b64encode(b"\x01\x05ab").decode())

	def test_a_message_of_an_unregistered_sender_is_not_processed(self):
		message = self._message("966500000000", self._photo("u"))
		out = self._submit(
			[message],
			"diesel",
			{"closing_message": message.name, "closing_reading": 5, "project": self.project},
		)
		self.assertEqual(out["status"], intake.NEEDS_REVIEW)
		outgoing = self._message(self.diesel, text="sent")
		outgoing.db_set("type", "Outgoing")
		self.assertRaises(frappe.ValidationError, self._submit, [outgoing], "diesel", {})

	# ---------- access ----------
	def test_a_user_without_the_messages_gets_nothing(self):
		first, second, _o, _c = self._fill_messages()
		user = _role_user("Card Manager", "Accounts Manager")
		frappe.set_user(user)
		try:
			self.assertRaises(frappe.PermissionError, intake.get_pending)
			self.assertRaises(frappe.PermissionError, intake.download_attachment, first.name)
			self.assertRaises(
				frappe.PermissionError,
				self._submit,
				[first, second],
				"diesel",
				self._fill_payload(first, second),
			)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self._status(first)[intake.STATUS_FIELD], intake.PENDING)
		self.assertEqual(frappe.db.count(intake.FILL, {"project": self.project}), 0)
		self.assertFalse(frappe.has_permission(intake.SENDER, "read", user=user))

	# ---------- files ----------
	def test_the_file_of_another_record_is_never_served_or_attached(self):
		other = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"wai-{self.token}-other.png",
				"content": self._photo("other"),
				"is_private": 1,
				"attached_to_doctype": "Project",
				"attached_to_name": self.project,
			}
		).insert()
		message = self._message(self.diesel, content_type="image")
		message.db_set("attach", other.file_url)
		self.assertRaises(frappe.ValidationError, intake.download_attachment, message.name)
		row = next(row for row in intake.get_pending(200) if row["name"] == message.name)
		self.assertEqual(row["sha256"], None)
		self.assertTrue(row["file_error"])
		out = self._submit(
			[message],
			"diesel",
			{"closing_message": message.name, "closing_reading": 5, "project": self.project},
		)
		self.assertEqual(out["status"], intake.NEEDS_REVIEW)
		self.assertEqual(frappe.db.count(intake.FILL, {"project": self.project}), 0)
		self.assertEqual(frappe.db.count("File", {"file_url": other.file_url}), 1)

	def test_a_photo_whose_file_is_not_stored_waits(self):
		equipment = self._equipment()
		message = self._message(self.crusher, content_type="image")
		row = next(row for row in intake.get_pending(200) if row["name"] == message.name)
		self.assertTrue(row["file_missing"])
		out = self._submit([message], "transport", {"items": [equipment.name], "project": self.project})
		self.assertEqual(out["status"], intake.NEEDS_REVIEW)
		self.assertIn("not stored", out["error"])
		self.assertEqual(frappe.db.count(intake.TRANSPORT, {"project": self.project}), 0)

	def test_malformed_requests_are_refused(self):
		first, second, _o, _c = self._fill_messages()
		for names in ("5", "[{}]", '["a", 1]', "not json", "[]"):
			self.assertRaises(frappe.ValidationError, intake.submit_extraction, names, "diesel", "{}")
		self.assertRaises(
			frappe.ValidationError, intake.submit_extraction, frappe.as_json([first.name]), "diesel", "[1]"
		)
		out = self._submit(
			[first, second], "diesel", self._fill_payload(first, second, closing_reading="nan")
		)
		self.assertEqual(out["status"], intake.NEEDS_REVIEW)
		self.assertEqual(frappe.db.count(intake.FILL, {"project": self.project}), 0)
