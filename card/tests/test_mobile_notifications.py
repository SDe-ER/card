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

import frappe
from frappe.desk.doctype.notification_log.notification_log import get_skip_email_types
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

	def setUp(self):
		super().setUp()
		self.day = add_days(nowdate(), -2)
		self.eq = self._equipment()
		self.operator = self._user("nop", ("Card Operator",), company=self.company)
		self.other = self._user("nop2", ("Card Operator",), company=self.company)
		self.manager = self._user("nmgr", ("Card Manager",), company=self.company)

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

	def _add(self, user, document_type=LOG, name="CDL-X", link="/cdms/daily-logs/CDL-X?notice=returned"):
		return frappe.get_doc(
			{
				"doctype": NOTIFICATION,
				"for_user": user,
				"type": inbox.NOTIFICATION_TYPE,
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

	def test_list_pages_on_the_server(self):
		for n in range(3):
			self._add(self.operator, name=f"CDL-P{n}", link=f"/cdms/daily-logs/CDL-P{n}?notice=returned")
		first = self._as(self.operator, inbox.list_notifications, page_length=2)
		self.assertEqual((len(first["rows"]), first["has_more"]), (2, True))
		rest = self._as(self.operator, inbox.list_notifications, start=2, page_length=2)
		self.assertEqual((len(rest["rows"]), rest["has_more"]), (1, False))
		self.assertEqual(len(self._as(self.operator, inbox.list_notifications, page_length=9999)["rows"]), 3)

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
