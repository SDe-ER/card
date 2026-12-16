# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""FR-217: daily and opening meter readings, the Card Meter Recorder role, the original meter photo and the Daily
Meter vs Card Hours report. Company B and its records are inserted raw (only the stored company matters to a
permission check); no role is widened; everything is rolled back."""

import io
import os
from unittest.mock import patch

import frappe
from frappe.core.doctype.file.utils import get_content_hash
from frappe.utils import add_days, getdate, nowdate
from werkzeug.datastructures import FileStorage, MultiDict

from card import meter_daily
from card.card.doctype.equipment_meter_reading.equipment_meter_reading import DAILY, OPENING
from card.card.report.daily_meter_vs_card_hours import daily_meter_vs_card_hours as report
from card.constants import EQUIPMENT_STATUS_ENDED, METER_TYPE_NONE
from card.install import CARD_METER_RECORDER_ROLE, CARD_ROLES
from card.patches.v4_20_0 import ensure_card_meter_recorder_role
from card.tests.maintenance_fixtures import MaintenanceBase
from card.tests.sample_files import png

READING = "Equipment Meter Reading"
RECORDER = "Card Meter Recorder"


def jpeg_with_exif(seed="meter"):
	"""A small JPEG that carries an EXIF block (orientation and a camera make), as a phone photo does."""
	from PIL import Image

	image = Image.new("RGB", (32, 24), (len(seed) * 7 % 255, 90, 160))
	exif = Image.Exif()
	exif[0x0112] = 6  # orientation: rotate 90 (a Frappe strip would rotate and re-encode)
	exif[0x010F] = "SDCE test camera"
	buffer = io.BytesIO()
	image.save(buffer, "JPEG", quality=90, exif=exif.tobytes())
	return buffer.getvalue()


class FakeRequest:
	"""The parts of a multipart request that card.meter_daily and File read."""

	def __init__(self, content, filename="IMG_0001.JPG"):
		self.files = MultiDict()
		if content is not None:
			self.files["photo"] = FileStorage(stream=io.BytesIO(content), filename=filename)
		self.method = "POST"
		self.headers = {}
		self.path = "/api/method/card.meter_daily.save_daily_reading"


class TestMeterDaily(MaintenanceBase):
	def setUp(self):
		super().setUp()
		self.recorder = self._user("rec", (RECORDER,))
		self.recorder2 = self._user("rec2", (RECORDER,))
		self.no_meter = self._equipment("NOMETER")
		frappe.db.set_value("Card Equipment", self.no_meter, "meter_type", METER_TYPE_NONE)
		frappe.db.set_value("Card Equipment", (self.eq, self.eq2), "meter_type", "ساعات")

	# ---------- helpers ----------
	def _draft(self, equipment, hours, when, source=DAILY, user="Administrator", **values):
		def make():
			doc = frappe.get_doc(
				{
					"doctype": READING,
					"equipment": equipment,
					"reading_datetime": when,
					"engine_hours": hours,
					"source": source,
					**values,
				}
			)
			doc.insert()
			return doc

		return self._as(user, make)

	def _photo_row(self, name, seed="photo"):
		"""Attach a PNG to the reading ``name`` (Administrator) and return its URL."""
		row = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"meter-{frappe.generate_hash(length=6)}.png",
				"content": png(seed),
				"is_private": 1,
				"attached_to_doctype": READING,
				"attached_to_name": name,
				"attached_to_field": "attachment",
			}
		).insert()
		return row.file_url

	def _approved(self, equipment, hours, when, source=DAILY, **values):
		doc = self._draft(equipment, hours, when, source=source, **values)
		if not values.get("machine_stopped"):
			doc.attachment = self._photo_row(doc.name, seed=f"{equipment}{when}")
			doc.save()
		doc.submit()
		return doc

	def _api_save(self, user, content=None, filename="IMG_0001.JPG", **kwargs):
		saved = getattr(frappe.local, "request", None)
		frappe.local.request = FakeRequest(content, filename)
		try:
			return self._as(user, meter_daily.save_daily_reading, **kwargs)
		finally:
			frappe.local.request = saved

	# ---------- role and patch ----------
	def test_recorder_role_is_a_card_role_and_the_patch_is_idempotent(self):
		self.assertEqual(CARD_METER_RECORDER_ROLE, RECORDER)
		self.assertIn(RECORDER, CARD_ROLES)
		frappe.db.delete("Has Role", {"role": RECORDER})
		frappe.db.delete("Role", {"name": RECORDER})
		ensure_card_meter_recorder_role.execute()
		ensure_card_meter_recorder_role.execute()
		self.assertEqual(frappe.db.count("Role", {"name": RECORDER}), 1)
		self.assertEqual(frappe.db.get_value("Role", RECORDER, "desk_access"), 1)

	def test_recorder_permissions_are_draft_only_and_own(self):
		rows = [p for p in frappe.get_meta(READING).permissions if p.role == RECORDER]
		self.assertEqual(len(rows), 1)
		row = rows[0]
		self.assertTrue(row.read and row.write and row.create and row.if_owner)
		for right in ("submit", "cancel", "amend", "delete", "share", "export"):
			self.assertFalse(row.get(right), right)
		equipment = [p for p in frappe.get_meta("Card Equipment").permissions if p.role == RECORDER]
		self.assertEqual([(p.permlevel, p.read, p.write, p.create) for p in equipment], [(0, 1, 0, 0)])

	def test_recorder_saves_a_draft_but_cannot_submit(self):
		doc = self._draft(self.eq, 100, f"{nowdate()} 08:00:00", user=self.recorder)
		self.assertEqual(doc.owner, self.recorder)
		doc.attachment = self._photo_row(doc.name)
		doc.save()

		def submit():
			frappe.get_doc(READING, doc.name).submit()

		with self.assertRaises(frappe.PermissionError):
			self._as(self.recorder, submit)
		self.assertEqual(frappe.db.get_value(READING, doc.name, "docstatus"), 0)
		self._as(self.supervisor, submit)
		self.assertEqual(frappe.db.get_value(READING, doc.name, "docstatus"), 1)

	def test_recorder_cannot_edit_another_recorders_draft(self):
		doc = self._draft(self.eq, 100, f"{nowdate()} 08:00:00", user=self.recorder)

		def edit():
			other = frappe.get_doc(READING, doc.name)
			other.engine_hours = 999
			other.save()

		with self.assertRaises(frappe.PermissionError):
			self._as(self.recorder2, edit)
		self.assertEqual(frappe.db.get_value(READING, doc.name, "engine_hours"), 100)

	# ---------- daily and opening rules ----------
	def test_one_daily_reading_a_day_drafts_included(self):
		day = "2026-11-02"
		first = self._draft(self.eq, 100, f"{day} 07:00:00")
		with self.assertRaises(frappe.ValidationError):
			self._draft(self.eq, 101, f"{day} 18:00:00")
		self._draft(self.eq, 102, "2026-11-03 07:00:00")  # the next day passes
		self._draft(self.eq2, 50, f"{day} 07:00:00")  # another machine passes
		self._draft(self.eq, 101, f"{day} 19:00:00", source="Weekly reading")  # another source passes
		frappe.get_doc(READING, first.name).delete()
		self._draft(self.eq, 101, f"{day} 18:00:00")  # free again once the draft is gone

	def test_a_cancelled_daily_reading_frees_its_day(self):
		day = "2026-11-02"
		first = self._approved(self.eq, 100, f"{day} 07:00:00")
		first.cancel()
		self._draft(self.eq, 100, f"{day} 09:00:00")

	def test_one_opening_reading_per_machine(self):
		self._draft(self.eq, 100, "2026-11-01 07:00:00", source=OPENING)
		with self.assertRaises(frappe.ValidationError):
			self._draft(self.eq, 120, "2026-11-05 07:00:00", source=OPENING)
		self._draft(self.eq2, 10, "2026-11-01 07:00:00", source=OPENING)

	def test_only_an_hour_meter_takes_daily_or_opening_readings(self):
		km = self._equipment("KM")
		frappe.db.set_value("Card Equipment", km, "meter_type", "كيلومترات")
		for machine in (self.no_meter, km):
			for source in (DAILY, OPENING):
				with self.subTest(machine=machine, source=source), self.assertRaises(frappe.ValidationError):
					self._draft(machine, 10, "2026-11-01 07:00:00", source=source)
			self._draft(machine, 10, "2026-11-01 07:00:00", source="Weekly reading")
		result = self._as(self.recorder, meter_daily.get_daily_meter_status)
		listed = {r["equipment"] for r in result["machines"]}
		self.assertNotIn(km, listed)
		self.assertNotIn(self.no_meter, listed)

	def test_recorder_cannot_amend_its_own_cancelled_reading(self):
		doc = self._draft(self.eq, 100, "2026-11-02 07:00:00", user=self.recorder)
		doc.attachment = self._photo_row(doc.name)
		doc.save()
		doc.submit()
		doc.cancel()

		def amend():
			amended = frappe.copy_doc(frappe.get_doc(READING, doc.name))
			amended.amended_from = doc.name
			amended.docstatus = 0
			amended.attachment = None
			amended.insert()

		with self.assertRaises(frappe.PermissionError):
			self._as(self.recorder, amend)
		self.assertFalse(frappe.db.exists(READING, {"amended_from": doc.name}))
		self._as(self.supervisor, amend)  # the approvers keep the amend right
		self.assertTrue(frappe.db.exists(READING, {"amended_from": doc.name}))

	def test_stopped_machine_repeats_the_latest_earlier_reading(self):
		self._approved(self.eq, 100, "2026-11-01 07:00:00", source=OPENING)
		self._draft(self.eq, 108, "2026-11-02 07:00:00")  # a draft counts
		stopped = self._draft(self.eq, 0, "2026-11-03 07:00:00", machine_stopped=1)
		self.assertEqual(stopped.engine_hours, 108)
		stopped.engine_hours = 500  # a client value is replaced by the server
		stopped.save()
		self.assertEqual(stopped.engine_hours, 108)

	def test_stopped_reading_is_approved_only_after_the_reading_it_repeats(self):
		self._approved(self.eq, 100, "2026-11-01 07:00:00", source=OPENING)
		draft = self._draft(self.eq, 108, "2026-11-02 07:00:00")
		draft.attachment = self._photo_row(draft.name)
		draft.save()
		stopped = self._draft(self.eq, 0, "2026-11-03 07:00:00", machine_stopped=1)
		with self.assertRaises(frappe.ValidationError):
			stopped.submit()
		self.assertEqual(frappe.db.get_value(READING, stopped.name, "docstatus"), 0)
		draft.submit()
		stopped.reload()
		stopped.submit()
		self.assertEqual((stopped.docstatus, stopped.engine_hours), (1, 108))

	def test_ended_machine_takes_no_new_daily_or_opening_reading(self):
		frappe.db.set_value("Card Equipment", self.eq, "status", EQUIPMENT_STATUS_ENDED)
		for source in (DAILY, OPENING):
			with self.subTest(source=source), self.assertRaises(frappe.ValidationError):
				self._draft(self.eq, 10, "2026-11-01 07:00:00", source=source)

	def test_stopped_machine_without_earlier_reading_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			self._draft(self.eq, 0, "2026-11-03 07:00:00", machine_stopped=1)

	def test_stopped_machine_is_never_a_reset(self):
		self._approved(self.eq, 100, "2026-11-01 07:00:00", source=OPENING)
		with self.assertRaises(frappe.ValidationError):
			self._draft(
				self.eq, 0, "2026-11-02 07:00:00", machine_stopped=1, is_meter_reset=1, reset_reason="x"
			)

	def test_stopped_flag_is_cleared_on_other_sources(self):
		doc = self._draft(self.eq, 100, "2026-11-01 07:00:00", source=OPENING, machine_stopped=1)
		self.assertEqual(doc.machine_stopped, 0)
		self.assertEqual(doc.engine_hours, 100)

	def test_daily_and_opening_need_the_photo_to_submit(self):
		for source, day in ((OPENING, "2026-11-01"), (DAILY, "2026-11-02")):
			with self.subTest(source=source):
				doc = self._draft(self.eq, 100, f"{day} 07:00:00", source=source)
				with self.assertRaises(frappe.ValidationError):
					doc.submit()
				doc.reload()
				doc.attachment = self._photo_row(doc.name, seed=source)
				doc.save()
				doc.submit()
				self.assertEqual(doc.docstatus, 1)
		stopped = self._draft(self.eq, 0, "2026-11-03 07:00:00", machine_stopped=1)
		stopped.submit()  # a stopped machine needs no photo
		self.assertEqual(stopped.docstatus, 1)
		weekly = self._draft(self.eq, 101, "2026-11-04 07:00:00", source="Weekly reading")
		weekly.submit()  # the older sources keep their optional photo
		self.assertEqual(weekly.docstatus, 1)

	# ---------- the original photo ----------
	def test_api_keeps_the_photo_byte_for_byte_with_exif_stripping_on(self):
		frappe.db.set_single_value("System Settings", "strip_exif_metadata_from_uploaded_images", 1)
		frappe.clear_cache()
		original = jpeg_with_exif()
		# control: Frappe's own upload path re-encodes this photo under the same setting
		control = frappe.get_doc(
			{"doctype": "File", "file_name": "control.jpg", "content": original, "is_private": 1}
		).insert()
		with open(control.get_full_path(), "rb") as stored:
			self.assertNotEqual(stored.read(), original)

		result = self._api_save(self.recorder, original, equipment=self.eq, engine_hours=1234.5, opening=1)
		doc = frappe.get_doc(READING, result["name"])
		self.assertEqual(
			(doc.source, doc.engine_hours, doc.docstatus, doc.owner), (OPENING, 1234.5, 0, self.recorder)
		)
		self.assertTrue(result["has_photo"])
		row = frappe.get_doc(
			"File", {"file_url": doc.attachment, "attached_to_doctype": READING, "attached_to_name": doc.name}
		)
		self.assertEqual(row.owner, self.recorder)
		self.assertTrue(row.is_private)
		self.assertTrue(row.file_name.endswith(".jpg"))
		with open(row.get_full_path(), "rb") as stored:
			self.assertEqual(stored.read(), original)
		self.assertEqual(row.content_hash, get_content_hash(original))
		self.assertEqual(row.file_size, len(original))

	def test_api_daily_reading_and_stopped_machine(self):
		self._api_save(
			self.recorder, png("open"), filename="o.png", equipment=self.eq, engine_hours=100, opening=1
		)
		stopped = self._api_save(self.recorder, None, equipment=self.eq, machine_stopped=1)
		self.assertEqual(
			(stopped["engine_hours"], stopped["machine_stopped"], stopped["has_photo"]), (100, 1, False)
		)
		with self.assertRaises(frappe.ValidationError):  # one daily reading a day
			self._api_save(self.recorder, png("again"), equipment=self.eq, engine_hours=101)

	def test_api_refusals(self):
		cases = (
			({"equipment": self.eq, "engine_hours": 10}, None),  # no photo
			({"equipment": self.eq}, png("x")),  # no hours
			({"equipment": self.eq, "engine_hours": -1}, png("x")),
			({"equipment": self.eq, "engine_hours": "abc"}, png("x")),
			({"equipment": self.eq, "engine_hours": "nan"}, png("x")),
			({"equipment": self.eq, "engine_hours": 1, "opening": 1, "machine_stopped": 1}, png("x")),
			({"equipment": self.eq, "machine_stopped": 1}, None),  # no earlier reading
			({"equipment": self.eq, "engine_hours": 1}, b"not an image"),
		)
		for kwargs, content in cases:
			with self.subTest(kwargs=kwargs), self.assertRaises(frappe.ValidationError):
				self._api_save(self.recorder, content, **kwargs)
		self.assertEqual(frappe.db.count(READING, {"equipment": self.eq}), 0)

	def test_api_refuses_other_company_unknown_machine_and_other_roles(self):
		for equipment in (self.eq_b, "NO-SUCH-MACHINE"):
			with self.subTest(equipment=equipment), self.assertRaises(frappe.PermissionError):
				self._api_save(self.recorder, png("b"), equipment=equipment, engine_hours=5)
		for user in (self.card_user, self.operator):
			with self.subTest(user=user), self.assertRaises(frappe.PermissionError):
				self._api_save(user, png("u"), equipment=self.eq, engine_hours=5)
		self.assertFalse(frappe.db.exists(READING, {"equipment": ["in", (self.eq, self.eq_b)]}))

	def test_rollback_removes_the_written_photo(self):
		original = jpeg_with_exif("rollback")
		with patch.object(frappe.model.document.Document, "save", side_effect=frappe.ValidationError("boom")):
			with self.assertRaises(frappe.ValidationError):
				self._api_save(self.recorder, original, equipment=self.eq, engine_hours=7)
		rows = frappe.get_all("File", filters={"content_hash": get_content_hash(original)}, pluck="name")
		self.assertEqual(len(rows), 1)
		path = frappe.get_doc("File", rows[0]).get_full_path()
		self.assertTrue(os.path.exists(path))
		frappe.db.rollback()
		self.assertFalse(os.path.exists(path))

	# ---------- status list ----------
	def test_status_lists_the_users_machines_and_writes_nothing(self):
		today = nowdate()
		self._approved(self.eq, 100, f"{add_days(today, -1)} 07:00:00", source=OPENING)
		self._draft(self.eq, 110, f"{today} 07:00:00", user=self.recorder)
		self._approved(self.eq2, 40, f"{add_days(today, -2)} 07:00:00", source=OPENING)
		other = self._draft(self.eq2, 0, f"{today} 07:00:00", user=self.recorder2, machine_stopped=1)
		writes = frappe.db.transaction_writes
		result = self._as(self.recorder, meter_daily.get_daily_meter_status)
		self.assertEqual(frappe.db.transaction_writes, writes)
		rows = {r["equipment"]: r for r in result["machines"]}
		self.assertNotIn(self.eq_b, rows)
		self.assertNotIn(self.no_meter, rows)
		self.assertEqual(rows[self.eq]["state"], "draft")
		self.assertEqual(rows[self.eq]["reading"]["engine_hours"], 110)
		self.assertTrue(rows[self.eq]["has_opening"])
		self.assertEqual(rows[self.eq]["last_engine_hours"], 100)
		self.assertTrue(rows[self.eq]["reading"]["mine"])
		self.assertTrue(rows[self.eq]["reading"]["name"])
		# another supervisor's reading of today: the machine is read, without that reading's name
		self.assertEqual(rows[self.eq2]["state"], "draft")
		self.assertEqual(
			(rows[self.eq2]["reading"]["mine"], rows[self.eq2]["reading"]["name"]), (False, None)
		)
		self.assertEqual(rows[self.eq2]["reading"]["engine_hours"], 40)
		self.assertEqual(rows[self.eq2]["reading"]["machine_stopped"], 1)
		self.assertTrue(rows[self.eq2]["has_opening"])
		self.assertNotIn(other.name, str(result))
		self.assertEqual(result["date"], str(getdate(today)))
		self.assertFalse(result["truncated"])
		self.assertEqual(result["done"], sum(1 for r in result["machines"] if r["state"] != "missing"))

	def test_status_is_refused_without_create(self):
		for user in (self.card_user, self.operator):
			with self.subTest(user=user), self.assertRaises(frappe.PermissionError):
				self._as(user, meter_daily.get_daily_meter_status)

	# ---------- report ----------
	def test_report_compares_meter_and_card_hours(self):
		self._approved(self.eq, 100, "2026-11-01 07:00:00", source=OPENING)
		self._approved(self.eq, 110, "2026-11-02 07:00:00")
		self._approved(self.eq, 0, "2026-11-03 07:00:00", machine_stopped=1)
		self._approved(self.eq, 125, "2026-11-04 07:00:00")
		self._approved(self.eq, 20, "2026-11-05 07:00:00", is_meter_reset=1, reset_reason="Meter replaced")
		self._card_day(self.eq, "2026-11-02", 10)
		self._card_day(self.eq, "2026-11-04", 9)
		self._card_day(self.eq, "2026-11-04", 4, docstatus=0)  # a draft card day never counts
		columns, data, _message, _chart, summary = self._as(
			self.manager,
			report.execute,
			{"company": self.A, "from_date": "2026-11-01", "to_date": "2026-11-30", "tolerance": 1},
		)
		self.assertTrue(columns)
		got = [(r["meter_hours"], r["card_hours"], r["status"], r["machine_stopped"]) for r in data]
		self.assertEqual(
			got,
			[
				(10, 10, report.MATCH, 0),
				(0, 0, report.MATCH, 1),
				(15, 9, report.METER_HIGHER, 0),
				(0, 0, report.RESET, 0),
			],
		)
		values = {s["label"]: s["value"] for s in summary}
		self.assertEqual(values["Compared pairs"], 3)
		self.assertEqual(values["Differences"], 1)

	def test_report_starts_from_the_reading_before_the_period_and_is_company_scoped(self):
		self._approved(self.eq, 100, "2026-10-31 07:00:00", source=OPENING)
		self._approved(self.eq, 105, "2026-11-01 07:00:00")
		_c, data, *_ = self._as(
			self.manager,
			report.execute,
			{"company": self.A, "from_date": "2026-11-01", "to_date": "2026-11-30"},
		)
		self.assertEqual([(r["meter_start"], r["meter_end"]) for r in data], [(100, 105)])
		with self.assertRaises(frappe.PermissionError):
			self._as(
				self.manager,
				report.execute,
				{"company": self.B, "from_date": "2026-11-01", "to_date": "2026-11-30"},
			)
