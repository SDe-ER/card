# Copyright (c) 2026, SDCE and contributors
# For license information, please see LICENSE
"""Catalog search (phase 1): the standard ERPNext catalogue read with the user's own rights;
OEM numbers, barcodes, alternatives and paging never reveal an item the user may not list."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from card import catalog
from card.tests.http_methods import declared_methods


class TestCatalog(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.token = frappe.generate_hash(length=6)
		self.root = self._group("ROOT", parent="All Item Groups", is_group=1)
		self.parts = self._group("PARTS", parent=self.root)
		self.other_group = self._group("OTHER", parent="All Item Groups")
		self.brand = self._brand("BR")
		self.manufacturer = self._manufacturer("MF")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	# ---------- builders ----------
	def _group(self, name, parent, is_group=0):
		group = f"CAT-{name}-{self.token}"
		frappe.get_doc(
			{
				"doctype": "Item Group",
				"item_group_name": group,
				"parent_item_group": parent,
				"is_group": is_group,
			}
		).insert(ignore_permissions=True)
		return group

	def _brand(self, name):
		brand = f"CAT-{name}-{self.token}"
		frappe.get_doc({"doctype": "Brand", "brand": brand}).insert(ignore_permissions=True)
		return brand

	def _manufacturer(self, name):
		manufacturer = f"CAT-{name}-{self.token}"
		frappe.get_doc({"doctype": "Manufacturer", "short_name": manufacturer}).insert(
			ignore_permissions=True
		)
		return manufacturer

	def _item(self, name, **values):
		code = f"CAT-{name}-{self.token}"
		doc = {
			"doctype": "Item",
			"item_code": code,
			"item_name": f"Catalog {name} {self.token}",
			"item_group": values.pop("item_group", self.parts),
			"stock_uom": "Nos",
			"is_stock_item": 1,
		}
		barcode = values.pop("barcode", None)
		if barcode:
			doc["barcodes"] = [{"barcode": barcode}]
		doc.update(values)
		frappe.get_doc(doc).insert(ignore_permissions=True)
		return code

	def _oem(self, item_code, part_no):
		frappe.get_doc(
			{
				"doctype": "Item Manufacturer",
				"item_code": item_code,
				"manufacturer": self.manufacturer,
				"manufacturer_part_no": part_no,
			}
		).insert(ignore_permissions=True)

	def _alternative(self, item_code, alternative, two_way=0):
		frappe.get_doc(
			{
				"doctype": "Item Alternative",
				"item_code": item_code,
				"alternative_item_code": alternative,
				"two_way": two_way,
			}
		).insert(ignore_permissions=True)

	def _user(self, prefix, roles):
		email = f"cat-{prefix}-{self.token}@example.com"
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": prefix,
				"send_welcome_email": 0,
				"roles": [{"role": r} for r in roles],
			}
		).insert(ignore_permissions=True)
		return email

	def _restrict(self, user, doctype, value):
		frappe.get_doc(
			{"doctype": "User Permission", "user": user, "allow": doctype, "for_value": value}
		).insert(ignore_permissions=True)

	def _as(self, user, fn, *args, **kwargs):
		frappe.set_user(user)
		try:
			return fn(*args, **kwargs)
		finally:
			frappe.set_user("Administrator")

	def _codes(self, result):
		return [row["item_code"] for row in result["items"]]

	# ---------- matching ----------
	def test_matches_item_name_code_barcode_and_oem_number(self):
		code = self._item("PUMP", barcode=f"BC{self.token}99")
		self._oem(code, f"OEM-{self.token}-7")
		self.assertIn(code, self._codes(catalog.search(f"Catalog PUMP {self.token}")))
		self.assertIn(code, self._codes(catalog.search(code)))
		self.assertIn(code, self._codes(catalog.search(f"BC{self.token}99")))
		self.assertIn(code, self._codes(catalog.search(f"OEM-{self.token}-7")))
		self.assertEqual(catalog.search(f"nothing-{self.token}")["items"], [])

	def test_like_wildcards_in_the_text_are_literal(self):
		self._item("PLAIN")
		self.assertEqual(catalog.search(f"%{self.token}")["items"], [])
		self.assertEqual(catalog.search(f"CAT_PLAIN_{self.token}")["items"], [])

	def test_item_group_filter_includes_sub_groups_and_brand_filter(self):
		in_parts = self._item("A")
		elsewhere = self._item("B", item_group=self.other_group, brand=self.brand)
		found = self._codes(catalog.search(self.token, item_group=self.root))
		self.assertIn(in_parts, found)
		self.assertNotIn(elsewhere, found)
		self.assertEqual(self._codes(catalog.search(self.token, brand=self.brand)), [elsewhere])

	def test_only_active_stock_or_purchase_items_are_listed(self):
		stock = self._item("STOCK")
		bought = self._item("BOUGHT", is_stock_item=0, is_purchase_item=1)
		service = self._item("SERVICE", is_stock_item=0, is_purchase_item=0)
		disabled = self._item("OFF", disabled=1)
		template = self._item("TPL")
		frappe.db.set_value("Item", template, "has_variants", 1)
		ended = self._item("ENDED")
		frappe.db.set_value("Item", ended, "end_of_life", add_days(nowdate(), -1))
		no_end = self._item("NOEND")
		frappe.db.set_value("Item", no_end, "end_of_life", None)
		found = set(self._codes(catalog.search(self.token, page_length=50)))
		self.assertTrue({stock, bought, no_end} <= found)
		self.assertFalse({service, disabled, template, ended} & found)

	# ---------- paging ----------
	def test_pages_follow_the_server_and_are_capped(self):
		codes = sorted(self._item(f"P{i:02d}") for i in range(5))
		first = catalog.search(self.token, page_length=2)
		second = catalog.search(self.token, start=2, page_length=2)
		last = catalog.search(self.token, start=4, page_length=2)
		self.assertTrue(first["has_more"])
		self.assertTrue(second["has_more"])
		self.assertFalse(last["has_more"])
		self.assertEqual(self._codes(first) + self._codes(second) + self._codes(last), codes)
		for i in range(55):
			self._item(f"MANY{i:02d}")
		self.assertEqual(len(catalog.search(self.token, page_length=500)["items"]), catalog.MAX_PAGE_LENGTH)

	def test_rows_carry_catalog_fields_only(self):
		code = self._item("ROW", brand=self.brand)
		frappe.db.set_value("Item", code, "image", "/files/cat-row.png")
		row = catalog.search(code)["items"][0]
		self.assertEqual(
			set(row),
			{
				"item_code",
				"item_name",
				"stock_uom",
				"image",
				"item_group",
				"item_group_label",
				"brand",
				"oem",
				"alternatives",
			},
		)
		self.assertEqual(
			(row["brand"], row["image"], row["item_group"]), (self.brand, "/files/cat-row.png", self.parts)
		)

	# ---------- alternatives ----------
	def test_alternatives_follow_erpnext_two_way(self):
		main = self._item("MAIN", allow_alternative_item=1)
		one_way = self._item("ONEWAY", allow_alternative_item=1)
		both = self._item("BOTH", allow_alternative_item=1)
		self._alternative(main, one_way)
		self._alternative(main, both, two_way=1)
		alts = {r["item_code"]: r for r in catalog.search(self.token, page_length=50)["items"]}
		self.assertEqual({a["item_code"] for a in alts[main]["alternatives"]}, {one_way, both})
		self.assertEqual(alts[one_way]["alternatives"], [])
		self.assertEqual([a["item_code"] for a in alts[both]["alternatives"]], [main])

	def test_disabled_alternative_is_not_shown(self):
		main = self._item("MAIN2", allow_alternative_item=1)
		alt = self._item("ALT2", allow_alternative_item=1)
		self._alternative(main, alt)
		frappe.db.set_value("Item", alt, "disabled", 1)
		self.assertEqual(catalog.search(main)["items"][0]["alternatives"], [])

	# ---------- who may read ----------
	def test_users_without_a_card_role_or_item_read_are_refused(self):
		outsider = self._user("out", [])
		for fn, args in ((catalog.search, ("x",)), (catalog.filter_options, ("brand",))):
			with self.assertRaises(frappe.PermissionError):
				self._as(outsider, fn, *args)
			with self.assertRaises(frappe.PermissionError):
				self._as("Guest", fn, *args)

	def test_endpoints_are_get_only(self):
		for fn in (catalog.search, catalog.filter_options):
			self.assertEqual(declared_methods(fn), ["GET"])

	def test_operator_sees_oem_and_alternatives_but_nothing_restricted(self):
		main = self._item("OPMAIN", allow_alternative_item=1)
		alt = self._item("OPALT", allow_alternative_item=1)
		self._alternative(main, alt)
		self._oem(main, f"OP-OEM-{self.token}")
		operator = self._user("op", ["Card Operator"])
		row = self._as(operator, catalog.search, f"OP-OEM-{self.token}")["items"][0]
		self.assertEqual(row["item_code"], main)
		self.assertEqual(row["oem"], [{"manufacturer": self.manufacturer, "part_no": f"OP-OEM-{self.token}"}])
		self.assertEqual([a["item_code"] for a in row["alternatives"]], [alt])
		self.assertNotIn("stock_qty", row)

	def test_item_reader_without_card_role_gets_no_oem_without_manufacturer_rights(self):
		code = self._item("NOOEM")
		self._oem(code, f"HIDDEN-{self.token}")
		reader = self._user("rd", ["Sales User"])
		self.assertEqual(self._as(reader, catalog.search, f"HIDDEN-{self.token}")["items"], [])
		row = self._as(reader, catalog.search, code)["items"][0]
		self.assertEqual(row["oem"], [])

	def test_item_group_user_permission_limits_item_readers(self):
		allowed = self._item("SEEN")
		hidden = self._item("UNSEEN", item_group=self.other_group, allow_alternative_item=1)
		self._oem(hidden, f"HID-OEM-{self.token}")
		supervisor = self._user("sv", ["Card Supervisor", "Stock User"])
		self._restrict(supervisor, "Item Group", self.parts)
		self.assertEqual(
			self._codes(self._as(supervisor, catalog.search, self.token, page_length=50)), [allowed]
		)
		# an OEM number of a hidden item finds nothing
		self.assertEqual(self._as(supervisor, catalog.search, f"HID-OEM-{self.token}")["items"], [])

	def test_item_group_user_permission_limits_operators(self):
		allowed = self._item("OPSEEN", allow_alternative_item=1)
		hidden = self._item("OPHIDDEN", item_group=self.other_group, allow_alternative_item=1)
		self._alternative(allowed, hidden)
		self._oem(hidden, f"OPHID-{self.token}")
		operator = self._user("op2", ["Card Operator"])
		self._restrict(operator, "Item Group", self.parts)
		result = self._as(operator, catalog.search, self.token, page_length=50)
		self.assertEqual(self._codes(result), [allowed])
		# the hidden item is neither an alternative, nor found by its OEM number, nor counted in paging
		self.assertEqual(result["items"][0]["alternatives"], [])
		self.assertEqual(self._as(operator, catalog.search, f"OPHID-{self.token}")["items"], [])
		self.assertFalse(self._as(operator, catalog.search, self.token, page_length=1)["has_more"])

	def test_alternative_hidden_from_an_item_reader_is_not_shown(self):
		main = self._item("RMAIN", allow_alternative_item=1)
		hidden = self._item("RHIDDEN", item_group=self.other_group, allow_alternative_item=1)
		self._alternative(main, hidden)
		supervisor = self._user("sv2", ["Card Supervisor", "Stock User"])
		self._restrict(supervisor, "Item Group", self.parts)
		self.assertEqual(self._as(supervisor, catalog.search, main)["items"][0]["alternatives"], [])

	# ---------- filters ----------
	def test_filter_options_search_page_and_respect_user_permissions(self):
		other = self._brand("BR2")
		names = [o["value"] for o in catalog.filter_options("brand", self.token)]
		self.assertEqual(names, sorted([self.brand, other]))
		self.assertEqual(len(catalog.filter_options("brand", self.token, page_length=1)), 1)
		operator = self._user("op3", ["Card Operator"])
		self._restrict(operator, "Brand", self.brand)
		self.assertEqual(
			[o["value"] for o in self._as(operator, catalog.filter_options, "brand", self.token)],
			[self.brand],
		)
		with self.assertRaises(frappe.ValidationError):
			catalog.filter_options("warehouse")

	def test_item_group_label_is_translated(self):
		self._item("TR")
		frappe.get_doc(
			{"doctype": "Translation", "language": "ar", "source_text": self.parts, "translated_text": "قطع"}
		).insert(ignore_permissions=True)
		user = self._user("ar", ["Card Operator"])
		frappe.db.set_value("User", user, "language", "ar")
		frappe.set_user(user)
		frappe.local.lang = "ar"
		try:
			frappe.clear_cache()
			row = catalog.search(self.token)["items"][0]
			options = catalog.filter_options("item_group", self.parts)
		finally:
			frappe.local.lang = "en"
			frappe.set_user("Administrator")
		self.assertEqual(row["item_group_label"], "قطع")
		self.assertEqual(options, [{"value": self.parts, "label": "قطع"}])

	# ---------- review follow-ups ----------
	def test_item_group_options_match_the_translated_name(self):
		frappe.get_doc(
			{
				"doctype": "Translation",
				"language": "ar",
				"source_text": self.parts,
				"translated_text": "قطع غيار",
			}
		).insert(ignore_permissions=True)
		frappe.local.lang = "ar"
		try:
			frappe.clear_cache()
			found = catalog.filter_options("item_group", "غيار")
		finally:
			frappe.local.lang = "en"
		self.assertEqual(found, [{"value": self.parts, "label": "قطع غيار"}])

	def test_unknown_item_group_lists_nothing(self):
		self._item("ANY")
		self.assertEqual(
			catalog.search(self.token, item_group=f"missing-{self.token}"), {"items": [], "has_more": False}
		)

	def test_manufacturer_user_permission_limits_operators(self):
		other = self._manufacturer("MF2")
		mine = self._item("MINE")
		self._oem(mine, f"MINE-OEM-{self.token}")
		theirs = self._item("THEIRS", default_item_manufacturer=other)
		frappe.get_doc(
			{
				"doctype": "Item Manufacturer",
				"item_code": mine,
				"manufacturer": other,
				"manufacturer_part_no": f"OTHER-OEM-{self.token}",
			}
		).insert(ignore_permissions=True)
		operator = self._user("op4", ["Card Operator"])
		self._restrict(operator, "Manufacturer", self.manufacturer)
		found = self._as(operator, catalog.search, self.token, page_length=50)
		self.assertNotIn(theirs, self._codes(found))
		row = next(r for r in found["items"] if r["item_code"] == mine)
		self.assertEqual([o["part_no"] for o in row["oem"]], [f"MINE-OEM-{self.token}"])
		self.assertEqual(self._as(operator, catalog.search, f"OTHER-OEM-{self.token}")["items"], [])

	def test_inline_search_items_follows_the_catalog_rules(self):
		from card import materials

		allowed = self._item("INSEEN", barcode=f"IN{self.token}BC")
		hidden = self._item("INHIDDEN", item_group=self.other_group)
		ended = self._item("INENDED")
		frappe.db.set_value("Item", ended, "end_of_life", add_days(nowdate(), -1))
		operator = self._user("op5", ["Card Operator"])
		self._restrict(operator, "Item Group", self.parts)
		found = {r["item_code"] for r in self._as(operator, materials.search_items, self.token)}
		self.assertEqual(found, {allowed})
		self.assertEqual(
			[r["item_code"] for r in self._as(operator, materials.search_items, f"IN{self.token}BC")],
			[allowed],
		)
		self.assertNotIn(hidden, found)

	def test_filter_options_use_applicable_for_of_the_listed_doctype(self):
		operator = self._user("op6", ["Card Operator"])
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": operator,
				"allow": "Item Group",
				"for_value": self.parts,
				"applicable_for": "Item Group",
			}
		).insert(ignore_permissions=True)
		groups = [o["value"] for o in self._as(operator, catalog.filter_options, "item_group", self.token)]
		self.assertEqual(groups, [self.parts])
		# a restriction that applies to Item only limits items, not the group list
		other = self._user("op7", ["Card Operator"])
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": other,
				"allow": "Item Group",
				"for_value": self.parts,
				"applicable_for": "Item",
			}
		).insert(ignore_permissions=True)
		groups = {o["value"] for o in self._as(other, catalog.filter_options, "item_group", self.token)}
		self.assertTrue({self.root, self.parts, self.other_group} <= groups)

	def test_barcode_and_oem_need_three_characters(self):
		code = self._item("SHORT", barcode="Z9")
		self.assertNotIn(code, self._codes(catalog.search("Z9")))

	# ---------- second review (R1, R2, R3, R7) ----------
	def test_filter_options_refuse_names_to_readers_without_rights_or_card_role(self):
		# R1: Maintenance User reads Item, not Brand or Item Group, and has no Card role
		reader = self._user("mu", ["Maintenance User"])
		self.assertEqual(self._as(reader, catalog.filter_options, "brand", self.token), [])
		self.assertEqual(self._as(reader, catalog.filter_options, "item_group", self.token), [])

	def test_hidden_oem_row_neither_matches_nor_shows(self):
		# R2: an Item User Permission that applies to Item Manufacturer hides the OEM row of item B
		# OEM numbers that are not part of the item codes or names, so only the OEM path can match
		visible = self._item("OEMA")
		other = self._item("OEMB")
		self._oem(visible, f"PNA{self.token}X")
		self._oem(other, f"PNB{self.token}X")
		operator = self._user("op8", ["Card Operator"])
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": operator,
				"allow": "Item",
				"for_value": visible,
				"applicable_for": "Item Manufacturer",
			}
		).insert(ignore_permissions=True)
		self.assertEqual(self._as(operator, catalog.search, f"PNB{self.token}X")["items"], [])
		row = self._as(operator, catalog.search, other)["items"][0]
		self.assertEqual(row["oem"], [])
		self.assertEqual(self._codes(self._as(operator, catalog.search, f"PNA{self.token}X")), [visible])

	def test_barcode_matches_are_not_lost_to_hidden_items(self):
		# R3: matches are found inside the permission query, so hidden matches cannot crowd out the
		# visible one; one row per item even with two matching barcodes
		for i in range(3):
			self._item(f"BCHID{i}", item_group=self.other_group, barcode=f"SHARED{self.token}{i}")
		seen = self._item("BCSEEN", barcode=f"SHARED{self.token}9")
		doc = frappe.get_doc("Item", seen)
		doc.append("barcodes", {"barcode": f"SHARED{self.token}8"})
		doc.save(ignore_permissions=True)
		operator = self._user("op9", ["Card Operator"])
		self._restrict(operator, "Item Group", self.parts)
		result = self._as(operator, catalog.search, f"SHARED{self.token}", page_length=1)
		self.assertEqual(self._codes(result), [seen])
		self.assertFalse(result["has_more"])

	def _both_paths(self, restrict):
		"""R7: the same User Permissions (and shares) give the same items through the restricted read
		(Card Operator, no Item read) and through Frappe's own frappe.get_list (Stock User)."""
		operator = self._user(f"cop{frappe.generate_hash(length=4)}", ["Card Operator"])
		reader = self._user(f"crd{frappe.generate_hash(length=4)}", ["Stock User"])
		for user in (operator, reader):
			restrict(user)
		frappe.clear_cache()
		conditions = [["item_code", "like", f"%{self.token}%"]]

		def items():
			return {row.item_code for row in catalog._list_items(conditions)}

		frappe.set_user(reader)
		self.assertTrue(catalog._role_reads("Item"))
		frappe.set_user(operator)
		self.assertFalse(catalog._role_reads("Item"))
		frappe.set_user("Administrator")
		return self._as(operator, items), self._as(reader, items)

	def test_filter_options_with_a_user_permission_and_a_shared_brand(self):
		# the restriction is then the only filter: one nested group (Frappe's single grouped form)
		other = self._brand("BR3")
		hidden = self._brand("BR4")
		operator = self._user("op10", ["Card Operator"])
		self._restrict(operator, "Brand", self.brand)
		frappe.share.add("Brand", other, operator, read=1, notify=0)
		frappe.set_user(operator)
		try:
			if catalog._role_reads("Brand"):
				self.skipTest("Card Operator reads Brand on this site; the restricted read is not used")
			names = {o["value"] for o in catalog.filter_options("brand")}
		finally:
			frappe.set_user("Administrator")
		self.assertIn(self.brand, names)
		self.assertIn(other, names)
		self.assertNotIn(hidden, names)

	@staticmethod
	def _forget_system_settings():
		# frappe.get_system_settings keeps the document in the client cache and on frappe.local
		from frappe.core.doctype.system_settings.system_settings import clear_system_settings_cache

		clear_system_settings_cache()
		if hasattr(frappe.local, "system_settings"):
			del frappe.local.system_settings

	def _contract_items(self):
		mf2 = self._manufacturer("MF7")
		brand2 = self._brand("BR7")
		return {
			"a": self._item("CA", brand=self.brand, default_item_manufacturer=self.manufacturer),
			"b": self._item("CB", brand=brand2, default_item_manufacturer=mf2),
			"c": self._item("CC", item_group=self.other_group),
			"d": self._item("CD"),
			"brand2": brand2,
			"mf2": mf2,
		}

	def test_contract_user_permissions_match_frappe_get_list(self):
		items = self._contract_items()
		cases = {
			"item group": lambda u: self._restrict(u, "Item Group", self.parts),
			"brand": lambda u: self._restrict(u, "Brand", self.brand),
			"manufacturer": lambda u: self._restrict(u, "Manufacturer", self.manufacturer),
			"item": lambda u: self._restrict(u, "Item", items["a"]),
			"applicable for item": lambda u: frappe.get_doc(
				{
					"doctype": "User Permission",
					"user": u,
					"allow": "Item Group",
					"for_value": self.parts,
					"applicable_for": "Item",
				}
			).insert(ignore_permissions=True),
			"applicable for another doctype": lambda u: frappe.get_doc(
				{
					"doctype": "User Permission",
					"user": u,
					"allow": "Item Group",
					"for_value": self.parts,
					"applicable_for": "Item Price",
				}
			).insert(ignore_permissions=True),
			"none": lambda u: None,
		}
		for label, restrict in cases.items():
			with self.subTest(label):
				restricted, standard = self._both_paths(restrict)
				self.assertEqual(restricted, standard, label)

	def test_contract_strict_user_permissions_match_frappe_get_list(self):
		self._contract_items()
		frappe.db.set_single_value("System Settings", "apply_strict_user_permissions", 1)
		self._forget_system_settings()
		try:
			restricted, standard = self._both_paths(lambda u: self._restrict(u, "Brand", self.brand))
		finally:
			frappe.db.set_single_value("System Settings", "apply_strict_user_permissions", 0)
			self._forget_system_settings()
		self.assertEqual(restricted, standard)
		self.assertTrue(restricted)

	def test_contract_shared_item_matches_frappe_get_list(self):
		items = self._contract_items()

		def restrict(user):
			self._restrict(user, "Item", items["a"])
			frappe.share.add("Item", items["c"], user, read=1, notify=0)

		restricted, standard = self._both_paths(restrict)
		self.assertEqual(restricted, standard)
		self.assertEqual(restricted, {items["a"], items["c"]})
