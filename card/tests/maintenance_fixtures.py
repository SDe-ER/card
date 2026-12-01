# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Shared fixtures of the maintenance report tests (issue #362). Everything is created per test and rolled back.
Company B and its records are inserted raw (only the stored company matters to a permission check)."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import cint

from card.card.doctype.card_maintenance_report.card_maintenance_report import ASSET_FIELD, DOCTYPE
from card.tests.test_controllers import _ensure_masters


class MaintenanceBase(IntegrationTestCase):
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
			"TEST-MNT-CO-" + self.token,
			company_name="TEST-MNT-CO-" + self.token,
			abbr="M" + self.token[:6].upper(),
			default_currency=frappe.db.get_value("Company", self.A, "default_currency"),
			country=frappe.db.get_value("Company", self.A, "country"),
		)
		self.eq = self._equipment("OWN")  # operated by self.operator
		self.eq2 = self._equipment("OTHER")  # operated by self.operator2
		self.eq_b = self._raw("Card Equipment", "TEST-MNT-EQB-" + self.token, company=self.B, status="نشطة")
		self.operator = self._user("op", ("Card Operator",), employee=True, operates=self.eq)
		self.operator2 = self._user("op2", ("Card Operator",), employee=True, operates=self.eq2)
		self.supervisor = self._user("sup", ("Card Supervisor",))
		self.manager = self._user("mgr", ("Card Manager",))
		self.card_user = self._user("cu", ("Card User",))

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.form_dict = frappe._dict()
		frappe.db.rollback()

	# ---------- builders ----------
	def _raw(self, doctype, name, **values):
		doc = frappe.new_doc(doctype)
		doc.update(values)
		doc.name = name
		doc.db_insert()
		return name

	def _equipment(self, label):
		eq = frappe.new_doc("Card Equipment")
		eq.update(
			{
				"company": self.A,
				"equipment_type": self._m["etype"],
				"equipment_name": f"MNT-{label}-{self.token}",
				"ownership": "ملك",
				"rate_type": "باليوم",
				"rate": 750,
				"daily_hours": 10,
			}
		)
		eq.insert(ignore_permissions=True)
		return eq.name

	def _employee(self, user):
		if not frappe.db.exists("Gender", "Male"):
			frappe.get_doc({"doctype": "Gender", "gender": "Male"}).insert(ignore_permissions=True)
		return frappe.get_doc(
			{
				"doctype": "Employee",
				"first_name": f"Mnt {frappe.generate_hash(length=5)}",
				"gender": "Male",
				"date_of_birth": "1990-01-01",
				"date_of_joining": "2020-01-01",
				"company": self.A,
				"status": "Active",
				"user_id": user,
			}
		).insert(ignore_permissions=True)

	def _user(self, prefix, roles, scope=True, employee=False, operates=None):
		email = f"mnt-{prefix}-{frappe.generate_hash(length=6)}@example.com"
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": prefix,
				"send_welcome_email": 0,
				"roles": [{"role": r} for r in roles],
			}
		).insert(ignore_permissions=True)
		if scope:
			frappe.get_doc(
				{
					"doctype": "User Permission",
					"user": email,
					"allow": "Company",
					"for_value": self.A,
					"apply_to_all_doctypes": 1,
				}
			).insert(ignore_permissions=True)
		if employee:
			worker = self._employee(email)
			if operates:
				frappe.db.set_value("Card Equipment", operates, "operator", worker.name)
		frappe.clear_cache(user=email)
		return email

	def _as(self, user, fn, *args, **kwargs):
		frappe.set_user(user)
		try:
			return fn(*args, **kwargs)
		finally:
			frappe.set_user("Administrator")
			frappe.clear_messages()

	def _report(self, user=None, equipment=None, **values):
		"""A report created through the controller as ``user`` (default: the operator of self.eq)."""

		def make():
			doc = frappe.get_doc(
				{
					"doctype": DOCTYPE,
					"equipment": equipment or self.eq,
					"maintenance_type": "Corrective",
					"description": "Hydraulic leak",
					**values,
				}
			)
			doc.insert()
			return doc

		return self._as(user or self.operator, make)

	def _save(self, user, name, **changes):
		def go():
			doc = frappe.get_doc(DOCTYPE, name)
			doc.update(changes)
			doc.save()
			return doc

		return self._as(user, go)

	def _raw_report(self, company, equipment, **values):
		name = f"CMR-RAW-{frappe.generate_hash(length=8)}"
		return self._raw(
			DOCTYPE,
			name,
			company=company,
			equipment=equipment,
			maintenance_type=values.pop("maintenance_type", "Corrective"),
			status=values.pop("status", "Reported"),
			description=values.pop("description", "raw"),
			**values,
		)

	def _asset(self, equipment, name):
		frappe.db.set_value("Card Equipment", equipment, ASSET_FIELD, name, update_modified=False)
		return name

	def _asset_repair(self, company, asset):
		return self._raw(
			"Asset Repair",
			f"ACC-ASR-RAW-{frappe.generate_hash(length=8)}",
			company=company,
			asset=asset,
			docstatus=0,
		)

	def _card_day(self, equipment, day, hours, docstatus=1):
		"""A monthly card of one day (raw rows: only the submitted day hours matter to the next-service read)."""
		name = f"EOMC-MNT-{frappe.generate_hash(length=8)}"
		self._raw(
			"Card Monthly Card",
			name,
			company=self.A,
			equipment=equipment,
			project=self._m["project"],
			docstatus=docstatus,
		)
		self._raw(
			"Card Monthly Card Day",
			f"{name}-1",
			parent=name,
			parenttype="Card Monthly Card",
			parentfield="days",
			idx=1,
			operation_date=day,
			working_hours=hours,
		)
		return name

	def _reading(self, equipment, hours, when, **values):
		doc = frappe.get_doc(
			{
				"doctype": "Equipment Meter Reading",
				"equipment": equipment,
				"reading_datetime": when,
				"engine_hours": hours,
				**values,
			}
		)
		doc.insert()
		doc.submit()
		return doc

	def _service(self, equipment, interval=300, meter=1000, date="2026-01-01"):
		frappe.db.set_value(
			"Card Equipment",
			equipment,
			{"service_interval_hours": interval, "last_service_meter": meter, "last_service_date": date},
			update_modified=False,
		)

	def _count(self, doctype):
		return cint(frappe.db.count(doctype))
