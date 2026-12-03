# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Numbered equipment names (Owner 2026-12-02): an equipment of a type with a name prefix
("Crusher No.") is named "<prefix> N". The tests use their own equipment type and prefix,
so the numbers of the site's equipment never matter. All of it is rolled back."""

import contextlib
import io
import re
from unittest.mock import ANY, patch

import frappe
from frappe.tests import IntegrationTestCase

from card.numbered_name import number_of, numbered_prefix, used_numbers
from card.patches.v4_20_0 import refresh_numbered_names_on_submitted_cards, seed_crusher_name_prefix
from card.tests import test_asset_link
from card.tests.test_controllers import _days, _ensure_masters

LINK = "الأصل_في_erpnext"
RENTED = "إيجار"


class TestNumberedEquipmentName(IntegrationTestCase):
	# the fixed-asset fixtures of the Asset link tests (functions only: none of their tests runs here)
	_fixed_asset_account = test_asset_link.TestAssetLink._fixed_asset_account
	_asset_masters = test_asset_link.TestAssetLink._asset_masters
	_make_asset = test_asset_link.TestAssetLink._make_asset
	_user = test_asset_link.TestAssetLink._user
	_user_permission = test_asset_link.TestAssetLink._user_permission

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._m = _ensure_masters()

	def setUp(self):
		self.token = frappe.generate_hash(length=8)
		self.company = self._m["company"]
		self.prefix = f"TESTCR-{self.token} No."
		self.etype = self._type("TEST-NUMBERED-" + self.token, self.prefix)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _type(self, name, prefix=None):
		category = frappe.db.get_value("Card Equipment Type", self._m["etype"], "equipment_category")
		return (
			frappe.get_doc(
				{
					"doctype": "Card Equipment Type",
					"equipment_type_name": name,
					"equipment_category": category,
					"numbered_name_prefix": prefix,
				}
			)
			.insert(ignore_permissions=True)
			.name
		)

	def _equipment(self, equipment_name="any name", **kw):
		d = frappe.new_doc("Card Equipment")
		d.company = self.company
		d.equipment_type = kw.pop("equipment_type", self.etype)
		d.ownership = kw.pop("ownership", "ملك")
		d.equipment_name = equipment_name
		d.daily_hours = 8
		for key, value in kw.items():
			d.set(key, value)
		d.insert(ignore_permissions=True)
		d.reload()
		return d

	def _name(self, number):
		return f"{self.prefix} {number}"

	def _stored(self, equipment):
		return frappe.db.get_value("Card Equipment", equipment.name, "equipment_name")

	# ---------- the pure helpers ----------

	def test_number_of_reads_only_names_of_the_prefix(self):
		self.assertEqual(number_of("Crusher No. 8", "Crusher No."), 8)
		self.assertEqual(number_of(" Crusher No.12 ", "Crusher No."), 12)
		for other in ("Crusher 1", "Crusher No. 8 PF-1315V", "كسارة رقم 8", "Crusher No.", "", None):
			self.assertIsNone(number_of(other, "Crusher No."))
		self.assertEqual(numbered_prefix(self.etype), self.prefix)
		self.assertIsNone(numbered_prefix(self._m["etype"]))
		self.assertIsNone(numbered_prefix(None))

	# ---------- next free number ----------

	def test_new_equipment_takes_the_highest_number_plus_one(self):
		first = self._equipment()
		second = self._equipment(equipment_name="")
		self.assertEqual(first.equipment_name, self._name(1))
		self.assertEqual(second.equipment_name, self._name(2))
		# a number entered by hand is kept; the next automatic number follows the highest one
		seventh = self._equipment(equipment_name=self._name(7))
		self.assertEqual(seventh.equipment_name, self._name(7))
		self.assertEqual(self._equipment().equipment_name, self._name(8))
		self.assertEqual(
			used_numbers(self.company, self.prefix), {1: first.name, 2: second.name, 7: seventh.name, 8: ANY}
		)

	def test_a_type_without_a_prefix_keeps_free_names(self):
		eq = self._equipment(equipment_name="FREE-" + self.token, equipment_type=self._m["etype"])
		self.assertEqual(eq.equipment_name, "FREE-" + self.token)

	# ---------- unique ----------

	def test_a_number_is_used_once_in_the_company(self):
		first = self._equipment()
		for duplicate in (self._name(1), f"{self.prefix}01"):
			with self.assertRaisesRegex(frappe.ValidationError, "already used by equipment " + first.name):
				self._equipment(equipment_name=duplicate)
		second = self._equipment()
		second.equipment_name = self._name(1)
		with self.assertRaisesRegex(frappe.ValidationError, "already used by equipment " + first.name):
			second.save(ignore_permissions=True)
		self.assertEqual(self._stored(second), self._name(2))

	def test_number_already_used_names_the_equipment_only_to_a_user_who_may_read_it(self):
		# security review S4: as the duplicate check of plate and serial numbers, a hidden equipment is not named
		first = self._equipment()
		spare = self._equipment()
		hidden_from = self._user(["Card Manager"])
		self._user_permission(hidden_from, "Card Equipment", spare.name, applicable_for="Card Equipment")
		frappe.set_user(hidden_from)
		with self.assertRaises(frappe.ValidationError) as refused:
			self._equipment(equipment_name=self._name(1))
		self.assertNotIn(first.name, str(refused.exception))
		self.assertIn("already used by another equipment", str(refused.exception))
		# positive control: a user who may read it is told which equipment holds the number
		frappe.set_user(self._user(["Card Manager"]))
		with self.assertRaisesRegex(frappe.ValidationError, "already used by equipment " + first.name):
			self._equipment(equipment_name=self._name(1))

	def test_duplicate_message_is_translated_to_arabic(self):
		with open(frappe.get_app_path("card", "locale", "ar.po"), encoding="utf-8") as f:
			po = f.read()
		for msgid in (
			"The name {0} is already used by equipment {1}. Use another number.",
			"Number already used",
			"Equipment {0} is numbered: its name stays {1} with a number.",
			"Numbered name prefix",
		):
			self.assertRegex(po, rf'msgid "{re.escape(msgid)}"\nmsgstr "[^"]+"')

	# ---------- never renumbered ----------

	def test_existing_equipment_is_never_renumbered(self):
		first = self._equipment()
		second = self._equipment()
		# an equipment named before the rule: the type gets its prefix later
		legacy_type = self._type("TEST-LEGACY-" + self.token)
		legacy = self._equipment(equipment_name="Old crusher " + self.token, equipment_type=legacy_type)
		frappe.db.set_value("Card Equipment Type", legacy_type, "numbered_name_prefix", self.prefix)
		for eq in (first, second, legacy):
			eq.reload()
			eq.plate_no = "TST-" + frappe.generate_hash(length=6)
			eq.save(ignore_permissions=True)
		self.assertEqual(self._stored(first), self._name(1))
		self.assertEqual(self._stored(second), self._name(2))
		self.assertEqual(self._stored(legacy), "Old crusher " + self.token)
		# the owner numbers it later by entering the number
		legacy.reload()
		legacy.equipment_name = self._name(5)
		legacy.save(ignore_permissions=True)
		self.assertEqual(self._stored(legacy), self._name(5))

	def test_a_numbered_equipment_keeps_a_number(self):
		eq = self._equipment()
		eq.equipment_name = "Free text"
		with self.assertRaisesRegex(frappe.ValidationError, "is numbered"):
			eq.save(ignore_permissions=True)
		self.assertEqual(self._stored(eq), self._name(1))

	# ---------- Asset ----------

	def _asset_name(self, asset):
		return frappe.db.get_value("Asset", asset, "asset_name")

	def test_new_linked_equipment_writes_its_number_to_the_asset(self):
		asset = self._make_asset()
		old_name = self._asset_name(asset)
		eq = self._equipment(**{LINK: asset})
		self.assertEqual(eq.equipment_name, self._name(1))
		self.assertEqual(self._asset_name(asset), self._name(1))
		comments = frappe.get_all(
			"Comment",
			filters={"reference_doctype": "Asset", "reference_name": asset, "comment_type": "Info"},
			pluck="content",
		)
		self.assertEqual(len(comments), 1)
		self.assertIn(old_name, comments[0])
		self.assertIn(eq.name, comments[0])
		# a second save changes nothing on either side and writes no second comment
		eq.plate_no = "TST-" + self.token
		eq.save(ignore_permissions=True)
		self.assertEqual(self._stored(eq), self._name(1))
		self.assertEqual(self._asset_name(asset), self._name(1))
		self.assertEqual(
			frappe.db.count(
				"Comment", {"reference_doctype": "Asset", "reference_name": asset, "comment_type": "Info"}
			),
			1,
		)

	def test_the_numbered_name_of_the_asset_is_taken(self):
		asset = self._make_asset()
		frappe.db.set_value("Asset", asset, "asset_name", self._name(5))
		eq = self._equipment(**{LINK: asset})
		self.assertEqual(eq.equipment_name, self._name(5))
		# the Asset is renamed to another number: the equipment follows on its next save
		frappe.db.set_value("Asset", asset, "asset_name", self._name(6))
		eq.save(ignore_permissions=True)
		self.assertEqual(self._stored(eq), self._name(6))
		self.assertEqual(self._asset_name(asset), self._name(6))

	def test_asset_and_equipment_never_overwrite_each_other(self):
		asset = self._make_asset()
		eq = self._equipment(**{LINK: asset})
		# the Asset loses its numbered name: the equipment keeps the number and writes it back
		frappe.db.set_value("Asset", asset, "asset_name", "Renamed " + self.token)
		for _save in range(2):
			eq.reload()
			eq.save(ignore_permissions=True)
			self.assertEqual(self._stored(eq), self._name(1))
			self.assertEqual(self._asset_name(asset), self._name(1))

	def test_linking_a_free_named_asset_keeps_the_number(self):
		# code review: the form puts the Asset name in the name field when the Asset is picked
		eq = self._equipment()
		asset = self._make_asset()
		eq.set(LINK, asset)
		eq.equipment_name = self._asset_name(asset)
		eq.save(ignore_permissions=True)
		self.assertEqual(self._stored(eq), self._name(1))
		self.assertEqual(self._asset_name(asset), self._name(1))

	def test_asset_is_renamed_only_for_a_user_who_may_edit_it(self):
		asset = self._make_asset()
		old_name = self._asset_name(asset)
		with patch("card.card.doctype.card_equipment.card_equipment.may_rename_asset", return_value=False):
			eq = self._equipment(**{LINK: asset})
			eq.plate_no = "TST-" + self.token
			eq.save(ignore_permissions=True)
		# the equipment has its number; the Asset keeps its name and gets no comment
		self.assertEqual(self._stored(eq), self._name(1))
		self.assertEqual(self._asset_name(asset), old_name)
		self.assertFalse(
			frappe.db.count(
				"Comment", {"reference_doctype": "Asset", "reference_name": asset, "comment_type": "Info"}
			)
		)
		# a user who may edit the Asset saves the equipment: the Asset takes the name
		eq.reload()
		eq.save(ignore_permissions=True)
		self.assertEqual(self._asset_name(asset), self._name(1))

	def _linked_equipment_with_a_foreign_asset_name(self):
		"""A numbered equipment linked to an Asset whose name is not the number: the next save of the
		equipment by a user decides, through that user's own permissions, whether the Asset is renamed."""
		asset = self._make_asset()
		eq = self._equipment(**{LINK: asset})
		self.assertEqual(self._asset_name(asset), eq.equipment_name)
		frappe.db.set_value("Asset", asset, "asset_name", "Renamed " + self.token)
		comments = {"reference_doctype": "Asset", "reference_name": asset, "comment_type": "Info"}
		return eq, asset, comments, frappe.db.count("Comment", comments)

	def _save_equipment_as(self, user, eq):
		frappe.set_user(user)
		doc = frappe.get_doc("Card Equipment", eq.name)
		doc.plate_no = "TST-" + frappe.generate_hash(length=6)
		doc.save()
		frappe.set_user("Administrator")

	def test_asset_rename_follows_the_asset_permissions_of_the_real_user(self):
		# security review S2: real roles, no patched helper
		# a Card Manager without a role on Asset: the equipment is saved, the Asset keeps its name
		eq, asset, comments, before = self._linked_equipment_with_a_foreign_asset_name()
		self._save_equipment_as(self._user(["Card Manager"]), eq)
		self.assertEqual(self._stored(eq), eq.equipment_name)
		self.assertEqual(self._asset_name(asset), "Renamed " + self.token)
		self.assertEqual(frappe.db.count("Comment", comments), before)
		# an Accounts User (write on Asset in ERPNext): the Asset takes the number, with its comment
		eq, asset, comments, before = self._linked_equipment_with_a_foreign_asset_name()
		self._save_equipment_as(self._user(["Card Manager", "Accounts User"]), eq)
		self.assertEqual(self._asset_name(asset), eq.equipment_name)
		self.assertEqual(frappe.db.count("Comment", comments), before + 1)
		# the same roles, limited by a User Permission to another Asset: this Asset is not theirs to edit
		eq, asset, comments, before = self._linked_equipment_with_a_foreign_asset_name()
		other_asset = self._make_asset()
		limited = self._user(["Card Manager", "Accounts User"])
		self._user_permission(limited, "Asset", other_asset, applicable_for="Asset")
		self._save_equipment_as(limited, eq)
		self.assertEqual(self._asset_name(asset), "Renamed " + self.token)
		self.assertEqual(frappe.db.count("Comment", comments), before)

	def test_a_type_change_to_a_numbered_type_checks_the_number(self):
		# code review: a name that already has the form of the prefix is checked when the type becomes numbered
		first = self._equipment()
		other = self._equipment(equipment_name=self._name(1), equipment_type=self._m["etype"])
		other.equipment_type = self.etype
		with self.assertRaisesRegex(frappe.ValidationError, "already used by equipment " + first.name):
			other.save(ignore_permissions=True)

	def test_used_numbers_can_be_a_locking_read(self):
		first = self._equipment()
		self.assertEqual(used_numbers(self.company, self.prefix, for_update=True), {1: first.name})
		self.assertEqual(used_numbers(self.company, self.prefix, exclude=first.name), {})
		# the wildcard characters of a prefix are plain text
		self.assertEqual(used_numbers(self.company, "TESTCR-%"), {})

	def test_asset_number_of_another_equipment_is_refused(self):
		first = self._equipment()
		asset = self._make_asset()
		frappe.db.set_value("Asset", asset, "asset_name", self._name(1))
		with self.assertRaisesRegex(frappe.ValidationError, "already used by equipment " + first.name):
			self._equipment(**{LINK: asset})
		self.assertEqual(self._asset_name(asset), self._name(1))

	def test_asset_of_a_free_name_type_is_not_renamed(self):
		asset = self._make_asset()
		name = self._asset_name(asset)
		eq = self._equipment(equipment_type=self._m["etype"], **{LINK: asset})
		self.assertEqual(eq.equipment_name, name)
		self.assertEqual(self._asset_name(asset), name)

	# ---------- patches ----------

	def test_seed_patch_sets_the_crusher_prefix_once(self):
		crusher = seed_crusher_name_prefix.CRUSHER_TYPE
		if not frappe.db.exists("Card Equipment Type", crusher):
			self._type(crusher)
		frappe.db.set_value("Card Equipment Type", crusher, "numbered_name_prefix", None)
		seed_crusher_name_prefix.execute()
		self.assertEqual(numbered_prefix(crusher), "Crusher No.")
		# a prefix the site already has is never replaced
		frappe.db.set_value("Card Equipment Type", crusher, "numbered_name_prefix", "Plant")
		seed_crusher_name_prefix.execute()
		self.assertEqual(numbered_prefix(crusher), "Plant")

	def _submitted_card(self, equipment, shift="نهاري"):
		card = frappe.new_doc("Card Monthly Card")
		card.equipment = equipment.name
		card.project = self._m["project"]
		card.shift = shift
		card.month = "09"
		card.year = 2026
		for row in _days([8, 8]):
			card.append("days", row)
		card.insert(ignore_permissions=True)
		card.submit()
		return card

	def _rented(self, **kw):
		supplier = frappe.new_doc("Supplier")
		supplier.supplier_name = "TEST-NUM-SUP-" + frappe.generate_hash(length=8)
		supplier.supplier_group = self._m["supplier_group"]
		supplier.insert(ignore_permissions=True)
		return self._equipment(
			ownership=RENTED, supplier=supplier.name, rate_type="باليوم", rate=750, daily_hours=10, **kw
		)

	def test_patch_refreshes_submitted_cards_of_numbered_equipment_only(self):
		frappe.db.set_single_value("Card Settings", "period_lock_date", None)
		frappe.clear_document_cache("Card Settings", "Card Settings")
		numbered = self._rented()
		free = self._rented(equipment_name="FREE-" + self.token, equipment_type=self._m["etype"])
		day = self._submitted_card(numbered)
		night = self._submitted_card(numbered, shift="ليلي")
		other = self._submitted_card(free)
		for card in (day, night, other):
			frappe.db.set_value(
				"Card Monthly Card", card.name, "equipment_name", "OLD NAME", update_modified=False
			)
		before = frappe.db.get_value(
			"Card Monthly Card", day.name, ["modified", "docstatus", "amount", "net_amount"], as_dict=True
		)
		versions = {"ref_doctype": "Card Monthly Card", "docname": ["in", [day.name, night.name, other.name]]}
		versions_before = frappe.db.count("Version", versions)

		changed = refresh_numbered_names_on_submitted_cards.execute()
		ours = [row for row in changed if row[1] == numbered.name]
		self.assertEqual(
			ours,
			[(card, numbered.name, "OLD NAME", self._name(1)) for card in sorted((day.name, night.name))],
		)
		for card in (day, night):
			self.assertEqual(
				frappe.db.get_value("Card Monthly Card", card.name, "equipment_name"), self._name(1)
			)
		# a card of an equipment without a numbered name keeps the name it copied
		self.assertEqual(frappe.db.get_value("Card Monthly Card", other.name, "equipment_name"), "OLD NAME")
		self.assertNotIn(other.name, [row[0] for row in changed])
		# only the display name changed: the card is still submitted, with the same amounts and timestamp
		after = frappe.db.get_value(
			"Card Monthly Card", day.name, ["modified", "docstatus", "amount", "net_amount"], as_dict=True
		)
		self.assertEqual(after, before)
		# one Version per changed card, with the old and the new name
		self.assertEqual(frappe.db.count("Version", versions), versions_before + 2)
		data = frappe.parse_json(
			frappe.get_all(
				"Version",
				filters={"ref_doctype": "Card Monthly Card", "docname": day.name},
				fields=["data"],
				order_by="creation desc",
				limit=1,
			)[0].data
		)
		self.assertEqual(data["changed"], [["equipment_name", "OLD NAME", self._name(1)]])

		# idempotent: a second run changes no card and writes no Version
		again = refresh_numbered_names_on_submitted_cards.execute()
		self.assertEqual([row for row in again if row[1] == numbered.name], [])
		self.assertEqual(frappe.db.count("Version", versions), versions_before + 2)

	def test_patch_prints_the_count_and_card_ids_only(self):
		# security review S3: names of equipment stay out of the migrate output
		frappe.db.set_single_value("Card Settings", "period_lock_date", None)
		frappe.clear_document_cache("Card Settings", "Card Settings")
		numbered = self._rented()
		card = self._submitted_card(numbered)
		frappe.db.set_value(
			"Card Monthly Card", card.name, "equipment_name", "OLD NAME " + self.token, update_modified=False
		)
		out = io.StringIO()
		with contextlib.redirect_stdout(out):
			refresh_numbered_names_on_submitted_cards.execute()
		text = out.getvalue()
		self.assertIn(card.name, text)
		self.assertRegex(text, r"submitted cards updated: \d+")
		self.assertNotIn("OLD NAME", text)
		self.assertNotIn(self.prefix, text)
		self.assertNotIn(numbered.equipment_name, text)

	def test_patch_treats_a_prefix_of_blanks_as_no_prefix(self):
		# code review F7: the controller reads blanks as "not numbered"; the patch does the same
		frappe.db.set_single_value("Card Settings", "period_lock_date", None)
		frappe.clear_document_cache("Card Settings", "Card Settings")
		blank_type = self._type("TEST-BLANK-" + self.token)
		frappe.db.set_value("Card Equipment Type", blank_type, "numbered_name_prefix", "   ")
		self.assertIsNone(numbered_prefix(blank_type))
		digits = str(int(frappe.generate_hash(length=6), 16))
		eq = self._rented(equipment_name=digits, equipment_type=blank_type)
		self.assertEqual(self._stored(eq), digits)
		card = self._submitted_card(eq)
		frappe.db.set_value(
			"Card Monthly Card", card.name, "equipment_name", "OLD NAME", update_modified=False
		)
		changed = refresh_numbered_names_on_submitted_cards.execute()
		self.assertNotIn(card.name, [row[0] for row in changed])
		self.assertEqual(frappe.db.get_value("Card Monthly Card", card.name, "equipment_name"), "OLD NAME")
