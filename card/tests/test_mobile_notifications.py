# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Issue #360 (FR-200): the CARD Mobile notifications inbox and the return notification.

Proven here:

- returning a daily log makes one in-app Notification Log for each preparer, never for the returner;
- it never sends or queues an email (no Email Queue row), whatever the recipient's Notification Settings say, and a
  positive control shows that the probe can see an email when Frappe would send one;
- a retry makes no second log; the reason is stored escaped and read back as plain text;
- the inbox reads, counts and marks only the session user's own logs about a CARD daily log; another user's name is
  refused like an unknown one and its row stays unread; a read marks nothing and writes nothing.

All data is per-test and rolled back; no role is widened."""

from unittest.mock import patch

import frappe
from frappe.api import v1
from frappe.desk.doctype.notification_log.notification_log import get_skip_email_types
from frappe.model.document import Document
from frappe.utils import add_days, nowdate

from card import mobile_notifications as inbox
from card.tests import test_daily_log as daily_log_tests
from card.tests.test_customer import _CustomerCardsBase

LOG = "Card Daily Log"
NOTIFICATION = "Notification Log"
RETURNED = "Returned for correction"


class TestMobileNotifications(_CustomerCardsBase):
	_user = daily_log_tests.TestDailyLog._user
	_doc = daily_log_tests.TestDailyLog._doc
	_log = daily_log_tests.TestDailyLog._log
	_set_status = daily_log_tests.TestDailyLog._set_status
	_company_b = daily_log_tests.TestDailyLog._company_b

	def setUp(self):
		super().setUp()
		self.day = add_days(nowdate(), -2)
		self.eq = self._equipment()
		self.operator = self._user("nop", ("Card Operator",), company=self.company)
		self.other = self._user("nop2", ("Card Operator",), company=self.company)
		self.manager = self._user("nmgr", ("Card Manager",), company=self.company)
		self.supervisor = self._user("nsup", ("Card Supervisor",), company=self.company)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.form_dict = frappe._dict()
		super().tearDown()

	# ---------- helpers ----------
	def _returned(self, reason="Check the meter and send it again."):
		doc = self._log()
		return self._set_status(doc, RETURNED, self.manager, reason)

	def _logs(self, user, **filters):
		return frappe.get_all(
			NOTIFICATION,
			filters={"for_user": user, **filters},
			fields=["*"],
			order_by="creation asc, name asc",
		)

	def _as(self, user, fn, **kwargs):
		frappe.set_user(user)
		try:
			return fn(**kwargs)
		finally:
			frappe.set_user("Administrator")

	def _add(
		self,
		user,
		document_type=LOG,
		name="CDL-X",
		link="/cdms/daily-logs/CDL-X?notice=returned",
		type_=inbox.NOTIFICATION_TYPE,
	):
		return frappe.get_doc(
			{
				"doctype": NOTIFICATION,
				"for_user": user,
				"type": type_,
				"subject": "Subject " + name,
				"email_content": "Body",
				"document_type": document_type,
				"document_name": name,
				"link": link,
			}
		).insert(ignore_permissions=True)

	# ---------- the return makes the in-app log ----------
	def test_return_notifies_the_preparer_and_not_the_returner(self):
		doc = self._returned()
		logs = self._logs(self.operator)
		self.assertEqual(len(logs), 1)
		log = logs[0]
		self.assertEqual((log.type, log.document_type, log.document_name), ("Alert", LOG, doc.name))
		self.assertEqual(log.from_user, self.manager)
		self.assertEqual(log.read, 0)
		self.assertIn(doc.name, log.subject)
		self.assertIn("Check the meter", log.email_content)
		self.assertIn(self.project, log.email_content)
		self.assertEqual(self._logs(self.manager), [], "the returner is not told")
		self.assertEqual(self._logs(self.other), [], "an unrelated user is not told")

	def test_approval_and_a_pending_log_notify_nobody(self):
		doc = self._log()
		self.assertEqual(self._logs(self.operator), [])
		self._set_status(doc, "Approved", self.manager)
		self.assertEqual(self._logs(self.operator), [])

	def test_retry_makes_no_second_log(self):
		doc = self._returned()
		doc.reload()
		inbox.make_returned_logs(doc)
		inbox.make_returned_logs(doc)
		self.assertEqual(len(self._logs(self.operator)), 1)

	def _fresh_returned_log(self):
		"""A returned log without its notifications, and a second preparer (the verifier)."""
		doc = self._returned()
		frappe.db.delete(NOTIFICATION, {"document_name": doc.name})
		frappe.db.set_value(LOG, doc.name, "verified_by", self.supervisor, update_modified=False)
		doc.reload()
		return doc

	def _insert_failing_for(self, user, error):
		real_insert = Document.insert

		def insert(doc, *args, **kwargs):
			if doc.doctype == NOTIFICATION and doc.for_user == user:
				raise error
			return real_insert(doc, *args, **kwargs)

		return patch.object(Document, "insert", insert)

	def test_a_database_error_is_raised_and_never_swallowed(self):
		doc = self._fresh_returned_log()
		for error in (
			frappe.QueryDeadlockError("deadlock"),
			frappe.QueryTimeoutError("timeout"),
			RuntimeError("lost"),
		):
			with self.subTest(error=type(error).__name__), self._insert_failing_for(self.operator, error):
				with self.assertRaises(type(error)):
					inbox.make_returned_logs(doc)

	def test_a_refused_log_is_skipped_and_the_other_recipient_still_gets_theirs(self):
		doc = self._fresh_returned_log()
		errors = frappe.db.count("Error Log", {"method": "Card notification failed"})
		with self._insert_failing_for(self.operator, frappe.ValidationError("refused")):
			inbox.make_returned_logs(doc)
		self.assertEqual(self._logs(self.operator), [])
		self.assertEqual(len(self._logs(self.supervisor)), 1)
		self.assertEqual(frappe.db.count("Error Log", {"method": "Card notification failed"}), errors + 1)

	def test_disabled_users_are_skipped(self):
		doc = self._log()
		frappe.db.set_value("User", self.operator, "enabled", 0)
		self._set_status(doc, RETURNED, self.manager, "Disabled operator")
		self.assertEqual(self._logs(self.operator), [])

	def test_reason_is_stored_escaped_and_read_as_plain_text(self):
		reason = "Meter <b>& hours</b> look wrong"
		doc = self._returned(reason)
		log = self._logs(self.operator)[0]
		self.assertNotIn("<b>", log.email_content)
		row = self._as(self.operator, inbox.list_notifications)["rows"][0]
		self.assertIn(reason, row["description"])
		self.assertEqual((row["document_name"], row["kind"]), (doc.name, "returned"))

	# ---------- no email, ever ----------
	def _email_settings(self, user, with_alert):
		# creating a user already made its Notification Settings record
		settings = frappe.get_doc("Notification Settings", user)
		settings.update({"enabled": 1, "enable_email_notifications": 1})
		settings.set("email_notification_types", [])
		for notification_type in ["Alert"] if with_alert else ["Mention"]:
			settings.append("email_notification_types", {"notification_type": notification_type})
		settings.save(ignore_permissions=True)

	def test_return_never_queues_an_email(self):
		# the type is skipped by Frappe's own hook, so no setting can turn the email on
		self.assertIn(inbox.NOTIFICATION_TYPE, get_skip_email_types())
		self._email_settings(self.operator, with_alert=True)  # the worst case: email on, Alert selected
		before = frappe.db.count("Email Queue")
		self._returned()
		self.assertEqual(len(self._logs(self.operator)), 1)
		self.assertEqual(frappe.db.count("Email Queue"), before, "an email was queued")

	def test_return_never_queues_an_email_without_notification_settings(self):
		# no Notification Settings record: Frappe answers "email" for a type that is not skipped
		frappe.delete_doc("Notification Settings", self.operator, ignore_permissions=True, force=True)
		self.assertFalse(frappe.db.exists("Notification Settings", self.operator))
		before = frappe.db.count("Email Queue")
		self._returned()
		self.assertEqual(frappe.db.count("Email Queue"), before, "an email was queued")

	def test_control_a_type_that_is_not_skipped_does_queue_an_email(self):
		# positive control: the probe above can see an email when Frappe would send one
		self._email_settings(self.operator, with_alert=False)
		before = frappe.db.count("Email Queue")
		frappe.get_doc(
			{
				"doctype": NOTIFICATION,
				"for_user": self.operator,
				"type": "Mention",
				"subject": "Control",
				"email_content": "Control",
				"document_type": LOG,
				"document_name": "CDL-CONTROL",
			}
		).insert(ignore_permissions=True)
		if frappe.db.count("Email Queue") == before:
			self.skipTest("this site queues no email for a Mention here; the negative tests prove nothing")
		self.assertGreater(frappe.db.count("Email Queue"), before)

	# ---------- the inbox is the user's own ----------
	def test_list_returns_only_the_session_users_logs(self):
		mine = self._add(self.operator, name="CDL-MINE", link="/cdms/daily-logs/CDL-MINE?notice=returned")
		self._add(self.other, name="CDL-THEIRS", link="/cdms/daily-logs/CDL-THEIRS?notice=returned")
		result = self._as(self.operator, inbox.list_notifications)
		self.assertEqual([r["name"] for r in result["rows"]], [mine.name])
		self.assertEqual(result["unread"], 1)
		self.assertEqual(self._as(self.operator, inbox.get_unread_count), {"unread": 1})
		self.assertEqual(self._as(self.manager, inbox.list_notifications)["rows"], [])

	def test_list_has_no_other_app_notifications(self):
		self._add(self.operator, document_type="ToDo", name="TODO-1", link="")
		self.assertEqual(self._as(self.operator, inbox.list_notifications)["rows"], [])
		self.assertEqual(self._as(self.operator, inbox.get_unread_count), {"unread": 0})

	def _page(self, **kwargs):
		return self._as(self.operator, inbox.list_notifications, **kwargs)

	def _cursor(self, page):
		last = page["rows"][-1]
		return {"after_creation": last["creation"], "after_name": last["name"]}

	def test_list_pages_with_a_cursor_on_the_server(self):
		made = [
			self._add(self.operator, name=f"CDL-P{n}", link=f"/cdms/daily-logs/CDL-P{n}?notice=returned")
			for n in range(3)
		]
		first = self._page(page_length=2)
		self.assertEqual((len(first["rows"]), first["has_more"]), (2, True))
		rest = self._page(page_length=2, **self._cursor(first))
		self.assertEqual((len(rest["rows"]), rest["has_more"]), (1, False))
		seen = [r["name"] for r in first["rows"] + rest["rows"]]
		self.assertEqual(sorted(seen), sorted(m.name for m in made))
		self.assertEqual(len(self._page(page_length=9999)["rows"]), 3)

	def test_a_new_notification_between_pages_repeats_and_skips_nothing(self):
		for n in range(4):
			self._add(self.operator, name=f"CDL-Q{n}", link=f"/cdms/daily-logs/CDL-Q{n}?notice=returned")
		first = self._page(page_length=2)
		self._add(self.operator, name="CDL-NEW", link="/cdms/daily-logs/CDL-NEW?notice=returned")
		rest = self._page(page_length=5, **self._cursor(first))
		names = [r["name"] for r in first["rows"] + rest["rows"]]
		self.assertEqual(len(names), 4)
		self.assertEqual(len(set(names)), 4, "a row repeated")
		self.assertFalse(rest["has_more"])

	def test_rows_of_the_same_instant_are_paged_by_name(self):
		made = [
			self._add(self.operator, name=f"CDL-T{n}", link=f"/cdms/daily-logs/CDL-T{n}?notice=returned")
			for n in range(3)
		]
		for log in made:
			frappe.db.set_value(
				NOTIFICATION, log.name, "creation", "2026-11-20 10:00:00.000000", update_modified=False
			)
		seen, cursor = [], {}
		for _ in range(3):
			page = self._page(page_length=1, **cursor)
			seen += [r["name"] for r in page["rows"]]
			if not page["has_more"]:
				break
			cursor = self._cursor(page)
		self.assertEqual(sorted(seen), sorted(m.name for m in made))
		self.assertEqual(len(seen), len(set(seen)))

	def test_a_bad_cursor_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			self._page(after_creation="not a date", after_name="x")

	def test_reading_marks_and_writes_nothing(self):
		log = self._add(self.operator)
		frappe.set_user(self.operator)
		writes = frappe.db.transaction_writes
		inbox.list_notifications()
		inbox.get_unread_count()
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.transaction_writes, writes)
		self.assertEqual(frappe.db.get_value(NOTIFICATION, log.name, "read"), 0)

	def test_mark_read_marks_only_the_users_own_log(self):
		mine = self._add(self.operator, name="CDL-M1", link="/cdms/daily-logs/CDL-M1?notice=returned")
		theirs = self._add(self.other, name="CDL-T1", link="/cdms/daily-logs/CDL-T1?notice=returned")
		self.assertEqual(self._as(self.operator, inbox.mark_read, name=mine.name), {"unread": 0})
		self.assertEqual(frappe.db.get_value(NOTIFICATION, mine.name, "read"), 1)
		with self.assertRaises(frappe.PermissionError):
			self._as(self.operator, inbox.mark_read, name=theirs.name)
		self.assertEqual(frappe.db.get_value(NOTIFICATION, theirs.name, "read"), 0)

	def test_a_foreign_name_and_an_unknown_name_are_refused(self):
		theirs = self._add(self.other)
		for name in (theirs.name, "no-such-log", ""):
			with self.subTest(name=name), self.assertRaises(frappe.PermissionError):
				self._as(self.operator, inbox.mark_read, name=name)
		self.assertEqual(frappe.db.get_value(NOTIFICATION, theirs.name, "read"), 0)

	def test_mark_all_read_touches_only_own_card_logs(self):
		mine = self._add(self.operator, name="CDL-A1", link="/cdms/daily-logs/CDL-A1?notice=returned")
		desk = self._add(self.operator, document_type="ToDo", name="TODO-2", link="")
		theirs = self._add(self.other, name="CDL-A2", link="/cdms/daily-logs/CDL-A2?notice=returned")
		self.assertEqual(self._as(self.operator, inbox.mark_all_read), {"unread": 0})
		for name, expected in ((mine.name, 1), (desk.name, 0), (theirs.name, 0)):
			self.assertEqual(frappe.db.get_value(NOTIFICATION, name, "read"), expected, name)

	def test_a_user_without_a_card_role_is_refused(self):
		nobody = self._user("nobody", ())
		for fn, kwargs in (
			(inbox.list_notifications, {}),
			(inbox.get_unread_count, {}),
			(inbox.mark_read, {"name": "x"}),
			(inbox.mark_all_read, {}),
		):
			with self.subTest(fn=fn.__name__), self.assertRaises(frappe.PermissionError):
				self._as(nobody, fn, **kwargs)

	# ---------- the creator cannot be forged (F1), recipients may read the log (F2), CARD logs only (F3) ----------
	def _put(self, user, name, **values):
		stamp = str(frappe.db.get_value(LOG, name, "modified"))
		frappe.set_user(user)
		frappe.local.form_dict = frappe._dict({"data": frappe.as_json({**values, "modified": stamp})})
		try:
			return v1.update_doc(LOG, name)
		finally:
			frappe.set_user("Administrator")
			frappe.local.form_dict = frappe._dict()

	def test_a_forged_owner_on_a_return_notifies_nobody_new_and_changes_nothing(self):
		doc = self._log()
		self._put(
			self.manager,
			doc.name,
			approval_status=RETURNED,
			return_reason="Check it",
			owner=self.other,
		)
		self.assertEqual(frappe.db.get_value(LOG, doc.name, "owner"), self.operator)
		self.assertEqual(len(self._logs(self.operator)), 1)
		self.assertEqual(self._logs(self.other), [], "a forged owner was told")
		self.assertEqual(self._logs(self.supervisor), [])

	def test_a_forged_owner_on_a_draft_save_is_ignored(self):
		doc = self._log(submit=False)
		self._put(self.operator, doc.name, owner=self.other, notes="x")
		self.assertEqual(frappe.db.get_value(LOG, doc.name, "owner"), self.operator)

	def test_a_forged_owner_on_a_cancel_is_ignored(self):
		doc = frappe.get_doc(LOG, self._log().name)
		doc.owner = self.other
		doc.cancel()
		self.assertEqual(frappe.db.get_value(LOG, doc.name, "owner"), self.operator)

	def test_a_preparer_who_may_not_read_the_log_is_not_told(self):
		doc = self._fresh_returned_log()
		# an operator who edited a log he does not own has no read right (if_owner)
		frappe.db.set_value(LOG, doc.name, "edited_by", self.other, update_modified=False)
		doc.reload()
		inbox.make_returned_logs(doc)
		self.assertEqual(self._logs(self.other), [])
		self.assertEqual(len(self._logs(self.supervisor)), 1, "a preparer who may read it is told")

	def test_a_user_of_another_company_is_not_told(self):
		doc = self._fresh_returned_log()
		stranger = self._user("nfar", ("Card Supervisor",), company=self._company_b())
		frappe.db.set_value(LOG, doc.name, "verified_by", stranger, update_modified=False)
		doc.reload()
		inbox.make_returned_logs(doc)
		self.assertEqual(self._logs(stranger), [])

	def test_only_card_return_notifications_are_listed_counted_and_marked(self):
		mine = self._add(self.operator, name="CDL-C1", link="/cdms/daily-logs/CDL-C1?notice=returned")
		mention = self._add(self.operator, name="CDL-C2", link="", type_="Mention")
		share = self._add(self.operator, name="CDL-C3", link="/app/card-daily-log/CDL-C3", type_="Share")
		other_link = self._add(self.operator, name="CDL-C4", link="/app/card-daily-log/CDL-C4")
		result = self._as(self.operator, inbox.list_notifications)
		self.assertEqual([r["name"] for r in result["rows"]], [mine.name])
		self.assertEqual(result["unread"], 1)
		self._as(self.operator, inbox.mark_all_read)
		for log in (mention, share, other_link):
			self.assertEqual(frappe.db.get_value(NOTIFICATION, log.name, "read"), 0, log.name)
		for log in (mention, share, other_link):
			with self.assertRaises(frappe.PermissionError):
				self._as(self.operator, inbox.mark_read, name=log.name)
