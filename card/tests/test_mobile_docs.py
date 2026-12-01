# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""FR-206 (Owner decision DEC-20261130-002, phase b): Card Mobile equipment and assignments with Desk parity.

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
				"first_name": "FR-206 " + role,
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
	def test_list_returns_what_desk_lists_and_no_unreadable_column(self):
		for role in EQUIPMENT_READERS:
			with self.subTest(role=role):
				frappe.set_user(self.users[role])
				try:
					desk = {r.name for r in frappe.get_list(EQUIPMENT, limit_page_length=0)}
					app = md.list_docs(EQUIPMENT, page_length=100, txt=self.equipment.equipment_name)
					names = {r["name"] for r in app["rows"]}
					self.assertIn(self.equipment.name, names)
					self.assertTrue(names <= desk)
					row = next(r for r in app["rows"] if r["name"] == self.equipment.name)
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
	def test_get_doc_returns_exactly_the_fields_desk_loads(self):
		for role in EQUIPMENT_READERS:
			with self.subTest(role=role):
				frappe.set_user(self.users[role])
				try:
					desk = frappe.client.get(EQUIPMENT, self.equipment.name)
					doc = md.get_doc(EQUIPMENT, self.equipment.name)["doc"]
					described = self._fields_now()
					for fieldname, level in described.items():
						if level >= 1:
							self.assertIn(role, LEVEL1 if level == 1 else LEVEL2, fieldname)
					# nothing Desk hides is returned
					for key in doc:
						if key in ("name", "modified", "docstatus") or isinstance(doc[key], list):
							continue
						self.assertIn(key, set(desk), key)
					self.assertEqual("rate" in doc, role in LEVEL1)
					self.assertEqual("internal_hourly_rate" in doc, role in LEVEL2)
					if role in LEVEL1:
						self.assertEqual(doc["rate"], desk.rate)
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
