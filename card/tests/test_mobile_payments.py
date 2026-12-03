# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Issue #364 (FR-212): the read-only supplier payments and customer collections of Card Mobile.

The oracle is Desk: a role sees a list only when it reads the payment document in Desk (``frappe.has_permission``)
and reads the Card amounts (permlevel 1 of Card Monthly Card). Only the links that exist are used: GL Posting Log and
Source -> the invoice -> Payment Entry Reference, and Card Cash Disbursement -> Journal Entry. Records are inserted
raw (fake data; only the stored fields matter to a permission check) and rolled back."""

import ast
import pathlib

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from card import mobile
from card import mobile_payments as mp
from card.tests.test_controllers import _ensure_masters

EVERY_ROLE = (
	"Card Operator",
	"Card User",
	"Card Supervisor",
	"Card Manager",
	"Accounts User",
	"Accounts Manager",
	"System Manager",
)
# the standard DocPerms: Payment Entry and Journal Entry are read by the Accounts roles, the amounts by the four Card
# money roles; only Accounts Manager has both, and Card Cash Disbursement as well
EXPECTED_KINDS = {role: [] for role in EVERY_ROLE}
EXPECTED_KINDS["Accounts Manager"] = ["supplier", "customer", "cash"]
FORBIDDEN_CALLS = {
	"insert",
	"save",
	"submit",
	"cancel",
	"delete",
	"delete_doc",
	"db_set",
	"set_value",
	"set_single_value",
	"commit",
	"db_insert",
	"db_update",
	"new_doc",
	"get_doc",
	"sql",
	"enqueue",
	"sendmail",
	"ignore_permissions",
	"get_all_with_permissions",
}


class TestMobilePayments(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._m = _ensure_masters()

	def setUp(self):
		frappe.set_user("Administrator")
		self.token = frappe.generate_hash(length=8)
		self.A = self._m["company"]
		self.B = self._raw(
			"Company",
			"TEST-PAY-CO-" + self.token,
			company_name="TEST-PAY-CO-" + self.token,
			abbr="P" + self.token[:6].upper(),
			default_currency=frappe.db.get_value("Company", self.A, "default_currency"),
			country=frappe.db.get_value("Company", self.A, "country"),
		)
		self.users = {role: self._user(role) for role in EVERY_ROLE}
		self.manager = self.users["Accounts Manager"]
		self.eq1 = self._equipment("ONE", self.A)
		self.eq2 = self._equipment("TWO", self.A)
		self.eq_b = self._equipment("OTHER", self.B)
		self.card1 = self._card(self.A, "1", self.eq1)
		self.card2 = self._card(self.A, "2", self.eq2)
		self.card_b = self._card(self.B, "B", self.eq_b)
		today = nowdate()
		# supplier payment of company A, against a purchase invoice CARD recognised for card 1
		self.pe_s1 = self._payment(
			self.A, "Pay", "Supplier", "SUP-1", "S1", today, 100, "PINV-1", "Purchase Invoice"
		)
		self._recognise(self.A, "Supplier", "Purchase Invoice", "PINV-1", [self.card1])
		# a second one, older, against an accrual journal entry recognised for card 2
		self.pe_s2 = self._payment(
			self.A, "Pay", "Supplier", "SUP-2", "S2", add_days(today, -10), 250, "ACC-JV-2", "Journal Entry"
		)
		self._recognise(self.A, "Supplier", "Journal Entry", "ACC-JV-2", [self.card2])
		# a customer collection of company A for card 1
		self.pe_c1 = self._payment(
			self.A, "Receive", "Customer", "CUS-1", "C1", today, 400, "SINV-1", "Sales Invoice"
		)
		self._recognise(self.A, "Customer", "Sales Invoice", "SINV-1", [self.card1])
		# a supplier payment of company B
		self.pe_b = self._payment(
			self.B, "Pay", "Supplier", "SUP-B", "SB", today, 999, "PINV-B", "Purchase Invoice"
		)
		self._recognise(self.B, "Supplier", "Purchase Invoice", "PINV-B", [self.card_b])
		# not Card related: an invoice with no GL Posting Log; a payment against a draft log; a cancelled payment
		self.pe_plain = self._payment(
			self.A, "Pay", "Supplier", "SUP-3", "S3", today, 50, "PINV-PLAIN", "Purchase Invoice"
		)
		self.pe_draft_log = self._payment(
			self.A, "Pay", "Supplier", "SUP-4", "S4", today, 60, "PINV-DRAFT", "Purchase Invoice"
		)
		self._recognise(self.A, "Supplier", "Purchase Invoice", "PINV-DRAFT", [self.card1], status="Draft")
		self.pe_cancelled = self._payment(
			self.A, "Pay", "Supplier", "SUP-5", "S5", today, 70, "PINV-1", "Purchase Invoice", docstatus=2
		)
		# cash disbursements: one with a live Journal Entry, one whose Journal Entry is cancelled, one of company B
		self.je_a = self._journal(self.A, 1)
		self.ccd_a = self._ccd(self.A, self.je_a, self.card1, self.eq1, 300)
		self.je_cancelled = self._journal(self.A, 2)
		self.ccd_cancelled = self._ccd(self.A, self.je_cancelled, self.card2, self.eq2, 310)
		self.je_b = self._journal(self.B, 1)
		self.ccd_b = self._ccd(self.B, self.je_b, self.card_b, self.eq_b, 320)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	# ---------- fixtures ----------
	def _raw(self, doctype, name, **values):
		doc = frappe.new_doc(doctype)
		doc.update(values)
		doc.name = name
		doc.db_insert()
		return name

	def _user(self, role, restrict=True):
		email = f"pay-{role.lower().replace(' ', '')}-{frappe.generate_hash(length=6)}@example.com"
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": "FR-212 " + role,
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
					"for_value": self.A,
					"apply_to_all_doctypes": 1,
				}
			).insert(ignore_permissions=True)
		frappe.clear_cache(user=email)
		return email

	def _equipment(self, label, company):
		return self._raw(
			"Card Equipment",
			f"TEST-PAY-EQ-{label}-{self.token}",
			company=company,
			equipment_name=f"Fake machine {label}",
			status="نشطة",
		)

	def _card(self, company, label, equipment):
		doc = frappe.get_doc(
			{
				"doctype": "Card Monthly Card",
				"name": f"EOMC-PAY-{label}-{self.token}",
				"company": company,
				"equipment": equipment,
				"equipment_name": frappe.db.get_value("Card Equipment", equipment, "equipment_name"),
				"month": "09",
				"year": 2026,
				"docstatus": 1,
			}
		)
		doc.flags.ignore_links = True
		doc.db_insert()
		return doc.name

	def _payment(
		self, company, kind, party_type, party, label, day, amount, reference, ref_doctype, docstatus=1
	):
		name = f"ACC-PAY-{label}-{self.token}"
		self._raw(
			"Payment Entry",
			name,
			company=company,
			payment_type=kind,
			party_type=party_type,
			party=party,
			party_name="Fake " + party,
			posting_date=day,
			base_paid_amount=amount,
			base_received_amount=amount,
			paid_amount=amount,
			received_amount=amount,
			reference_no="REF-" + label,
			docstatus=docstatus,
		)
		frappe.get_doc(
			{
				"doctype": "Payment Entry Reference",
				"name": frappe.generate_hash(length=10),
				"parent": name,
				"parenttype": "Payment Entry",
				"parentfield": "references",
				"reference_doctype": ref_doctype,
				"reference_name": f"{reference}-{self.token}",
				"allocated_amount": amount,
			}
		).db_insert()
		return name

	def _recognise(self, company, party_type, doctype, name, cards, status="Submitted"):
		log = frappe.get_doc(
			{
				"doctype": "GL Posting Log",
				"name": f"GLPL-{name}-{self.token}",
				"company": company,
				"party_type": party_type,
				"party": "SUP-X" if party_type == "Supplier" else "CUS-X",
				"month": "09",
				"year": 2026,
				"posting_type": doctype,
				"status": status,
				"posting_doctype": doctype,
				"posting_doc": f"{name}-{self.token}",
			}
		)
		log.db_insert()
		for card in cards:
			frappe.get_doc(
				{
					"doctype": "GL Posting Source",
					"name": frappe.generate_hash(length=10),
					"parent": log.name,
					"parenttype": "GL Posting Log",
					"parentfield": "sources",
					"source_doctype": "Card Monthly Card",
					"source_name": card,
					"amount": 1,
				}
			).db_insert()

	def _journal(self, company, label):
		return self._raw(
			"Journal Entry",
			f"ACC-JV-PAY-{label}-{self.token}" if company == self.A else f"ACC-JV-PAYB-{label}-{self.token}",
			company=company,
			voucher_type="Journal Entry",
			posting_date=nowdate(),
			total_debit=1,
			docstatus=1 if label != 2 else 2,
		)

	def _ccd(self, company, journal_entry, card, equipment, amount):
		doc = frappe.get_doc(
			{
				"doctype": "Card Cash Disbursement",
				"company": company,
				"supplier": "SUP-CASH",
				"card": card,
				"adjustment_row": "ROW-" + frappe.generate_hash(length=6),
				"equipment": equipment,
				"amount": amount,
				"payment_date": nowdate(),
				"cash_account": "CASH-X",
				"evidence": "fake",
				"status": "Posted",
				"journal_entry": journal_entry,
				"transaction_key": frappe.generate_hash(length=64),
			}
		)
		doc.db_insert()
		return doc.name

	def _as(self, user, fn, *args, **kwargs):
		frappe.set_user(user)
		try:
			return fn(*args, **kwargs)
		finally:
			frappe.set_user("Administrator")
			frappe.clear_messages()

	def _list(self, kind, user=None, **kwargs):
		return self._as(user or self.manager, mp.list_payments, kind, **kwargs)

	def _names(self, kind, **kwargs):
		return [row["name"] for row in self._list(kind, **kwargs)["rows"]]

	# ---------- no mutation path ----------
	def test_every_whitelisted_function_is_get_only(self):
		tree = ast.parse(pathlib.Path(mp.__file__).read_text())
		found = []
		for node in ast.walk(tree):
			if isinstance(node, ast.FunctionDef) and any(
				"whitelist" in ast.unparse(d) for d in node.decorator_list
			):
				found.append(node.name)
				self.assertEqual(
					frappe.allowed_http_methods_for_whitelisted_func[getattr(mp, node.name)],
					["GET"],
					node.name,
				)
		self.assertEqual(sorted(found), ["get_payments_access", "list_payments"])

	def test_the_module_calls_no_write_or_posting_function(self):
		tree = ast.parse(pathlib.Path(mp.__file__).read_text())
		called = set()
		for node in ast.walk(tree):
			if isinstance(node, ast.Call):
				func = node.func
				called.add(func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", ""))
			if isinstance(node, ast.keyword) and node.arg:
				called.add(node.arg)
		self.assertEqual(sorted(called & FORBIDDEN_CALLS), [])

	# ---------- who may read ----------
	def test_kinds_per_role_equal_desk_read_and_the_card_amount_rule(self):
		from card.field_privacy import can_view_money

		for role in EVERY_ROLE:
			with self.subTest(role=role):
				user = self.users[role]
				self.assertEqual(self._as(user, mp.allowed_kinds), EXPECTED_KINDS[role])
				# the oracle: Desk's own read right on every document of the kind, and the Card amount rule
				frappe.set_user(user)
				desk = {
					kind: all(frappe.has_permission(dt, "read") for dt in cfg["needs"])
					for kind, cfg in mp.KINDS.items()
				}
				money = can_view_money()
				frappe.set_user("Administrator")
				self.assertEqual([kind for kind, ok in desk.items() if ok and money], EXPECTED_KINDS[role])

	def test_access_and_lists_refuse_a_role_without_a_list(self):
		for role in EVERY_ROLE:
			if EXPECTED_KINDS[role]:
				continue
			with self.subTest(role=role):
				with self.assertRaises(frappe.PermissionError):
					self._as(self.users[role], mp.get_payments_access)
				for kind in mp.KINDS:
					with self.assertRaises(frappe.PermissionError):
						self._list(kind, user=self.users[role])

	def test_card_operator_never_sees_an_amount(self):
		operator = self.users["Card Operator"]
		for kind in mp.KINDS:
			with self.assertRaises(frappe.PermissionError):
				self._list(kind, user=operator)
		self.assertFalse(self._as(operator, mobile.get_session_context)["payments"])

	def test_guest_and_an_unknown_kind_are_refused(self):
		with self.assertRaises(frappe.PermissionError):
			self._as("Guest", mp.list_payments, "supplier")
		with self.assertRaises(frappe.PermissionError):
			self._list("everything")
		with self.assertRaises(frappe.PermissionError):
			self._list(["supplier"])

	def test_session_context_carries_the_payments_flag(self):
		self.assertTrue(self._as(self.manager, mobile.get_session_context)["payments"])
		self.assertFalse(self._as(self.users["Card Manager"], mobile.get_session_context)["payments"])

	def test_get_payments_access_lists_the_kinds(self):
		self.assertEqual(
			self._as(self.manager, mp.get_payments_access),
			{"kinds": ["supplier", "customer", "cash"], "view_money": True},
		)

	# ---------- what is listed ----------
	def test_supplier_payments_are_the_card_related_ones_only(self):
		names = self._names("supplier")
		self.assertEqual(names, [self.pe_s1, self.pe_s2])  # newest first
		for hidden in (self.pe_plain, self.pe_draft_log, self.pe_cancelled, self.pe_b, self.pe_c1):
			self.assertNotIn(hidden, names)

	def test_a_supplier_row_names_its_cards_equipment_amount_and_invoice(self):
		row = self._list("supplier")["rows"][0]
		self.assertEqual(row["doctype"], "Payment Entry")
		self.assertEqual(row["party"], "SUP-1")
		self.assertEqual(row["amount"], 100)
		# not sent: the allocation is in the party currency, and no screen shows the invoices (review F3, N3)
		self.assertNotIn("allocated", row)
		self.assertNotIn("invoices", row)
		self.assertEqual(row["currency"], frappe.db.get_value("Company", self.A, "default_currency"))
		self.assertEqual(row["cards_total"], 1)
		self.assertEqual(row["cards"][0]["name"], self.card1)
		self.assertEqual(row["cards"][0]["equipment"], self.eq1)

	def test_a_payment_against_an_accrual_journal_entry_is_listed(self):
		row = next(r for r in self._list("supplier")["rows"] if r["name"] == self.pe_s2)
		self.assertEqual(row["cards"][0]["name"], self.card2)

	def test_customer_collections(self):
		self.assertEqual(self._names("customer"), [self.pe_c1])
		self.assertEqual(self._list("customer")["rows"][0]["cards"][0]["name"], self.card1)

	def test_cash_disbursements_need_a_live_journal_entry(self):
		rows = self._list("cash")["rows"]
		self.assertEqual([r["disbursement"] for r in rows], [self.ccd_a])
		self.assertEqual(rows[0]["name"], self.je_a)
		self.assertEqual(rows[0]["doctype"], "Journal Entry")
		self.assertEqual(rows[0]["amount"], 300)
		self.assertEqual(rows[0]["equipment"], self.eq1)
		self.assertEqual(rows[0]["equipment_name"], "Fake machine ONE")
		self.assertEqual(rows[0]["cards"][0]["name"], self.card1)

	# ---------- filters, search, paging ----------
	def test_equipment_filter(self):
		self.assertEqual(self._names("supplier", equipment=self.eq2), [self.pe_s2])
		self.assertEqual(self._names("customer", equipment=self.eq2), [])
		self.assertEqual(
			[r["disbursement"] for r in self._list("cash", equipment=self.eq1)["rows"]], [self.ccd_a]
		)
		self.assertEqual(self._list("cash", equipment=self.eq2)["rows"], [])

	def test_date_filter_and_search(self):
		self.assertEqual(self._names("supplier", to_date=add_days(nowdate(), -5)), [self.pe_s2])
		self.assertEqual(self._names("supplier", from_date=add_days(nowdate(), -5)), [self.pe_s1])
		self.assertEqual(self._names("supplier", txt="SUP-2"), [self.pe_s2])
		self.assertEqual(self._names("supplier", txt="REF-S1"), [self.pe_s1])
		self.assertEqual(self._names("supplier", txt="nothing-like-this"), [])
		self.assertEqual(
			[r["disbursement"] for r in self._list("cash", txt="SUP-CASH")["rows"]], [self.ccd_a]
		)
		for bad in ("not a date",):
			with self.assertRaises(frappe.ValidationError):
				self._list("supplier", from_date=bad)

	def test_search_finds_what_the_screen_shows_cards_and_machines_too(self):
		# the card name and the machine name of a row's Cards and Equipment columns (review F2)
		self.assertEqual(self._names("supplier", txt=self.card2), [self.pe_s2])
		self.assertEqual(self._names("supplier", txt="Fake machine ONE"), [self.pe_s1])
		self.assertEqual(self._names("customer", txt="machine one"), [self.pe_c1])
		self.assertEqual(
			[r["disbursement"] for r in self._list("cash", txt="Fake machine ONE")["rows"]], [self.ccd_a]
		)
		self.assertEqual(
			[r["disbursement"] for r in self._list("cash", txt=self.card1)["rows"]], [self.ccd_a]
		)
		self.assertEqual(self._list("cash", txt="Fake machine TWO")["rows"], [])

	def test_search_wildcards_are_literal_and_the_text_is_capped(self):
		# "%" and "_" match themselves only (review F4, N4); a very long text is cut, not refused
		for kind in mp.KINDS:
			self.assertEqual(self._list(kind, txt="%")["rows"], [], kind)
			self.assertEqual(self._list(kind, txt="_")["rows"], [], kind)
		self.assertEqual(self._names("supplier", txt="SUP-_"), [])
		self.assertEqual(self._names("supplier", txt="SUP-" + "9" * 1000), [])

	def test_a_bad_date_or_a_reversed_range_is_refused(self):
		for kwargs in (
			{"from_date": "not a date"},
			{"to_date": "2026-13-45"},
			{"from_date": nowdate(), "to_date": add_days(nowdate(), -1)},
		):
			with self.subTest(**kwargs), self.assertRaises(frappe.ValidationError):
				self._list("supplier", **kwargs)

	def test_an_unknown_machine_is_refused_like_one_the_user_may_not_read(self):
		for name in ("CEQ-DOES-NOT-EXIST", self.eq_b):
			with self.subTest(name=name), self.assertRaises(frappe.PermissionError):
				self._list("supplier", equipment=name)

	def test_a_payment_whose_card_the_user_cannot_read_is_listed_without_it(self):
		# Desk's own rule: the user reads Payment Entry but not card 1's machine (User Permission on Card Equipment)
		user = self._user("Accounts Manager")
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": user,
				"allow": "Card Equipment",
				"for_value": self.eq2,
				"apply_to_all_doctypes": 1,
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=user)
		rows = {r["name"]: r for r in self._list("supplier", user=user)["rows"]}
		self.assertEqual(rows[self.pe_s1]["cards"], [])
		self.assertEqual(rows[self.pe_s1]["cards_total"], 0)
		self.assertEqual([c["name"] for c in rows[self.pe_s2]["cards"]], [self.card2])
		with self.assertRaises(frappe.PermissionError):
			self._list("supplier", user=user, equipment=self.eq1)

	def test_a_cash_row_names_no_machine_the_user_cannot_read(self):
		# a User Permission that limits Card Equipment itself, not the documents that link to it (review N2)
		user = self._user("Accounts Manager")
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": user,
				"allow": "Card Equipment",
				"for_value": self.eq2,
				"applicable_for": "Card Equipment",
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=user)
		rows = self._list("cash", user=user)["rows"]
		self.assertEqual([r["disbursement"] for r in rows], [self.ccd_a])
		self.assertIsNone(rows[0]["equipment"])
		self.assertIsNone(rows[0]["equipment_name"])

	def test_paging_is_server_side(self):
		first = self._list("supplier", page_length=1)
		self.assertEqual([r["name"] for r in first["rows"]], [self.pe_s1])
		self.assertTrue(first["has_more"])
		second = self._list("supplier", page_length=1, start=1)
		self.assertEqual([r["name"] for r in second["rows"]], [self.pe_s2])
		self.assertFalse(second["has_more"])
		self.assertEqual(self._list("supplier", page_length=10_000)["page_length"], mp.PAGE_MAX)

	# ---------- companies ----------
	def test_cross_company_is_refused_and_never_leaks(self):
		for kind in mp.KINDS:
			with self.assertRaises(frappe.PermissionError):
				self._list(kind, company=self.B)
		with self.assertRaises(frappe.PermissionError):
			self._list("supplier", equipment=self.eq_b)
		for kind in mp.KINDS:
			self.assertNotIn(self.B, str(self._list(kind)))
		self.assertNotIn(self.pe_b, self._names("supplier"))
		self.assertNotIn(self.je_b, self._names("cash"))

	def test_an_unrestricted_manager_sees_both_companies(self):
		both = self._user("Accounts Manager", restrict=False)
		self.assertIn(self.pe_b, self._names("supplier", user=both))
		self.assertEqual(self._names("supplier", user=both, company=self.B), [self.pe_b])

	# ---------- reading changes nothing ----------
	def test_listing_writes_nothing(self):
		tables = (
			"Payment Entry",
			"Journal Entry",
			"GL Posting Log",
			"Card Cash Disbursement",
			"Version",
			"Comment",
		)
		before = {t: frappe.db.sql(f"select count(*), max(modified) from `tab{t}`")[0] for t in tables}
		for kind in mp.KINDS:
			self._list(kind)
		after = {t: frappe.db.sql(f"select count(*), max(modified) from `tab{t}`")[0] for t in tables}
		self.assertEqual(before, after)
