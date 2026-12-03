# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Issue #368 (FR-209): the review side of the operators' equipment requests on Card Mobile.

Desk parity, proven with the endpoints the phone calls: a Card Supervisor, Card Manager or System Manager reviews a
pending request (an Equipment Needs Review of that request, submitted), and a Card Manager or System Manager who
did not prepare it approves it into draft Material Requests; the request becomes Approved or Rejected and the
operator reads that status in his own requests list. Also proven: every role of the matrix, an operator and a
Card User refused, another company's request and an unknown name refused alike, the creator of a review never
approving it, no amount in any answer, and nothing posted. Per-test data, rolled back; no role is widened."""

import json

import frappe
from frappe.tests import IntegrationTestCase

from card import materials
from card import mobile_needs_review as mnr
from card.tests.test_controllers import _ensure_masters
from card.tests.test_mobile_home import money_keys_in

REQUEST = "Equipment Needs Request"
REVIEW = "Equipment Needs Review"
READ_ROLES = ("Card Supervisor", "Card Manager", "System Manager")
REFUSED_ROLES = (("Card Operator",), ("Card User",), ("Accounts User",), ("Accounts Manager",), ())


class TestMobileNeedsReview(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._m = _ensure_masters()

	def setUp(self):
		frappe.set_user("Administrator")
		self.token = frappe.generate_hash(length=6)
		self.company = self._m["company"]
		self.project = self._m["project"]
		leaves = frappe.get_all(
			"Warehouse", filters={"company": self.company, "is_group": 0}, pluck="name", order_by="name"
		)
		if len(leaves) < 2:
			self.skipTest("the test company needs two warehouses")
		self.store = leaves[0]
		frappe.db.set_single_value("Card Settings", "default_store_warehouse", self.store)
		frappe.db.set_single_value("Card Settings", "tool_custody_warehouse", leaves[1])
		self.op_user, self.operator = self._operator("op")
		self.eq = self._equipment(self.operator)
		self.filter = self._item("FILTER")
		self.lamp = self._item("LAMP")
		self.supervisor = self._user("sup", ("Card Supervisor",))
		self.manager = self._user("mgr", ("Card Manager", "Stock User"))
		self.manager2 = self._user("mgr2", ("Card Manager", "Stock User"))

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.form_dict = frappe._dict()
		frappe.db.rollback()

	# ---------- builders ----------
	def _user(self, prefix, roles, company=True):
		email = f"nr-{prefix}-{self.token}-{frappe.generate_hash(length=4)}@example.com"
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": prefix,
				"send_welcome_email": 0,
				"roles": [{"role": r} for r in roles],
			}
		).insert(ignore_permissions=True)
		if company:
			frappe.get_doc(
				{
					"doctype": "User Permission",
					"user": email,
					"allow": "Company",
					"for_value": self.company,
					"apply_to_all_doctypes": 1,
				}
			).insert(ignore_permissions=True)
		frappe.clear_cache(user=email)
		return email

	def _operator(self, prefix):
		user = self._user(prefix, ("Card Operator",), company=False)
		if not frappe.db.exists("Gender", "Male"):
			frappe.get_doc({"doctype": "Gender", "gender": "Male"}).insert(ignore_permissions=True)
		emp = frappe.get_doc(
			{
				"doctype": "Employee",
				"first_name": f"NR {prefix} {self.token}",
				"gender": "Male",
				"date_of_birth": "1990-01-01",
				"date_of_joining": "2020-01-01",
				"company": self.company,
				"status": "Active",
				"user_id": user,
				"create_user_permission": 0,
			}
		).insert(ignore_permissions=True)
		return user, emp.name

	def _equipment(self, operator):
		eq = frappe.get_doc(
			{
				"doctype": "Card Equipment",
				"company": self.company,
				"equipment_name": f"NR-EQ-{frappe.generate_hash(length=6)}",
				"equipment_type": self._m["etype"],
				"ownership": "ملك",
				"daily_hours": 10,
				"operator_on": "الشركة",
				"operator": operator,
			}
		).insert(ignore_permissions=True)
		frappe.get_doc(
			{
				"doctype": "Card Equipment Assignment",
				"equipment": eq.name,
				"project": self.project,
				"from_date": "2026-01-01",
			}
		).insert(ignore_permissions=True)
		return eq.name

	def _item(self, name):
		code = f"NR-{name}-{self.token}"
		frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": code,
				"item_name": code,
				"item_group": "All Item Groups",
				"stock_uom": "Nos",
				"is_stock_item": 1,
				"valuation_rate": 10,
			}
		).insert(ignore_permissions=True)
		return code

	def _ask(self, items=None):
		items = items or [
			{"kind": "Part", "item_code": self.filter, "qty": 4},
			{"kind": "Part", "item_code": self.lamp, "qty": 2},
		]
		items = [{"fit_reason": "no fitment data yet", **item} for item in items]
		frappe.set_user(self.op_user)
		try:
			return materials.submit_needs(self.eq, json.dumps(items))
		finally:
			frappe.set_user("Administrator")

	def _as(self, user, fn, **kwargs):
		frappe.set_user(user)
		try:
			return fn(**kwargs)
		finally:
			frappe.set_user("Administrator")
			frappe.clear_messages()

	def _status(self, request):
		return frappe.db.get_value(REQUEST, request, "review_status")

	def _lines(self, request):
		return [r.name for r in frappe.get_doc(REQUEST, request).items]

	def _review_of(self, request):
		return frappe.db.get_value("Equipment Needs Review Item", {"request": request}, "parent")

	def _foreign_request(self):
		"""A submitted pending request of another company, inserted raw (only the stored company matters)."""
		other = "TEST-NR-CO-" + self.token
		company = frappe.new_doc("Company")
		company.update(
			{
				"company_name": other,
				"abbr": "N" + self.token[:6].upper(),
				"default_currency": frappe.db.get_value("Company", self.company, "default_currency"),
				"country": frappe.db.get_value("Company", self.company, "country"),
			}
		)
		company.name = other
		company.db_insert()
		project = frappe.new_doc("Project")
		project.update({"project_name": "NR-P-" + self.token, "company": other})
		project.name = "NR-P-" + self.token
		project.db_insert()
		request = frappe.new_doc(REQUEST)
		request.update(
			{
				"company": other,
				"project": project.name,
				"equipment": self.eq,
				"operator": self.operator,
				"docstatus": 1,
				"review_status": "Pending",
			}
		)
		request.name = "ENR-NR-" + self.token
		request.db_insert()
		return request.name

	# ---------- gates ----------
	def test_methods_are_explicit(self):
		allowed = frappe.allowed_http_methods_for_whitelisted_func
		self.assertEqual(allowed[mnr.list_requests_to_review], ["GET"])
		self.assertEqual(allowed[mnr.review_request], ["POST"])
		self.assertEqual(allowed[mnr.approve_needs_review], ["POST"])

	def test_roles_outside_the_review_roles_are_refused_every_endpoint(self):
		request = self._ask()
		for n, roles in enumerate(REFUSED_ROLES):
			user = self._user(f"no{n}", roles)
			calls = (
				(mnr.list_requests_to_review, {}),
				(mnr.review_request, {"request": request, "decision": "approve"}),
				(mnr.approve_needs_review, {"review": "ENV-00001"}),
			)
			for fn, kwargs in calls:
				with self.subTest(roles=roles, fn=fn.__name__), self.assertRaises(frappe.PermissionError):
					self._as(user, fn, **kwargs)
		self.assertEqual(self._status(request), "Pending")
		self.assertFalse(self._review_of(request))
		with self.assertRaises(frappe.PermissionError):
			self._as("Guest", mnr.list_requests_to_review)

	def test_the_operator_still_reads_only_his_own_requests_and_cannot_review(self):
		request = self._ask()
		with self.assertRaises(frappe.PermissionError):
			self._as(self.op_user, mnr.review_request, request=request, decision="approve")
		self.assertEqual(self._status(request), "Pending")

	# ---------- the list ----------
	def test_every_review_role_lists_pending_requests_with_lines_and_actions(self):
		request = self._ask()
		for role in READ_ROLES:
			user = self._user("l" + role[-3:].strip(), (role,))
			with self.subTest(role=role):
				answer = self._as(user, mnr.list_requests_to_review)
				row = next(r for r in answer["rows"] if r.name == request)
				self.assertFalse(answer["truncated"])
				self.assertEqual([i.qty for i in row["items"]], [4, 2])
				self.assertEqual(
					(row.operator, row.project, row.review_status), (self.operator, self.project, "Pending")
				)
				self.assertEqual(row.actions, ["review"])
				self.assertFalse(money_keys_in(answer))

	def test_the_list_hides_other_companies_and_closed_requests(self):
		request = self._ask()
		foreign = self._foreign_request()
		done = self._ask()
		frappe.db.set_value(REQUEST, done, "review_status", "Approved")
		names = [r.name for r in self._as(self.supervisor, mnr.list_requests_to_review)["rows"]]
		self.assertIn(request, names)
		self.assertNotIn(foreign, names)
		self.assertNotIn(done, names)

	# ---------- step 1: review ----------
	def test_a_supervisor_accepts_a_request_into_a_submitted_review(self):
		request = self._ask()
		answer = self._as(
			self.supervisor, mnr.review_request, request=request, decision="approve", note="  ok  "
		)
		self.assertEqual((answer["accepted"], answer["rejected"]), (2, 0))
		review = frappe.get_doc(REVIEW, answer["review"])
		self.assertEqual((review.docstatus, review.approval_status, review.notes), (1, "Pending", "ok"))
		self.assertEqual((review.supervisor, review.submitted_by), (self.supervisor, self.supervisor))
		self.assertEqual(sorted(r.approved_qty for r in review.items), [2, 4])
		self.assertEqual(self._status(request), "In review")
		# no Material Request yet: that is the approval
		self.assertEqual(frappe.db.count("Material Request Item", {"project": self.project}), 0)

	def test_a_manager_and_a_system_manager_review_too(self):
		for role in ("Card Manager", "System Manager"):
			with self.subTest(role=role):
				request = self._ask()
				user = self._user("r" + role[-3:].strip(), (role,))
				self._as(user, mnr.review_request, request=request, decision="approve")
				self.assertEqual(self._status(request), "In review")

	def test_rejected_lines_get_quantity_zero_and_a_full_rejection_needs_a_note(self):
		request = self._ask()
		first = self._lines(request)[0]
		answer = self._as(
			self.supervisor, mnr.review_request, request=request, decision="approve", rejected_lines=[first]
		)
		self.assertEqual((answer["accepted"], answer["rejected"]), (1, 1))
		other = self._ask()
		with self.assertRaises(frappe.ValidationError):
			self._as(self.supervisor, mnr.review_request, request=other, decision="reject")
		with self.assertRaises(frappe.ValidationError):
			self._as(self.supervisor, mnr.review_request, request=other, decision="reject", note="  ")
		self.assertEqual(self._status(other), "Pending")
		answer = self._as(
			self.supervisor, mnr.review_request, request=other, decision="reject", note="Not needed"
		)
		self.assertEqual((answer["accepted"], answer["rejected"]), (0, 2))

	def test_bad_decisions_and_lines_are_refused(self):
		request = self._ask()
		other = self._ask()
		for kwargs in (
			{"decision": "maybe"},
			{"decision": "approve", "rejected_lines": ["NOT-A-LINE"]},
			{"decision": "approve", "rejected_lines": self._lines(other)[:1]},
			{"decision": "approve", "rejected_lines": '{"a": 1}'},
		):
			with self.subTest(kwargs=kwargs), self.assertRaises(frappe.ValidationError):
				self._as(self.supervisor, mnr.review_request, request=request, **kwargs)
		self.assertEqual(self._status(request), "Pending")
		self.assertFalse(self._review_of(request))

	def test_a_request_is_reviewed_once(self):
		request = self._ask()
		self._as(self.supervisor, mnr.review_request, request=request, decision="approve")
		with self.assertRaises(frappe.ValidationError):
			self._as(self.manager, mnr.review_request, request=request, decision="approve")
		self.assertEqual(frappe.db.count("Equipment Needs Review Item", {"request": request}), 2)

	def test_another_company_and_unknown_requests_are_refused_alike(self):
		foreign = self._foreign_request()
		for user in (self.supervisor, self.manager):
			for name in (foreign, "ENR-NO-SUCH"):
				with self.subTest(user=user, name=name), self.assertRaises(frappe.PermissionError):
					self._as(user, mnr.review_request, request=name, decision="approve")
		self.assertFalse(self._review_of(foreign))

	def test_a_project_user_permission_limits_the_reviewer(self):
		request = self._ask()
		limited = self._user("plim", ("Card Supervisor",))
		other = frappe.get_doc(
			{"doctype": "Project", "project_name": "NR-OTHER-" + self.token, "company": self.company}
		).insert(ignore_permissions=True)
		frappe.get_doc(
			{"doctype": "User Permission", "user": limited, "allow": "Project", "for_value": other.name}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=limited)
		self.assertNotIn(request, [r.name for r in self._as(limited, mnr.list_requests_to_review)["rows"]])
		with self.assertRaises(frappe.PermissionError):
			self._as(limited, mnr.review_request, request=request, decision="approve")

	# ---------- step 2: approval ----------
	def _reviewed(self, reviewer=None, **kwargs):
		request = self._ask(kwargs.pop("items", None))
		answer = self._as(
			reviewer or self.supervisor, mnr.review_request, request=request, decision="approve", **kwargs
		)
		return request, answer["review"]

	def test_the_list_offers_approve_to_another_manager_only(self):
		request, review = self._reviewed(self.manager)
		for user, expected in ((self.manager, []), (self.manager2, ["approve"]), (self.supervisor, [])):
			with self.subTest(user=user):
				rows = self._as(user, mnr.list_requests_to_review)["rows"]
				row = next(r for r in rows if r.name == request)
				self.assertEqual(row.actions, expected)
				self.assertEqual(row.review["name"], review)

	def test_another_manager_approves_into_draft_material_requests(self):
		request, review = self._reviewed(self.supervisor)
		answer = self._as(self.manager, mnr.approve_needs_review, review=review)
		self.assertEqual(len(answer["material_requests"]), 1)
		self.assertEqual(
			frappe.db.get_value("Material Request", answer["material_requests"][0], "docstatus"), 0
		)
		self.assertEqual(self._status(request), "Approved")
		self.assertEqual(
			frappe.db.get_value(REVIEW, review, ["approval_status", "approved_by"]),
			("Approved", self.manager),
		)

	def test_a_fully_rejected_request_becomes_rejected_with_no_material_request(self):
		request = self._ask()
		review = self._as(
			self.supervisor, mnr.review_request, request=request, decision="reject", note="Duplicate"
		)["review"]
		answer = self._as(self.manager, mnr.approve_needs_review, review=review)
		self.assertEqual(answer["material_requests"], [])
		self.assertEqual(self._status(request), "Rejected")

	def test_the_operator_sees_the_outcome_in_his_requests(self):
		request, review = self._reviewed(self.supervisor)
		seen = lambda: {  # noqa: E731
			r.name: r.review_status for r in self._as(self.op_user, materials.get_portal_context)["requests"]
		}
		self.assertEqual(seen()[request], "In review")
		self._as(self.manager, mnr.approve_needs_review, review=review)
		self.assertEqual(seen()[request], "Approved")

	def test_the_preparer_never_approves(self):
		for role in ("Card Manager", "System Manager"):
			with self.subTest(role=role):
				user = self._user("p" + role[-3:].strip(), (role, "Stock User"))
				_request, review = self._reviewed(user)
				with self.assertRaises(frappe.PermissionError):
					self._as(user, mnr.approve_needs_review, review=review)
				self.assertEqual(frappe.db.get_value(REVIEW, review, "approval_status"), "Pending")

	def test_a_supervisor_cannot_approve(self):
		_request, review = self._reviewed(self.supervisor)
		other = self._user("sup2", ("Card Supervisor", "Stock User"))
		with self.assertRaises(frappe.PermissionError):
			self._as(other, mnr.approve_needs_review, review=review)

	def test_approval_needs_the_material_request_right_like_desk(self):
		_request, review = self._reviewed(self.supervisor)
		bare = self._user("nomr", ("Card Manager",))
		with self.assertRaises(frappe.PermissionError):
			self._as(bare, mnr.approve_needs_review, review=review)
		self.assertEqual(frappe.db.get_value(REVIEW, review, "approval_status"), "Pending")

	def test_a_line_without_an_item_is_refused_like_desk_and_nothing_is_made(self):
		request, review = self._reviewed(items=[{"kind": "Part", "description": "unknown lamp", "qty": 1}])
		with self.assertRaises(frappe.ValidationError):
			self._as(self.manager, mnr.approve_needs_review, review=review)
		self.assertEqual(self._status(request), "In review")
		self.assertEqual(frappe.db.count("Material Request Item", {"project": self.project}), 0)

	def test_approval_of_another_company_review_or_unknown_name_is_refused_alike(self):
		_request, review = self._reviewed(self.supervisor)
		frappe.db.set_value(REVIEW, review, "company", "No Such Company", update_modified=False)
		for name in (review, "ENV-NO-SUCH"):
			with self.subTest(name=name), self.assertRaises(frappe.PermissionError):
				self._as(self.manager, mnr.approve_needs_review, review=name)

	# ---------- review findings (PR 406) ----------
	def _desk_review(self, *, keep=None):
		"""A review made the Desk way (Get requests pulls every pending request of the project), submitted by
		Administrator, so that a Card Manager may approve it. ``keep``: line names to keep, the rest is dropped."""
		review = frappe.get_doc({"doctype": REVIEW, "project": self.project}).insert()
		materials.pull_requests(review.name)
		review = frappe.get_doc(REVIEW, review.name)
		if keep is not None:
			review.items = [row for row in review.items if row.request_item in keep]
			review.save()
		return review

	def test_a_desk_review_of_several_requests_is_not_approved_from_one_request(self):
		first, second = self._ask(), self._ask()
		review = self._desk_review()
		review.submit()
		for user in (self.manager,):
			rows = {r.name: r for r in self._as(user, mnr.list_requests_to_review)["rows"]}
			for name in (first, second):
				self.assertEqual(rows[name].actions, [], name)
				self.assertTrue(rows[name].review["shared"])
				self.assertEqual(rows[name].review["lines"], [])
		with self.assertRaises(frappe.ValidationError):
			self._as(self.manager, mnr.approve_needs_review, review=review.name)
		self.assertEqual(frappe.db.get_value(REVIEW, review.name, "approval_status"), "Pending")
		self.assertEqual((self._status(first), self._status(second)), ("In review", "In review"))
		self.assertEqual(frappe.db.count("Material Request Item", {"project": self.project}), 0)

	def test_a_request_split_over_two_reviews_offers_no_phone_action(self):
		request = self._ask()
		first_line, second_line = self._lines(request)
		submitted = self._desk_review(keep={first_line})
		# the request is still Pending, so a second review takes the line the first one dropped
		self._desk_review(keep={second_line})
		submitted.submit()
		row = next(
			r for r in self._as(self.manager, mnr.list_requests_to_review)["rows"] if r.name == request
		)
		self.assertEqual(row.actions, [])
		self.assertTrue(row.review["shared"])
		with self.assertRaises(frappe.ValidationError):
			self._as(self.manager, mnr.approve_needs_review, review=submitted.name)

	def test_the_approver_sees_the_approved_quantities_of_the_review(self):
		request, _review = self._reviewed(self.supervisor)
		row = next(
			r for r in self._as(self.manager, mnr.list_requests_to_review)["rows"] if r.name == request
		)
		self.assertFalse(row.review["shared"])
		self.assertEqual(sorted(line["approved_qty"] for line in row.review["lines"]), [2, 4])
		self.assertEqual({line["route"] for line in row.review["lines"]}, {"From store"})

	def test_every_line_rejected_through_approve_needs_the_note_too(self):
		request = self._ask()
		every = self._lines(request)
		with self.assertRaises(frappe.ValidationError):
			self._as(
				self.supervisor, mnr.review_request, request=request, decision="approve", rejected_lines=every
			)
		self.assertEqual(self._status(request), "Pending")
		answer = self._as(
			self.supervisor,
			mnr.review_request,
			request=request,
			decision="approve",
			rejected_lines=json.dumps(every),
			note="Not needed",
		)
		self.assertEqual((answer["accepted"], answer["rejected"]), (0, 2))

	def test_a_malformed_line_list_is_a_validation_error(self):
		request = self._ask()
		with self.assertRaises(frappe.ValidationError):
			self._as(
				self.supervisor, mnr.review_request, request=request, decision="approve", rejected_lines="abc"
			)

	def test_an_employee_user_permission_hides_the_request_as_in_desk(self):
		request = self._ask()
		_user, other_employee = self._operator("elsewhere")
		limited = self._user("emp", ("Card Supervisor",))
		frappe.get_doc(
			{"doctype": "User Permission", "user": limited, "allow": "Employee", "for_value": other_employee}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=limited)
		self.assertNotIn(request, [r.name for r in self._as(limited, mnr.list_requests_to_review)["rows"]])
		with self.assertRaises(frappe.PermissionError):
			self._as(limited, mnr.review_request, request=request, decision="approve")
		self.assertEqual(self._status(request), "Pending")
