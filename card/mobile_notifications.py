# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""CARD Mobile in-app notifications (issue #360, FR-200).

The store is Frappe's own ``Notification Log``; no DocType was added.

Sending. A returned daily log creates one in-app log for each user who prepared it (not the returner). Every log
has the type ``Alert``: Frappe's ``NotificationLog.after_insert`` (frappe/desk/doctype/notification_log/
notification_log.py:60-67) emails a log when ``is_email_notifications_enabled_for_type`` is true, and that function
answers False for every type listed in the hook ``notification_skip_email_types`` (notification_settings.py:84;
frappe/hooks.py:104 = ``["Alert"]``). A user without a Notification Settings record, or with email notifications
on, is therefore still not mailed. This module never sends or queues an email; the test
``test_mobile_notifications`` proves it (no Email Queue row) and pins the hook.

Reading. The three endpoints read and change the signed-in user's own logs only (``for_user`` is the session user in
every query) and only the logs about a CARD daily log (``INBOX_DOCTYPES``), so the inbox never shows the
notifications of another app. Frappe's own ``get_notification_logs`` is not reused: it has no ``methods=``, returns
every field and has no paging. The text carries no amount (DEC-20261128-004): a daily log has none.
"""

import html

import frappe
from frappe import _
from frappe.utils import cint, escape_html, get_datetime, strip_html_tags

from card import daily_log

# the inbox lists the logs about these documents only
INBOX_DOCTYPES = ("Card Daily Log",)
# the type of every log made here: Frappe never emails it (module docstring)
NOTIFICATION_TYPE = "Alert"
# the kind of a log, kept in its link (``?notice=<kind>``) so a retry finds its own log
KIND_RETURNED = "returned"
PAGE_MAX = 50
PAGE_DEFAULT = 20
INBOX_FIELDS = [
	"name",
	"subject",
	"email_content",
	"document_type",
	"document_name",
	"link",
	"read",
	"creation",
]


LINK_PATTERN = "/cdms/daily-logs/%?notice=%"


def _link(doc_name, kind):
	return f"/cdms/daily-logs/{doc_name}?notice={kind}"


def _kind(link):
	return (link or "").partition("?notice=")[2] or None


def _require_user():
	from card.mobile import has_app_permission

	if frappe.session.user == "Guest" or not has_app_permission(require_employee=False):
		frappe.throw(_("Not permitted"), frappe.PermissionError)


def _own(extra=None):
	"""The filters every read and write here starts from: the session user's own logs, made by CARD (type Alert and
	the link ``_link`` writes) about a CARD daily log. A Desk mention, assignment or share on a daily log is not
	listed, counted or marked read from the phone."""
	return {
		"for_user": frappe.session.user,
		"document_type": ["in", list(INBOX_DOCTYPES)],
		"type": NOTIFICATION_TYPE,
		"link": ["like", LINK_PATTERN],
		**(extra or {}),
	}


# ---------- sending ----------
def _recipients(doc):
	"""The users who prepared the daily log (creator, submitter, editors, verifier, and those of its amendment chain),
	without the returner, Administrator, Guest, disabled users, users who turned notifications off in their
	Notification Settings and users who may not read the daily log. A verifier is a preparer for the approval rules of ``card.daily_log``, so he is told too."""
	from frappe.desk.doctype.notification_settings.notification_settings import is_notifications_enabled

	users = daily_log.log_preparers(doc) - {frappe.session.user, "Administrator", "Guest"}
	enabled = set(frappe.get_all("User", filters={"name": ["in", list(users)], "enabled": 1}, pluck="name"))
	return sorted(u for u in enabled if is_notifications_enabled(u) and _may_read(doc, u))


def _may_read(doc, user):
	"""Only a user who may read the daily log is told about it (company scope, role, ``if_owner``): a preparer
	who moved to another company or lost his role gets nothing. Fails closed."""
	try:
		return bool(frappe.has_permission(doc.doctype, "read", doc=doc, user=user))
	except (frappe.PermissionError, frappe.ValidationError, frappe.DoesNotExistError):
		return False


def notify_returned(doc):
	"""on_update_after_submit of a Card Daily Log: when this save returned the log, make one in-app log for each
	recipient. A retry makes none (a log of the same user, document and kind exists). The email is never sent
	(module docstring). A failure is recorded in the Error Log and never stops the return itself.

	``ignore_permissions`` is justified: the log is addressed to another user, and the actor was already checked by
	``card.daily_log.check_transition`` (a Card Manager, or a Card Supervisor on a pending log); the recipients come
	from server-written fields of the log only."""
	if doc.approval_status == daily_log.RETURNED and doc.has_value_changed("approval_status"):
		make_returned_logs(doc)


def make_returned_logs(doc):
	"""The in-app logs of a returned daily log, one for each recipient that has none yet.

	Each insert runs in its own savepoint. A refusal of the log itself (``ValidationError``, ``PermissionError``,
	for example a missing Notification Type) is rolled back to the savepoint, recorded in the Error Log and skipped,
	so one recipient never stops another and never stops the return. Every other error (a deadlock, a lock wait
	timeout, a lost connection) is raised: the database has rolled the transaction back, and the return must not
	look saved when it is not."""
	link = _link(doc.name, KIND_RETURNED)
	for user in _recipients(doc):
		if frappe.db.exists(
			"Notification Log", {"for_user": user, "document_type": doc.doctype, "link": link}
		):
			continue
		lang = frappe.db.get_value("User", user, "language") or frappe.db.get_default("lang")
		subject = _("Daily log {0} was returned for correction", lang=lang).format(doc.name)
		reason = _("Return reason: {0}", lang=lang).format(doc.get("return_reason") or "")
		savepoint = "cardnotify" + frappe.generate_hash(length=8).lower()
		frappe.db.savepoint(savepoint)
		try:
			frappe.get_doc(
				{
					"doctype": "Notification Log",
					"for_user": user,
					"from_user": frappe.session.user,
					"type": NOTIFICATION_TYPE,
					# stored escaped: Desk draws these fields as HTML
					"subject": escape_html(subject),
					"email_content": escape_html(f"{doc.project} / {doc.log_date}\n{reason}"),
					"document_type": doc.doctype,
					"document_name": doc.name,
					"link": link,
				}
			).insert(ignore_permissions=True)
		except (frappe.ValidationError, frappe.PermissionError):
			frappe.db.rollback(save_point=savepoint)
			frappe.log_error(title="Card notification failed", message=frappe.get_traceback())
		else:
			frappe.db.release_savepoint(savepoint)


# ---------- reading ----------
def _plain(text):
	"""The stored text as plain text: our logs are stored escaped, a log of another source may hold markup."""
	text = strip_html_tags(text or "")
	# Frappe's text editor field sanitizer may escape a second time: unescape until the text is stable
	for _pass in range(3):
		unescaped = html.unescape(text)
		if unescaped == text:
			break
		text = unescaped
	return text


@frappe.whitelist(methods=["GET"])
def list_notifications(
	page_length: int = PAGE_DEFAULT,
	unread_only: int = 0,
	after_creation: str | None = None,
	after_name: str | None = None,
):
	"""The signed-in user's own notifications about CARD daily logs, newest first, as
	``{"rows", "has_more", "unread"}``. A page is at most PAGE_MAX rows. The next page starts after a cursor, the
	``creation`` and ``name`` of the last row the client has (``after_creation``, ``after_name``): a notification
	that arrives or changes between two requests never makes a row repeat or vanish, as an offset would. Reads
	only: nothing is marked read here."""
	_require_user()
	length = min(max(cint(page_length), 1), PAGE_MAX)
	filters = _own({"read": 0} if cint(unread_only) else None)
	fetch = {"fields": INBOX_FIELDS, "order_by": "creation desc, name desc"}
	if after_creation:
		try:
			cursor = get_datetime(after_creation)
		except (ValueError, TypeError):
			frappe.throw(_("Invalid page cursor"), frappe.ValidationError)
		# rows older than the cursor, and the rows of the same instant that sort after its name
		same_instant = (
			frappe.get_list(
				"Notification Log",
				filters={**filters, "creation": cursor, "name": ["<", after_name or ""]},
				**fetch,
			)
			if after_name
			else []
		)
		older = frappe.get_list(
			"Notification Log",
			filters={**filters, "creation": ["<", cursor]},
			page_length=length + 1,
			**fetch,
		)
		rows = (same_instant + older)[: length + 1]
	else:
		rows = frappe.get_list("Notification Log", filters=filters, page_length=length + 1, **fetch)
	out = [
		{
			"name": r.name,
			"subject": _plain(r.subject),
			"description": _plain(r.email_content),
			"document_type": r.document_type,
			"document_name": r.document_name,
			"kind": _kind(r.link),
			"read": cint(r.read),
			"creation": str(r.creation),
		}
		for r in rows[:length]
	]
	return {"rows": out, "has_more": len(rows) > length, "unread": _unread()}


def _unread():
	return frappe.db.count("Notification Log", _own({"read": 0}))


@frappe.whitelist(methods=["GET"])
def get_unread_count():
	"""How many unread notifications the signed-in user has (the badge on the shell)."""
	_require_user()
	return {"unread": _unread()}


@frappe.whitelist(methods=["POST"])
def mark_read(name: str):
	"""Mark one of the signed-in user's own notifications read. A name that is not his answers like one that does
	not exist, so the answer does not say which names exist."""
	_require_user()
	own = frappe.db.get_value("Notification Log", _own({"name": name}), "name") if name else None
	if not own:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	frappe.db.set_value("Notification Log", own, "read", 1, update_modified=False)
	return {"unread": _unread()}


@frappe.whitelist(methods=["POST"])
def mark_all_read():
	"""Mark all of the signed-in user's own unread CARD notifications read. Other apps' notifications of the same
	user stay as they are."""
	_require_user()
	frappe.db.set_value("Notification Log", _own({"read": 0}), "read", 1, update_modified=False)
	return {"unread": 0}
