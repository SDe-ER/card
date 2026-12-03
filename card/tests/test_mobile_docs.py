# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""FR-208 (Owner decision DEC-20261130-002, phase b): Card Mobile equipment and assignments with Desk parity.

Desk is the oracle: ``frappe.get_list`` for the list, ``frappe.client.get`` (field levels applied) for one record,
``frappe.has_permission`` for the rights. Every role of the decision is run: Card Operator, Card User, Card Supervisor,
Card Manager, Accounts User, Accounts Manager, System Manager. All data is per-test and rolled back."""

import json

import frappe
import frappe.client
from frappe.tests import IntegrationTestCase

from card import mobile_docs as md
from card.tests.test_customer import _CustomerCardsBase

EQUIPMENT = "Card Equipment"
ASSIGNMENT = "Card Equipment Assignment"
EVERY_ROLE = (
	"Card Operator",
	"Card User",
	"Card Supervisor",
	"Card Manager",
	"Accounts User",
	"Accounts Manager",
	"System Manager",
)
# the roles that read each permlevel of Card Equipment in Desk (its DocPerm table)
EQUIPMENT_READERS = ("Card User", "Card Supervisor", "Card Manager", "Accounts Manager", "System Manager")
LEVEL1 = {"Card User", "Card Manager", "Accounts Manager", "System Manager"}
LEVEL2 = {"Card Manager", "Accounts Manager", "System Manager"}
ASSIGNMENT_READERS = ("Card User", "Card Manager", "Accounts Manager", "System Manager")


def _as(user, fn, *args, **kwargs):
	frappe.set_user(user)
	try:
		return fn(*args, **kwargs)
	finally:
		frappe.set_user("Administrator")


class TestMobileDocs(_CustomerCardsBase):
	def setUp(self):
		super().setUp()
		self.users = {role: self._user(role) for role in EVERY_ROLE}
		self.equipment = self._equipment()
		frappe.db.set_value(EQUIPMENT, self.equipment.name, {"site_location": "Yard A", "rate": 750})
		self.assignment = self._assignment(self.equipment.name)
		self.stamp = self._stamp(EQUIPMENT, self.equipment.name)

	def tearDown(self):
		frappe.set_user("Administrator")
		super().tearDown()

	# ---------- builders ----------
	def _user(self, role, restrict=None):
		email = f"mdocs-{role.lower().replace(' ', '')}-{frappe.generate_hash(length=6)}@example.com"
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": "FR-208 " + role,
				"send_welcome_email": 0,
				"roles": [{"role": role}],
			}
		).insert(ignore_permissions=True)
		if restrict:
			frappe.get_doc(
				{
					"doctype": "User Permission",
					"user": email,
					"allow": "Company",
					"for_value": restrict,
					"apply_to_all_doctypes": 1,
				}
			).insert(ignore_permissions=True)
		frappe.clear_cache(user=email)
		return email

	def _assignment(self, equipment):
		doc = frappe.new_doc(ASSIGNMENT)
		doc.update(
			{
				"equipment": equipment,
				"project": self.project,
				"from_date": "2026-09-01",
				"to_date": "2026-09-30",
			}
		)
		doc.insert(ignore_permissions=True)
		return doc

	def _stamp(self, doctype, name):
		return str(frappe.db.get_value(doctype, name, "modified"))

	def _new_values(self, **extra):
		return {
			"company": self.company,
			"ownership": "ملك",
			"equipment_name": "FR206-EQ-" + frappe.generate_hash(length=6),
			"equipment_type": self._m["etype"],
			"daily_hours": 10,
			**extra,
		}

	def _fields(self, doctype, user):
		"""fieldname -> permlevel of every field the form describes for the user."""
		form = _as(user, md.get_doc_form, doctype)
		out = {}
		for section in form["sections"]:
			for field in section["fields"]:
				out[field["fieldname"]] = field["permlevel"]
		return out

	# ---------- who gets which screen ----------
	def test_the_form_is_refused_to_roles_without_a_read_right(self):
		for role in ("Card Operator", "Accounts User"):
			with self.subTest(role=role), self.assertRaises(frappe.PermissionError):
				_as(self.users[role], md.get_doc_form, EQUIPMENT)
		for role in ("Card Operator", "Accounts User", "Card Supervisor"):
			with self.subTest(role=role, doctype=ASSIGNMENT), self.assertRaises(frappe.PermissionError):
				_as(self.users[role], md.get_doc_form, ASSIGNMENT)

	def test_an_unregistered_doctype_is_refused(self):
		for doctype in ("User", "Card Monthly Card", "Company"):
			with self.subTest(doctype=doctype), self.assertRaises(frappe.PermissionError):
				_as(self.users["System Manager"], md.get_doc_form, doctype)

	def test_rights_equal_the_role_permissions_of_desk(self):
		for role in EQUIPMENT_READERS:
			with self.subTest(role=role):
				frappe.set_user(self.users[role])
				try:
					form = md.get_doc_form(EQUIPMENT)
					for ptype in ("create", "write", "delete", "print"):
						self.assertEqual(form[ptype], bool(frappe.has_permission(EQUIPMENT, ptype)), ptype)
				finally:
					frappe.set_user("Administrator")

	def test_the_form_describes_only_the_levels_the_role_reads(self):
		for role in EQUIPMENT_READERS:
			with self.subTest(role=role):
				levels = set(self._fields(EQUIPMENT, self.users[role]).values())
				self.assertIn(0, levels)
				self.assertEqual(1 in levels, role in LEVEL1)
				self.assertEqual(2 in levels, role in LEVEL2)

	# ---------- list ----------
	def _every_name(self, doctype, **kwargs):
		"""The names the app lists, page after page."""
		names, start = [], 0
		while True:
			page = md.list_docs(doctype, start=start, page_length=100, **kwargs)
			names += [r["name"] for r in page["rows"]]
			if not page["has_more"]:
				return names
			start += 100

	def test_list_returns_exactly_what_desk_lists_and_no_unreadable_column(self):
		for role in EQUIPMENT_READERS:
			with self.subTest(role=role):
				frappe.set_user(self.users[role])
				try:
					desk = sorted(frappe.get_list(EQUIPMENT, pluck="name", limit_page_length=0))
					self.assertEqual(sorted(self._every_name(EQUIPMENT)), desk)
					row = next(
						r
						for r in md.list_docs(EQUIPMENT, page_length=100, txt=self.equipment.name)["rows"]
						if r["name"] == self.equipment.name
					)
					# ownership and company are permlevel 1
					self.assertEqual("ownership" in row, role in LEVEL1)
					self.assertEqual("company" in row, role in LEVEL1)
				finally:
					frappe.set_user("Administrator")

	def test_list_filters_are_checked(self):
		manager = self.users["Card Manager"]
		with self.assertRaises(frappe.ValidationError):
			_as(manager, md.list_docs, EQUIPMENT, json.dumps({"rate": 750}))
		with self.assertRaises(frappe.ValidationError):
			_as(manager, md.list_docs, EQUIPMENT, "not json")
		# a level-1 filter is refused for a role that cannot read the field
		with self.assertRaises(frappe.ValidationError):
			_as(self.users["Card Supervisor"], md.list_docs, EQUIPMENT, json.dumps({"ownership": "ملك"}))
		found = _as(manager, md.list_docs, EQUIPMENT, json.dumps({"company": self.company}))
		self.assertTrue(found["rows"])

	def test_roles_without_a_read_right_list_nothing(self):
		for role in ("Card Operator", "Accounts User"):
			with self.subTest(role=role), self.assertRaises(frappe.PermissionError):
				_as(self.users[role], md.list_docs, EQUIPMENT)

	# ---------- one record: the same fields as Desk's form ----------
	@staticmethod
	def _norm(value):
		if isinstance(value, int | float) and not isinstance(value, bool):
			return float(value)
		return None if value in (None, "") else str(value)

	def test_get_doc_returns_exactly_the_fields_desk_loads(self):
		meta = frappe.get_meta(EQUIPMENT)
		for role in EQUIPMENT_READERS:
			with self.subTest(role=role):
				frappe.set_user(self.users[role])
				try:
					desk = frappe.client.get(EQUIPMENT, self.equipment.name)
					doc = md.get_doc(EQUIPMENT, self.equipment.name)["doc"]
					# every value the app returns is the value Desk's document holds
					for key, value in doc.items():
						if key in ("name", "modified", "docstatus") or isinstance(value, list):
							continue
						self.assertEqual(self._norm(value), self._norm(desk.get(key)), key)
					# and a field is returned exactly when the role reads its level
					for df in meta.fields:
						if df.fieldtype not in md.TYPED or df.hidden:
							continue
						level = frappe.utils.cint(df.permlevel)
						allowed = (
							level == 0 or (level == 1 and role in LEVEL1) or (level == 2 and role in LEVEL2)
						)
						self.assertEqual(df.fieldname in doc, allowed, df.fieldname)
					self.assertEqual(doc["site_location"], "Yard A")
				finally:
					frappe.set_user("Administrator")

	def _fields_now(self):
		out = {}
		for section in md.get_doc_form(EQUIPMENT)["sections"]:
			for field in section["fields"]:
				out[field["fieldname"]] = field["permlevel"]
		return out

	def test_get_doc_refuses_the_roles_without_a_read_right(self):
		for role in ("Card Operator", "Accounts User"):
			with self.subTest(role=role), self.assertRaises(frappe.PermissionError):
				_as(self.users[role], md.get_doc, EQUIPMENT, self.equipment.name)

	def test_action_flags_equal_the_permission_checks_of_desk(self):
		for role in EQUIPMENT_READERS:
			with self.subTest(role=role):
				frappe.set_user(self.users[role])
				try:
					flags = md.get_doc(EQUIPMENT, self.equipment.name)["actions"]
					doc = frappe.get_doc(EQUIPMENT, self.equipment.name)
					self.assertEqual(flags["edit"], bool(frappe.has_permission(EQUIPMENT, "write", doc=doc)))
					self.assertEqual(
						flags["delete"], bool(frappe.has_permission(EQUIPMENT, "delete", doc=doc))
					)
				finally:
					frappe.set_user("Administrator")

	# ---------- cross company and BOLA ----------
	def test_a_user_of_another_company_cannot_read_or_change_the_equipment(self):
		other = f"MD-B-{self.token}"
		company = frappe.new_doc("Company")
		company.update(
			{
				"company_name": other,
				"abbr": "MD" + self.token[:5].upper(),
				"default_currency": frappe.db.get_value("Company", self.company, "default_currency"),
				"country": frappe.db.get_value("Company", self.company, "country"),
			}
		)
		company.name = other
		company.db_insert()
		user = self._user("Card Manager", restrict=other)
		with self.assertRaises(frappe.PermissionError):
			_as(user, md.get_doc, EQUIPMENT, self.equipment.name)
		with self.assertRaises(frappe.PermissionError):
			_as(user, md.delete_doc, EQUIPMENT, self.equipment.name)
		with self.assertRaises(frappe.PermissionError):
			_as(
				user,
				md.save_doc,
				EQUIPMENT,
				json.dumps(
					{"name": self.equipment.name, "modified": self.stamp, "values": {"site_location": "x"}}
				),
			)
		self.assertNotIn(
			self.equipment.name,
			{r["name"] for r in _as(user, md.list_docs, EQUIPMENT, page_length=100)["rows"]},
		)
		self.assertEqual(frappe.db.get_value(EQUIPMENT, self.equipment.name, "site_location"), "Yard A")

	def test_an_unknown_name_is_refused(self):
		for name in ("CEQ-NOPE-0001", ""):
			with (
				self.subTest(name=name),
				self.assertRaises((frappe.PermissionError, frappe.DoesNotExistError)),
			):
				_as(self.users["Card Manager"], md.get_doc, EQUIPMENT, name)

	# ---------- create and edit ----------
	def test_card_manager_creates_and_edits_equipment(self):
		manager = self.users["Card Manager"]
		result = _as(manager, md.save_doc, EQUIPMENT, json.dumps({"values": self._new_values()}))
		stored = frappe.get_doc(EQUIPMENT, result["name"])
		self.assertEqual(stored.owner, manager)
		self.assertEqual(stored.ownership, "ملك")
		_as(
			manager,
			md.save_doc,
			EQUIPMENT,
			json.dumps(
				{
					"name": stored.name,
					"modified": result["modified"],
					"values": {"site_location": "Yard B", "plate_no": "ABC 123"},
				}
			),
		)
		self.assertEqual(frappe.db.get_value(EQUIPMENT, stored.name, "site_location"), "Yard B")

	def test_card_user_edits_level_zero_only_and_cannot_create(self):
		"""Desk: a Card User writes level 0 of an existing machine, cannot create one, and reads level 1 only."""
		user = self.users["Card User"]
		with self.assertRaises(frappe.PermissionError):
			_as(user, md.save_doc, EQUIPMENT, json.dumps({"values": self._new_values()}))
		_as(
			user,
			md.save_doc,
			EQUIPMENT,
			json.dumps(
				{
					"name": self.equipment.name,
					"modified": self.stamp,
					"values": {"site_location": "Yard C", "rate": 999},
				}
			),
		)
		self.assertEqual(frappe.db.get_value(EQUIPMENT, self.equipment.name, "site_location"), "Yard C")
		self.assertEqual(
			frappe.db.get_value(EQUIPMENT, self.equipment.name, "rate"), 750, "level 1 is not typable"
		)

	def test_read_only_roles_cannot_write(self):
		for role in ("Card Supervisor", "Accounts Manager"):
			with self.subTest(role=role), self.assertRaises(frappe.PermissionError):
				_as(
					self.users[role],
					md.save_doc,
					EQUIPMENT,
					json.dumps(
						{
							"name": self.equipment.name,
							"modified": self.stamp,
							"values": {"site_location": "x"},
						}
					),
				)

	def test_the_version_is_required_to_save(self):
		manager = self.users["Card Manager"]
		for modified in (None, "", "2000-01-01 00:00:00"):
			with self.subTest(modified=modified), self.assertRaises(frappe.TimestampMismatchError):
				_as(
					manager,
					md.save_doc,
					EQUIPMENT,
					json.dumps(
						{"name": self.equipment.name, "modified": modified, "values": {"site_location": "x"}}
					),
				)
		self.assertEqual(frappe.db.get_value(EQUIPMENT, self.equipment.name, "site_location"), "Yard A")

	def test_a_field_the_form_does_not_type_is_ignored(self):
		manager = self.users["Card Manager"]
		forged = {
			"owner": "Guest",
			"docstatus": 1,
			"current_project": "X",
			"serial_no_key": "k",
			"modified": "x",
		}
		result = _as(
			manager, md.save_doc, EQUIPMENT, json.dumps({"values": {**self._new_values(), **forged}})
		)
		stored = frappe.get_doc(EQUIPMENT, result["name"])
		self.assertEqual(stored.owner, manager)
		self.assertEqual(stored.docstatus, 0)
		self.assertFalse(stored.current_project)
		self.assertFalse(stored.serial_no_key)

	def test_a_repeated_table_row_name_is_refused(self):
		"""A table row sent twice would be counted twice."""
		eq = frappe.get_doc(EQUIPMENT, self.equipment.name)
		eq.append("consumption_rates", {"valid_from": frappe.utils.nowdate(), "litres_per_hour": 10})
		eq.save(ignore_permissions=True)
		eq.reload()
		row = eq.consumption_rates[0].name
		payload = {
			"name": eq.name,
			"modified": self._stamp(EQUIPMENT, eq.name),
			"tables": {"consumption_rates": [{"name": row}, {"name": row}]},
		}
		with self.assertRaises(frappe.ValidationError):
			_as(self.users["Card Manager"], md.save_doc, EQUIPMENT, json.dumps(payload))

	def test_a_card_user_cannot_change_a_level_one_table(self):
		eq = frappe.get_doc(EQUIPMENT, self.equipment.name)
		eq.append("consumption_rates", {"valid_from": frappe.utils.nowdate(), "litres_per_hour": 10})
		eq.save(ignore_permissions=True)
		eq.reload()
		payload = {
			"name": eq.name,
			"modified": self._stamp(EQUIPMENT, eq.name),
			"tables": {"consumption_rates": []},
		}
		_as(self.users["Card User"], md.save_doc, EQUIPMENT, json.dumps(payload))
		self.assertEqual(len(frappe.get_doc(EQUIPMENT, eq.name).consumption_rates), 1)

	def test_delete_is_the_system_managers(self):
		# a machine nothing links to (the assignment of setUp links the other one)
		fresh = self._equipment()
		with self.assertRaises(frappe.PermissionError):
			_as(self.users["Card Manager"], md.delete_doc, EQUIPMENT, fresh.name)
		_as(self.users["System Manager"], md.delete_doc, EQUIPMENT, fresh.name)
		self.assertFalse(frappe.db.exists(EQUIPMENT, fresh.name))

	# ---------- assignments ----------
	def test_assignments_follow_their_own_permissions(self):
		for role in ASSIGNMENT_READERS:
			with self.subTest(role=role):
				frappe.set_user(self.users[role])
				try:
					rows = md.list_docs(ASSIGNMENT, json.dumps({"equipment": self.equipment.name}))["rows"]
					self.assertEqual({r["name"] for r in rows}, {self.assignment.name})
					flags = md.get_doc(ASSIGNMENT, self.assignment.name)["actions"]
					doc = frappe.get_doc(ASSIGNMENT, self.assignment.name)
					self.assertEqual(flags["edit"], bool(frappe.has_permission(ASSIGNMENT, "write", doc=doc)))
				finally:
					frappe.set_user("Administrator")

	def test_card_manager_creates_an_assignment_and_overlap_is_refused(self):
		manager = self.users["Card Manager"]
		other = self._equipment()
		values = {
			"equipment": other.name,
			"project": self.project,
			"from_date": "2026-10-01",
			"to_date": "2026-10-31",
		}
		made = _as(manager, md.save_doc, ASSIGNMENT, json.dumps({"values": values}))
		self.assertEqual(frappe.db.get_value(ASSIGNMENT, made["name"], "equipment"), other.name)
		with self.assertRaises(frappe.ValidationError):
			_as(
				manager,
				md.save_doc,
				ASSIGNMENT,
				json.dumps({"values": {**values, "from_date": "2026-10-15"}}),
			)

	def test_card_user_cannot_write_an_assignment(self):
		with self.assertRaises(frappe.PermissionError):
			_as(
				self.users["Card User"],
				md.save_doc,
				ASSIGNMENT,
				json.dumps(
					{
						"name": self.assignment.name,
						"modified": self._stamp(ASSIGNMENT, self.assignment.name),
						"values": {"notes": "x"},
					}
				),
			)

	# ---------- link search ----------
	def test_link_search_follows_the_field_and_the_level(self):
		manager = self.users["Card Manager"]
		found = _as(manager, md.search_link, ASSIGNMENT, "equipment", self.equipment.equipment_name)
		self.assertIn(self.equipment.name, {o["value"] for o in found})
		for doctype, fieldname in (
			(EQUIPMENT, "site_location"),
			(EQUIPMENT, "no_such_field"),
			(ASSIGNMENT, "from_date"),
		):
			with self.subTest(fieldname=fieldname), self.assertRaises(frappe.PermissionError):
				_as(manager, md.search_link, doctype, fieldname, "")
		# company is a level-1 link: a Card Supervisor cannot read it, so cannot search it
		with self.assertRaises(frappe.PermissionError):
			_as(self.users["Card Supervisor"], md.search_link, EQUIPMENT, "company", "")
		self.assertTrue(_as(manager, md.search_link, EQUIPMENT, "company", ""))

	# ---------- a reader without level 1 ----------
	def test_a_level_zero_reader_gets_no_commercial_field(self):
		"""A role that reads the machine at level 0 only (a Custom DocPerm) gets no rate, no ownership, no company and no
		table above level 0: the strip code, not the shipped DocPerm, is what holds here."""
		role = "FR206 Level Zero Reader"
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role}).insert(ignore_permissions=True)
		frappe.get_doc(
			{
				"doctype": "Custom DocPerm",
				"parent": EQUIPMENT,
				"parenttype": "DocType",
				"parentfield": "permissions",
				"role": role,
				"permlevel": 0,
				"read": 1,
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(doctype=EQUIPMENT)
		frappe.local.role_permissions = {}
		user = self._user(role)
		self.addCleanup(frappe.clear_cache, doctype=EQUIPMENT)
		fields = self._fields(EQUIPMENT, user)
		self.assertTrue(fields)
		self.assertEqual(set(fields.values()), {0})
		doc = _as(user, md.get_doc, EQUIPMENT, self.equipment.name)["doc"]
		for key in (
			"rate",
			"ownership",
			"company",
			"internal_hourly_rate",
			"components",
			"consumption_rates",
		):
			self.assertNotIn(key, doc, key)
		rows = _as(user, md.list_docs, EQUIPMENT, page_length=100)["rows"]
		self.assertTrue(rows)
		for row in rows:
			self.assertNotIn("ownership", row)
			self.assertNotIn("company", row)

	# ---------- review fixes (/code-review of PR #397) ----------
	def test_search_text_is_not_a_pattern(self):
		"""A % or _ typed in the search box is text, not a wildcard (no machine name holds one)."""
		manager = self.users["Card Manager"]
		for text in ("%", "_", "\\"):
			with self.subTest(text=text):
				self.assertEqual(_as(manager, md.list_docs, EQUIPMENT, txt=text)["rows"], [])
				self.assertEqual(_as(manager, md.search_link, ASSIGNMENT, "equipment", text), [])

	def test_a_table_is_renumbered_in_the_order_sent(self):
		eq = frappe.get_doc(EQUIPMENT, self.equipment.name)
		today = frappe.utils.nowdate()
		later = frappe.utils.add_days(today, 3)
		eq.append("consumption_rates", {"valid_from": today, "litres_per_hour": 10})
		eq.append("consumption_rates", {"valid_from": later, "litres_per_hour": 12})
		eq.save(ignore_permissions=True)
		eq.reload()
		first, second = eq.consumption_rates[0].name, eq.consumption_rates[1].name
		payload = {
			"name": eq.name,
			"modified": self._stamp(EQUIPMENT, eq.name),
			"tables": {"consumption_rates": [{"name": second}, {"name": first}]},
		}
		_as(self.users["Card Manager"], md.save_doc, EQUIPMENT, json.dumps(payload))
		stored = frappe.get_doc(EQUIPMENT, eq.name)
		self.assertEqual([r.name for r in stored.consumption_rates], [second, first])

	def test_a_bad_page_says_so(self):
		for kwargs in ({"page_length": 0}, {"page_length": 1000}, {"start": -1}):
			with self.subTest(kwargs=kwargs), self.assertRaisesRegex(frappe.ValidationError, "Invalid page"):
				_as(self.users["Card Manager"], md.list_docs, EQUIPMENT, **kwargs)

	def test_plain_text_is_kept_as_typed(self):
		"""Only the surrounding blanks go; a plain text field is not rewritten (Frappe sanitises HTML itself)."""
		self.assertEqual(md._scalar("  a < b & c  "), "a < b & c")
		self.assertIsNone(md._scalar("   "))

	# ---------- parity proofs (Fable review of PR #397: F1-F4) ----------
	def _other_company(self):
		name = f"MD-B-{self.token}"
		if not frappe.db.exists("Company", name):
			company = frappe.new_doc("Company")
			company.update(
				{
					"company_name": name,
					"abbr": "MD" + self.token[:5].upper(),
					"default_currency": frappe.db.get_value("Company", self.company, "default_currency"),
					"country": frappe.db.get_value("Company", self.company, "country"),
				}
			)
			company.name = name
			company.db_insert()
		return name

	def _permission(self, user, allow, value, applicable_for=None):
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": user,
				"allow": allow,
				"for_value": value,
				"applicable_for": applicable_for,
				"apply_to_all_doctypes": 0 if applicable_for else 1,
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=user)

	def _project(self, suffix):
		proj = frappe.new_doc("Project")
		proj.project_name = f"MD-PRJ-{suffix}-{self.token}"
		proj.company = self.company
		proj.cost_center = frappe.db.get_value(
			"Cost Center", {"company": self.company, "is_group": 0}, "name"
		)
		proj.insert(ignore_permissions=True)
		return proj.name

	def _result_of(self, fn):
		"""'ok' or the name of the exception, with the database as it was."""
		frappe.db.savepoint("md_outcome")
		try:
			fn()
			return "ok"
		except Exception as e:
			return type(e).__name__
		finally:
			frappe.db.rollback(save_point="md_outcome")
			frappe.clear_messages()

	def _desk_link(self, target, txt, reference):
		"""What the link search of Desk lists for the signed-in user (frappe.desk.search.search_link)."""
		from frappe.desk.search import search_link

		frappe.response.pop("results", None)
		result = search_link(target, txt, page_length=20, reference_doctype=reference)
		if result is None:
			result = frappe.response.get("results")
		return {r["value"] for r in result or []}

	def test_link_search_equals_the_picker_of_desk_per_role_and_for_a_restricted_user(self):
		other = self._other_company()
		restricted = self._user("Card Manager", restrict=other)
		cases = [(role, self.users[role]) for role in ASSIGNMENT_READERS] + [("restricted", restricted)]
		for role, user in cases:
			with self.subTest(role=role):
				frappe.set_user(user)
				try:
					app = {o["value"] for o in md.search_link(ASSIGNMENT, "equipment", self.equipment.name)}
					self.assertEqual(app, self._desk_link(EQUIPMENT, self.equipment.name, ASSIGNMENT))
					self.assertEqual(self.equipment.name in app, role != "restricted")
				finally:
					frappe.set_user("Administrator")

	def test_a_user_permission_applicable_for_the_form_limits_the_link_search_as_in_desk(self):
		wanted, other = self.equipment.name, self._equipment().name
		user = self._user("Card Manager")
		self._permission(user, "Card Equipment", wanted, applicable_for=ASSIGNMENT)
		frappe.set_user(user)
		try:
			app = {o["value"] for o in md.search_link(ASSIGNMENT, "equipment", "")}
			self.assertEqual(app, self._desk_link(EQUIPMENT, "", ASSIGNMENT))
			self.assertIn(wanted, app)
			self.assertNotIn(other, app)
		finally:
			frappe.set_user("Administrator")

	def test_a_select_only_user_gets_the_picker_of_desk_with_the_company_restriction(self):
		"""F1: a role with the select right only on the target lists what the picker of Desk lists: the User
		Permission on company still applies (no ignore_permissions)."""
		other = self._other_company()
		other_cc = f"MD-CC-B-{self.token} - X"
		frappe.get_doc(
			{
				"doctype": "Cost Center",
				"name": other_cc,
				"cost_center_name": other_cc,
				"company": other,
				"is_group": 0,
			}
		).db_insert()
		role = "FR206 Select Only"
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role}).insert(ignore_permissions=True)
		for doctype, rows in (
			("Cost Center", ({"permlevel": 0, "select": 1},)),
			(EQUIPMENT, ({"permlevel": 0, "read": 1}, {"permlevel": 2, "read": 1})),
		):
			for row in rows:
				frappe.get_doc(
					{
						"doctype": "Custom DocPerm",
						"parent": doctype,
						"parenttype": "DocType",
						"parentfield": "permissions",
						"role": role,
						**row,
					}
				).insert(ignore_permissions=True)
			frappe.clear_cache(doctype=doctype)
			self.addCleanup(frappe.clear_cache, doctype=doctype)
		frappe.local.role_permissions = {}
		user = self._user(role, restrict=self.company)
		frappe.set_user(user)
		try:
			app = {o["value"] for o in md.search_link(EQUIPMENT, "cost_center", "")}
			self.assertTrue(app, "the picker is not empty for a select-only user")
			self.assertNotIn(other_cc, app)
			self.assertEqual(app, self._desk_link("Cost Center", "", EQUIPMENT))
		finally:
			frappe.set_user("Administrator")

	def test_default_company_only_for_a_user_who_reads_the_company_field(self):
		"""F3: a Card Supervisor (level 0 only) is not told the company; the assignment form has none."""
		supervisor = self._user("Card Supervisor", restrict=self.company)
		manager = self._user("Card Manager", restrict=self.company)
		self.assertIsNone(_as(supervisor, md.get_doc_form, EQUIPMENT)["default_company"])
		self.assertEqual(_as(manager, md.get_doc_form, EQUIPMENT)["default_company"], self.company)
		self.assertIsNone(_as(manager, md.get_doc_form, ASSIGNMENT)["default_company"])

	def test_assignments_across_companies_through_the_app(self):
		other = self._other_company()
		machine_b = self._equipment()
		frappe.db.set_value(EQUIPMENT, machine_b.name, "company", other)
		made = frappe.new_doc(ASSIGNMENT)
		made.update(
			{
				"equipment": machine_b.name,
				"project": self.project,
				"from_date": "2026-09-01",
				"to_date": "2026-09-30",
			}
		)
		made.name = f"CEA-MD-B-{self.token}"
		made.flags.ignore_links = True
		made.db_insert()
		in_a = self._user("Card Manager", restrict=self.company)
		in_b = self._user("Card Manager", restrict=other)
		for user, mine, theirs in (
			(in_a, self.assignment.name, made.name),
			(in_b, made.name, self.assignment.name),
		):
			with self.subTest(user=user):
				frappe.set_user(user)
				try:
					desk = sorted(frappe.get_list(ASSIGNMENT, pluck="name", limit_page_length=0))
					self.assertEqual(sorted(self._every_name(ASSIGNMENT)), desk)
					self.assertIn(mine, desk)
					self.assertNotIn(theirs, desk)
					self.assertTrue(md.get_doc(ASSIGNMENT, mine)["doc"])
					edit = {
						"name": theirs,
						"modified": self._stamp(ASSIGNMENT, theirs),
						"values": {"notes": "x"},
					}
					for fn in (
						lambda: md.get_doc(ASSIGNMENT, theirs),
						lambda: md.delete_doc(ASSIGNMENT, theirs),
						lambda: md.save_doc(ASSIGNMENT, json.dumps(edit)),
					):
						with self.assertRaises(frappe.PermissionError):
							fn()
				finally:
					frappe.set_user("Administrator")

	def test_a_project_user_permission_limits_the_assignments_as_in_desk(self):
		wanted, other = self.project, self._project("other")
		second = self._equipment()
		hidden = frappe.new_doc(ASSIGNMENT)
		hidden.update(
			{"equipment": second.name, "project": other, "from_date": "2026-09-01", "to_date": "2026-09-30"}
		)
		hidden.insert(ignore_permissions=True)
		user = self._user("Card Manager")
		self._permission(user, "Project", wanted)
		frappe.set_user(user)
		try:
			desk = sorted(frappe.get_list(ASSIGNMENT, pluck="name", limit_page_length=0))
			self.assertEqual(sorted(self._every_name(ASSIGNMENT)), desk)
			self.assertIn(self.assignment.name, desk)
			self.assertNotIn(hidden.name, desk)
			with self.assertRaises(frappe.PermissionError):
				md.get_doc(ASSIGNMENT, hidden.name)
			# a project outside the permission is refused on a new assignment as it is on Desk
			values = {"equipment": self._equipment().name, "project": other, "from_date": "2026-10-01"}
			app = self._result_of(lambda: md.save_doc(ASSIGNMENT, json.dumps({"values": values})))

			def on_desk():
				doc = frappe.new_doc(ASSIGNMENT)
				doc.update(values)
				doc.insert()

			self.assertEqual(app, self._result_of(on_desk))
			self.assertEqual(app, "PermissionError")
		finally:
			frappe.set_user("Administrator")

	def test_moving_a_machine_to_another_company_is_refused_or_allowed_as_on_desk(self):
		other = self._other_company()
		restricted = self._user("Card Manager", restrict=self.company)
		free = self.users["Card Manager"]
		for label, user in (("restricted", restricted), ("unrestricted", free)):
			with self.subTest(user=label):
				frappe.set_user(user)
				try:
					payload = {
						"name": self.equipment.name,
						"modified": self._stamp(EQUIPMENT, self.equipment.name),
						"values": {"company": other},
					}
					app = self._result_of(lambda: md.save_doc(EQUIPMENT, json.dumps(payload)))

					def on_desk():
						doc = frappe.get_doc(EQUIPMENT, self.equipment.name)
						doc.company = other
						doc.save()

					self.assertEqual(app, self._result_of(on_desk))
					if label == "restricted":
						self.assertEqual(app, "PermissionError")
				finally:
					frappe.set_user("Administrator")

	# ---------- /code-review fixes: resolved defaults, hidden breaks, hidden row fields ----------
	def _property(self, doctype, fieldname, prop, value):
		frappe.make_property_setter(
			{
				"doctype": doctype,
				"doctype_or_field": "DocField",
				"fieldname": fieldname,
				"property": prop,
				"value": value,
				"property_type": "Check" if prop == "hidden" else "Data",
			}
		)
		frappe.clear_cache(doctype=doctype)
		self.addCleanup(frappe.clear_cache, doctype=doctype)

	def test_the_form_sends_resolved_defaults_never_the_raw_ones(self):
		"""A DocField default of Today or a Check's "0" must reach a new record as a date and as the number 0."""
		self._property(ASSIGNMENT, "from_date", "default", "Today")
		manager = self.users["Card Manager"]
		assignment = _as(manager, md.get_doc_form, ASSIGNMENT)
		self.assertEqual(assignment["defaults"].get("from_date"), frappe.utils.nowdate())
		equipment = _as(manager, md.get_doc_form, EQUIPMENT)
		self.assertEqual(equipment["defaults"]["is_unit"], 0)
		self.assertIsInstance(equipment["defaults"]["is_unit"], int)
		for form in (assignment, equipment):
			for section in form["sections"]:
				for field in section["fields"]:
					self.assertNotIn("default", field, "an unresolved default must not be sent")

	def test_defaults_only_name_fields_the_user_reads(self):
		manager = _as(self.users["Card Manager"], md.get_doc_form, EQUIPMENT)["defaults"]
		supervisor = _as(self.users["Card Supervisor"], md.get_doc_form, EQUIPMENT)["defaults"]
		levels = {f.fieldname: frappe.utils.cint(f.permlevel) for f in frappe.get_meta(EQUIPMENT).fields}
		for name in supervisor:
			self.assertEqual(levels[name], 0, name)
		self.assertTrue(set(supervisor) <= set(manager))

	def test_a_hidden_section_hides_its_fields(self):
		before = _as(self.users["Card Manager"], md.get_doc_form, EQUIPMENT)
		names = {f["fieldname"] for s in before["sections"] for f in s["fields"]}
		self.assertIn("registration_no", names)
		self._property(EQUIPMENT, "documents_section", "hidden", 1)
		after = _as(self.users["Card Manager"], md.get_doc_form, EQUIPMENT)
		names = {f["fieldname"] for s in after["sections"] for f in s["fields"]}
		self.assertNotIn("registration_no", names)
		self.assertIn("exit_date", names, "the next break starts a visible region again")

	def test_a_hidden_row_field_is_not_returned(self):
		self._property("Card Equipment Component", "role", "hidden", 1)
		row = frappe._dict(name="x", component="c", role="secret")
		out = md._row_payload(row, frappe.get_meta("Card Equipment Component"), {0, 1})
		self.assertNotIn("role", out)
		self.assertEqual(out["component"], "c")
