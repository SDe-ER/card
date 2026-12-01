# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Issue #362 (FR-203): the Card Maintenance Report DocType.

The flow Reported -> Under repair -> Closed, the roles that may take each step, the server-written fields that a
client can never set (also through REST: ``frappe.client.insert`` / ``save`` / ``set_value``), the operator row
rule, the company scope, the DocPerms (no delete for a Card Manager, no share for anyone) and the read-only link to
an Asset Repair. All data is per test and rolled back; no role is widened."""

import frappe
from frappe.client import insert as rest_insert
from frappe.client import set_value as rest_set_value

from card.card.doctype.card_maintenance_report.card_maintenance_report import (
	CLOSED,
	DOCTYPE,
	REPORTED,
	UNDER_REPAIR,
)
from card.tests.maintenance_fixtures import MaintenanceBase


class TestCardMaintenanceReport(MaintenanceBase):
	# ---------- a new report ----------
	def test_operator_reports_his_own_machine(self):
		doc = self._report()
		self.assertEqual(doc.status, REPORTED)
		self.assertEqual(doc.company, self.A)
		self.assertEqual(doc.reported_by, self.operator)
		self.assertTrue(doc.reported_on)
		self.assertEqual(doc.equipment_name, frappe.db.get_value("Card Equipment", self.eq, "equipment_name"))
		for field in ("repair_started_by", "repair_started_on", "closed_by", "closed_on", "closing_notes"):
			self.assertFalse(doc.get(field), field)

	def test_operator_cannot_report_another_machine(self):
		with self.assertRaises(frappe.PermissionError):
			self._report(self.operator, equipment=self.eq2)

	def test_cross_company_equipment_refused(self):
		for user in (self.supervisor, self.manager):
			with self.subTest(user=user), self.assertRaises(frappe.PermissionError):
				self._report(user, equipment=self.eq_b)
		self.assertFalse(frappe.db.exists(DOCTYPE, {"company": self.B}))

	def test_a_new_report_cannot_start_in_another_status(self):
		for status in (UNDER_REPAIR, CLOSED):
			with self.subTest(status=status), self.assertRaises(frappe.ValidationError):
				self._report(self.supervisor, status=status)

	def test_client_server_fields_are_replaced_on_insert(self):
		"""A user with no company limit forges every server-written field through REST: none is kept."""
		free = self._user("free", ("Card Supervisor",), scope=False)
		frappe.set_user(free)
		try:
			stored = rest_insert(
				{
					"doctype": DOCTYPE,
					"equipment": self.eq,
					"maintenance_type": "Preventive",
					"description": "Oil change due",
					"company": self.B,
					"project": self._m["project"],
					"reported_by": self.operator,
					"closed_by": self.operator,
					"closed_on": "2026-01-01 00:00:00",
					"hours_at_report": 999,
					"hours_at_close": 999,
					"closing_notes": "forged",
					"asset_repair": self._asset_repair(self.A, "AST-FORGED-" + self.token),
				}
			)
		finally:
			frappe.set_user("Administrator")
		doc = frappe.get_doc(DOCTYPE, stored["name"])
		self.assertEqual(doc.company, self.A)
		self.assertEqual(doc.reported_by, free)
		self.assertEqual(doc.status, REPORTED)
		self.assertFalse(doc.closed_by or doc.closed_on or doc.closing_notes or doc.asset_repair)
		self.assertNotEqual(doc.hours_at_report, 999)
		self.assertFalse(doc.hours_at_close)

	def test_description_is_required_and_capped(self):
		for text in ("   ", "x" * 1001):
			with self.subTest(length=len(text)), self.assertRaises(frappe.ValidationError):
				self._report(description=text)

	def test_a_report_on_an_ended_machine_is_refused(self):
		frappe.db.set_value("Card Equipment", self.eq2, "status", "منتهية")
		with self.assertRaises(frappe.ValidationError):
			self._report(self.supervisor, equipment=self.eq2)

	# ---------- the flow ----------
	def test_the_flow_and_who_may_take_each_step(self):
		doc = self._report()
		# an operator cannot write at all
		with self.assertRaises(frappe.PermissionError):
			self._save(self.operator, doc.name, status=UNDER_REPAIR)
		# a supervisor cannot skip a step or close
		with self.assertRaises(frappe.ValidationError):
			self._save(self.supervisor, doc.name, status=CLOSED)
		moved = self._save(self.supervisor, doc.name, status=UNDER_REPAIR)
		self.assertEqual(
			(moved.status, moved.repair_started_by), (UNDER_REPAIR, self.supervisor), "the step is stamped"
		)
		self.assertTrue(moved.repair_started_on)
		with self.assertRaises(frappe.PermissionError):
			self._save(self.supervisor, doc.name, status=CLOSED)
		closed = self._save(self.manager, doc.name, status=CLOSED, closing_notes="Seal replaced")
		self.assertEqual((closed.status, closed.closed_by), (CLOSED, self.manager))
		self.assertTrue(closed.closed_on)
		self.assertEqual(closed.closing_notes, "Seal replaced")
		# the earlier steps keep their stamps
		self.assertEqual(closed.repair_started_by, self.supervisor)
		self.assertEqual(closed.reported_by, self.operator)

	def test_a_manager_cannot_skip_under_repair(self):
		doc = self._report()
		with self.assertRaises(frappe.ValidationError):
			self._save(self.manager, doc.name, status=CLOSED)

	def test_a_closed_report_is_frozen(self):
		doc = self._report()
		self._save(self.supervisor, doc.name, status=UNDER_REPAIR)
		self._save(self.manager, doc.name, status=CLOSED)
		for status in (REPORTED, UNDER_REPAIR):
			with self.subTest(status=status), self.assertRaises(frappe.ValidationError):
				self._save(self.manager, doc.name, status=status)
		kept = self._save(self.manager, doc.name, machine_stopped=1, closing_notes="late edit")
		self.assertEqual((kept.machine_stopped, kept.closing_notes), (0, None))

	def test_system_manager_can_close(self):
		doc = self._report()
		self._save(self.supervisor, doc.name, status=UNDER_REPAIR)
		self.assertEqual(self._save("Administrator", doc.name, status=CLOSED).status, CLOSED)

	def test_forged_server_fields_are_restored_on_save(self):
		doc = self._report()
		stored = frappe.get_doc(DOCTYPE, doc.name)
		forged = {
			"project": self._m["project"],
			"equipment": self.eq2,
			"maintenance_type": "Preventive",
			"description": "changed",
			"reported_by": self.manager,
			"reported_on": "2020-01-01 00:00:00",
			"hours_at_report": 12345,
			"repair_started_by": self.manager,
			"closed_by": self.manager,
			"closed_on": "2020-01-01 00:00:00",
			"hours_at_close": 999,
			"closing_notes": "forged",
		}
		for user in (self.supervisor, self.manager):
			with self.subTest(user=user):
				after = self._save(user, doc.name, **forged)
				for field in forged:
					if field == "closing_notes" and user == self.manager:
						continue  # a Card Manager writes the closing notes
					self.assertEqual(str(after.get(field) or ""), str(stored.get(field) or ""), field)

	def test_a_forged_company_is_refused_for_a_company_limited_user(self):
		"""A company the user may not use is refused before the server could replace it."""
		doc = self._report()
		with self.assertRaises(frappe.PermissionError):
			self._save(self.supervisor, doc.name, company=self.B)
		self.assertEqual(frappe.db.get_value(DOCTYPE, doc.name, "company"), self.A)

	def test_rest_set_value_cannot_forge_a_server_field(self):
		doc = self._report()
		frappe.set_user(self.supervisor)
		try:
			for field in ("reported_by", "closed_by"):
				rest_set_value(DOCTYPE, doc.name, field, self.manager)
		finally:
			frappe.set_user("Administrator")
		after = frappe.get_doc(DOCTYPE, doc.name)
		self.assertEqual((after.reported_by, after.company), (self.operator, self.A))
		self.assertFalse(after.closed_by)

	def test_only_a_manager_writes_the_closing_notes(self):
		doc = self._report()
		self._save(self.supervisor, doc.name, status=UNDER_REPAIR)
		self.assertFalse(
			self._save(self.supervisor, doc.name, closing_notes="from the supervisor").closing_notes
		)
		self.assertEqual(
			self._save(self.manager, doc.name, closing_notes="from the manager").closing_notes,
			"from the manager",
		)

	# ---------- hours snapshots ----------
	def test_hour_snapshots_follow_the_meter_and_card_hours(self):
		self._reading(self.eq, 500, "2026-02-01 08:00:00")
		self._card_day(self.eq, "2026-02-03", 8)
		doc = self._report()
		self.assertEqual(doc.hours_at_report, 508)
		self._reading(self.eq, 520, "2026-02-10 08:00:00")
		self._save(self.supervisor, doc.name, status=UNDER_REPAIR)
		closed = self._save(self.manager, doc.name, status=CLOSED)
		self.assertEqual((closed.hours_at_report, closed.hours_at_close), (508, 520))

	# ---------- row rules, company scope and DocPerms ----------
	def test_operator_reads_only_his_machines(self):
		mine = self._report().name
		other = self._report(self.supervisor, equipment=self.eq2).name
		foreign = self._raw_report(self.B, self.eq_b)
		frappe.set_user(self.operator)
		try:
			visible = frappe.get_list(DOCTYPE, pluck="name")
			self.assertIn(mine, visible)
			self.assertNotIn(other, visible)
			self.assertNotIn(foreign, visible)
			self.assertTrue(frappe.has_permission(DOCTYPE, "read", doc=mine))
			self.assertFalse(frappe.has_permission(DOCTYPE, "read", doc=other))
			self.assertFalse(frappe.has_permission(DOCTYPE, "read", doc=foreign))
		finally:
			frappe.set_user("Administrator")

	def test_reviewers_do_not_read_another_company(self):
		mine = self._report().name
		foreign = self._raw_report(self.B, self.eq_b)
		for user in (self.supervisor, self.manager):
			frappe.set_user(user)
			try:
				visible = frappe.get_list(DOCTYPE, pluck="name")
				self.assertIn(mine, visible)
				self.assertNotIn(foreign, visible)
				self.assertFalse(frappe.has_permission(DOCTYPE, "read", doc=foreign))
				self.assertFalse(frappe.has_permission(DOCTYPE, "write", doc=foreign))
			finally:
				frappe.set_user("Administrator")

	def test_card_user_and_guest_have_no_access(self):
		name = self._report().name
		for user in (self.card_user, "Guest"):
			frappe.set_user(user)
			try:
				self.assertFalse(frappe.has_permission(DOCTYPE, "read", doc=name), user)
				self.assertFalse(frappe.has_permission(DOCTYPE, "create"), user)
			finally:
				frappe.set_user("Administrator")

	def test_docperm_grants_are_exactly_these(self):
		meta = frappe.get_meta(DOCTYPE)
		grants = {}
		for perm in meta.permissions:
			given = {
				right
				for right in (
					"read",
					"write",
					"create",
					"delete",
					"submit",
					"cancel",
					"share",
					"export",
					"import",
					"email",
					"print",
					"report",
				)
				if perm.get(right)
			}
			grants[(perm.role, perm.permlevel)] = given
		self.assertEqual(
			grants,
			{
				("Card Operator", 0): {"read", "create"},
				("Card Supervisor", 0): {"read", "write", "create"},
				("Card Manager", 0): {"read", "write", "create", "report"},
				("System Manager", 0): {"read", "write", "create", "delete", "report"},
				("Card Manager", 1): {"read", "write"},
				("System Manager", 1): {"read", "write"},
			},
		)
		self.assertFalse(meta.is_submittable)

	def test_a_card_manager_cannot_delete_or_share(self):
		name = self._report().name
		frappe.set_user(self.manager)
		try:
			self.assertFalse(frappe.has_permission(DOCTYPE, "delete", doc=name))
			with self.assertRaises(frappe.PermissionError):
				frappe.share.add(DOCTYPE, name, self.card_user, read=1)
		finally:
			frappe.set_user("Administrator")

	def test_no_share_reopens_a_denied_record(self):
		"""A share would list the report whatever the row rules say, so the share itself is refused: another
		company's report, everyone, and an operator who does not operate the machine."""
		foreign = self._raw_report(self.B, self.eq_b)
		other = self._report(self.supervisor, equipment=self.eq2).name
		for name, user in ((foreign, self.operator), (foreign, self.supervisor), (other, self.operator)):
			with self.subTest(name=name, user=user), self.assertRaises(frappe.PermissionError):
				frappe.share.add(DOCTYPE, name, user, read=1)
		with self.assertRaises(frappe.PermissionError):
			frappe.share.add(DOCTYPE, other, everyone=1, read=1)
		own = self._report().name
		frappe.share.add(DOCTYPE, own, self.supervisor, read=1)  # a share inside the rules still works
		frappe.set_user(self.operator)
		try:
			self.assertNotIn(foreign, frappe.get_list(DOCTYPE, pluck="name"))
		finally:
			frappe.set_user("Administrator")

	# ---------- the Asset Repair link ----------
	def test_asset_repair_link_is_checked_and_never_written(self):
		doc = self._report()
		asset = self._asset(self.eq, "AST-MNT-" + self.token)
		good = self._asset_repair(self.A, asset)
		wrong_company = self._asset_repair(self.B, asset)
		wrong_asset = self._asset_repair(self.A, "AST-OTHER-" + self.token)
		before = frappe.db.sql("select count(*), max(modified) from `tabAsset Repair`")
		messages = set()
		# a Card Manager with no right on Asset Repair, another company and another Asset:
		# every refusal reads alike, so the answer does not say whether the Asset Repair exists
		for user, name in (
			(self.manager, good),
			("Administrator", wrong_company),
			("Administrator", wrong_asset),
		):
			with self.subTest(user=user, name=name), self.assertRaises(frappe.ValidationError) as ctx:
				self._save(user, doc.name, asset_repair=name)
			messages.add(str(ctx.exception))
		self.assertEqual(len(messages), 1)
		# a name that does not exist is refused by Frappe's own link check before the controller runs
		with self.assertRaises(frappe.ValidationError):
			self._save("Administrator", doc.name, asset_repair="ACC-ASR-MISSING-" + self.token)
		self.assertEqual(self._save("Administrator", doc.name, asset_repair=good).asset_repair, good)
		self.assertEqual(frappe.db.sql("select count(*), max(modified) from `tabAsset Repair`"), before)
		self.assertEqual(frappe.db.get_value("Asset Repair", good, "docstatus"), 0)

	def test_a_supervisor_cannot_set_the_asset_repair_link(self):
		doc = self._report()
		asset = self._asset(self.eq, "AST-MNT-" + self.token)
		good = self._asset_repair(self.A, asset)
		self.assertFalse(self._save(self.supervisor, doc.name, asset_repair=good).asset_repair)

	def test_asset_repair_field_is_hidden_from_non_managers(self):
		meta = frappe.get_meta(DOCTYPE)
		self.assertEqual(meta.get_field("asset_repair").permlevel, 1)
		self.assertEqual(meta.get_field("asset_repair").fieldtype, "Link")
		money = [f.fieldname for f in meta.fields if f.fieldtype in ("Currency", "Percent")]
		self.assertEqual(money, [], "no money field on a maintenance report")


class TestMaintenanceReportRules(MaintenanceBase):
	"""Separation of duties, the reporter's own reads and the Project User Permission on server-side values."""

	def _project(self, label):
		return (
			frappe.get_doc(
				{"doctype": "Project", "project_name": f"MNT-{label}-{self.token}", "company": self.A}
			)
			.insert(ignore_permissions=True)
			.name
		)

	def _limited(self, prefix, roles, project):
		user = self._user(prefix, roles)
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": user,
				"allow": "Project",
				"for_value": project,
				"apply_to_all_doctypes": 1,
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=user)
		return user

	# ---------- the reporter never closes his own report ----------
	def test_the_reporter_cannot_close_his_own_report(self):
		doc = self._report(self.manager)
		self._save(self.supervisor, doc.name, status=UNDER_REPAIR)
		with self.assertRaises(frappe.PermissionError):
			self._save(self.manager, doc.name, status=CLOSED)
		with self.assertRaises(frappe.PermissionError):
			self._save(self.manager, doc.name, status=CLOSED, closing_notes="alone")
		other = self._user("mgr2", ("Card Manager",))
		self.assertEqual(self._save(other, doc.name, status=CLOSED).closed_by, other)

	# ---------- the reporter keeps reading what he wrote ----------
	def test_an_operator_still_reads_his_own_report_after_losing_the_machine(self):
		mine = self._report().name
		other = self._report(self.supervisor).name
		successor = frappe.db.get_value("Employee", {"user_id": self.operator2}, "name")
		frappe.db.set_value("Card Equipment", self.eq, "operator", successor)
		frappe.set_user(self.operator)
		try:
			self.assertEqual(frappe.get_list(DOCTYPE, pluck="name"), [mine])
			self.assertTrue(frappe.has_permission(DOCTYPE, "read", doc=mine))
			self.assertFalse(frappe.has_permission(DOCTYPE, "read", doc=other))
		finally:
			frappe.set_user("Administrator")
		# a new report on that machine is refused
		with self.assertRaises(frappe.PermissionError):
			self._report(self.operator)

	# ---------- Project User Permission on the stored project ----------
	def test_project_limited_users_cannot_move_a_report_of_another_project(self):
		allowed, other = self._project("A"), self._project("B")
		frappe.db.set_value("Card Equipment", self.eq2, "current_project", other)
		report = self._raw_report(self.A, self.eq2, project=other, status="Under repair")
		supervisor = self._limited("psup", ("Card Supervisor",), allowed)
		manager = self._limited("pmgr", ("Card Manager",), allowed)
		for user, values in (
			(supervisor, {"project": allowed, "status": "Under repair"}),
			(supervisor, {"description": "noop"}),
			(manager, {"project": allowed, "status": CLOSED}),
			(manager, {"status": CLOSED}),
		):
			with self.subTest(user=user, values=values):
				frappe.set_user(user)
				try:
					with self.assertRaises(frappe.PermissionError):
						rest_set_value(DOCTYPE, report, values)
				finally:
					frappe.set_user("Administrator")
		stored = frappe.db.get_value(DOCTYPE, report, ["status", "project", "closed_by"], as_dict=True)
		self.assertEqual((stored.status, stored.project, stored.closed_by), ("Under repair", other, None))

	def test_project_limited_users_cannot_create_on_a_machine_of_another_project(self):
		allowed, other = self._project("A"), self._project("B")
		frappe.db.set_value("Card Equipment", self.eq2, "current_project", other)
		supervisor = self._limited("psup", ("Card Supervisor",), allowed)
		for project in (allowed, None):
			with self.subTest(project=project), self.assertRaises(frappe.PermissionError):
				frappe.set_user(supervisor)
				try:
					rest_insert(
						{
							"doctype": DOCTYPE,
							"equipment": self.eq2,
							"maintenance_type": "Corrective",
							"description": "outside the project",
							**({"project": project} if project else {}),
						}
					)
				finally:
					frappe.set_user("Administrator")
		self.assertFalse(frappe.db.exists(DOCTYPE, {"equipment": self.eq2}))
		# a machine of the allowed project is reported normally
		frappe.db.set_value("Card Equipment", self.eq, "current_project", allowed)
		self.assertTrue(self._report(supervisor, equipment=self.eq).name)

	def test_project_limited_users_read_only_their_project(self):
		allowed, other = self._project("A"), self._project("B")
		inside = self._raw_report(self.A, self.eq, project=allowed)
		outside = self._raw_report(self.A, self.eq2, project=other)
		supervisor = self._limited("psup", ("Card Supervisor",), allowed)
		frappe.set_user(supervisor)
		try:
			names = frappe.get_list(DOCTYPE, pluck="name")
			self.assertIn(inside, names)
			self.assertNotIn(outside, names)
			self.assertTrue(frappe.has_permission(DOCTYPE, "read", doc=inside))
			self.assertFalse(frappe.has_permission(DOCTYPE, "read", doc=outside))
		finally:
			frappe.set_user("Administrator")

	# ---------- owner is a server-written column too ----------
	def test_a_writer_cannot_change_the_owner_to_block_a_manager(self):
		doc = self._report()
		self._save(self.supervisor, doc.name, status=UNDER_REPAIR)
		frappe.set_user(self.supervisor)
		try:
			rest_set_value(DOCTYPE, doc.name, {"owner": self.manager})
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(DOCTYPE, doc.name, "owner"), self.operator)
		# the manager is not the reporter: he still closes
		self.assertEqual(self._save(self.manager, doc.name, status=CLOSED).closed_by, self.manager)

	# ---------- a share follows the Project User Permission ----------
	def test_a_share_is_refused_for_a_user_limited_to_another_project(self):
		allowed, other = self._project("A"), self._project("B")
		frappe.db.set_value("Card Equipment", self.eq2, "current_project", other)
		report = self._raw_report(self.A, self.eq2, project=other)
		limited = self._limited("psh", ("Card Supervisor",), allowed)
		with self.assertRaises(frappe.PermissionError):
			frappe.share.add(DOCTYPE, report, limited, read=1)
		inside = self._raw_report(self.A, self.eq, project=allowed)
		frappe.share.add(DOCTYPE, inside, limited, read=1)  # a share inside the rules still works
