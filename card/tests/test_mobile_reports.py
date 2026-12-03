# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Issue #369 (FR-213): the Card reports in Card Mobile.

The phone must show what Desk shows: the picker lists exactly the reports the user may run on Desk (per role), the rows
of the endpoint equal the rows of the standard report run for the same filters, a user without the money level gets
the reduced columns Desk gives him, a company outside the user's permissions is refused, and every read endpoint
answers GET only. A second group of tests keeps the filter specs of ``card.mobile_report_specs`` equal to the Desk
JavaScript of each report. Fake data only; every record is rolled back."""

import importlib
import inspect
import json
import os
import re
from unittest.mock import patch

import frappe
from frappe.desk.query_report import get_report_doc, run
from frappe.tests import IntegrationTestCase
from frappe.utils import date_diff, nowdate

from card import mobile_report_specs as specs
from card import mobile_reports as mr
from card.report_access import role_reads_money
from card.tests.test_analytics_reports import _AnalyticsBase

ROLES = (
	"Card Operator",
	"Card User",
	"Card Supervisor",
	"Card Manager",
	"Accounts User",
	"Accounts Manager",
	"System Manager",
)
PLAIN = ("Card Operator", "Accounts User")  # no Card report role at all
PERIOD = {"from_date": "2026-09-01", "to_date": "2026-12-31"}


def _plain(value):
	return json.loads(json.dumps(value, default=str))


def _js_filters(name):
	"""``[(fieldname, type, reqd, label, link options, select values)]`` read from the report's Desk JavaScript."""
	scrub = frappe.scrub(name)
	path = frappe.get_app_path("card", "card", "report", scrub, scrub + ".js")
	with open(path, encoding="utf-8") as handle:
		source = handle.read()
	start = source.index("frappe.query_reports[")
	begin = source.index("[", source.index("filters:", start))
	depth, end = 0, begin
	for end in range(begin, len(source)):
		if source[end] == "[":
			depth += 1
		elif source[end] == "]":
			depth -= 1
			if depth == 0:
				break
	block = source[begin : end + 1]
	objects, depth, first = [], 0, 0
	for index, char in enumerate(block):
		if char == "{":
			if depth == 0:
				first = index
			depth += 1
		elif char == "}":
			depth -= 1
			if depth == 0:
				objects.append(block[first : index + 1])
	out = []
	for text in objects:
		fieldtype = re.search(r'fieldtype:\s*"([\w ]+)"', text).group(1)
		if fieldtype == "Autocomplete":
			fieldtype = (
				specs.COMPANY
				if "card_company_options" in text
				else specs.PROJECT
				if "card_project_options" in text
				else "Autocomplete"
			)
		label = re.search(r'label:\s*__\("([^"]*)"\)', text)
		link = re.search(r'options:\s*"([^"\\]+)"', text) if fieldtype == specs.LINK else None
		values = None
		if fieldtype == specs.SELECT:
			array = re.search(r"options:\s*(\[.*?\n?\s*\]|\[[^\]]*\])", text, re.S)
			literal = re.search(r'options:\s*"([^"]*)"', text)
			if array:
				body = array.group(1)
				values = re.findall(r'value:\s*"([^"]*)"', body) or re.findall(r'"([^"]*)"', body)
			elif literal:
				values = literal.group(1).split("\\n")
		out.append(
			(
				re.search(r'fieldname:\s*"(\w+)"', text).group(1),
				fieldtype,
				1 if re.search(r"reqd:\s*1", text) else 0,
				label.group(1) if label else None,
				link.group(1) if link else None,
				values,
			)
		)
	return out


class TestFilterSpecsFollowDesk(IntegrationTestCase):
	def test_every_spec_matches_the_desk_javascript(self):
		for name, spec in specs.SPECS.items():
			with self.subTest(report=name):
				js = _js_filters(name)
				self.assertEqual(
					[(f["fieldname"], f["fieldtype"], f["reqd"]) for f in spec],
					[(row[0], row[1], row[2]) for row in js],
				)
				for field, row in zip(spec, js, strict=True):
					self.assertEqual(field["label"], row[3], field["fieldname"])
					if field["fieldtype"] == specs.LINK:
						self.assertEqual(field["options"], row[4], field["fieldname"])
					if field["fieldtype"] == specs.SELECT and row[5] is not None:
						self.assertEqual([v for v, _label in field["options"]], row[5], field["fieldname"])

	def test_only_supported_types_are_used(self):
		for name, spec in specs.SPECS.items():
			for field in spec:
				self.assertIn(field["fieldtype"], specs.SUPPORTED_TYPES, f"{name}.{field['fieldname']}")

	def test_every_card_report_is_offered_or_explained(self):
		existing = set(
			frappe.get_all("Report", filters={"module": "Card", "is_standard": "Yes"}, pluck="name")
		)
		offered, served, left = set(specs.SPECS), set(specs.SERVED_BY_STATEMENTS), set(specs.NOT_OFFERED)
		self.assertFalse(offered & served | offered & left | served & left)
		self.assertEqual(existing - offered - served - left, set(), "classify the new report")
		self.assertEqual((offered | served | left) - existing, set(), "a spec names a report that is gone")

	def test_left_out_reports_really_have_an_unsupported_filter(self):
		for name, kind in (
			("Diesel Invoice Reconciliation", "MultiSelectList"),
			("Card Settlement Status", "Dynamic Link"),
		):
			scrub = frappe.scrub(name)
			with open(
				frappe.get_app_path("card", "card", "report", scrub, scrub + ".js"), encoding="utf-8"
			) as h:
				self.assertIn(f'fieldtype: "{kind}"', h.read())

	def test_company_doctypes_name_what_each_report_scopes_by(self):
		with_company = {
			n for n, spec in specs.SPECS.items() if any(f["fieldtype"] == specs.COMPANY for f in spec)
		}
		self.assertEqual(set(specs.COMPANY_DOCTYPES), with_company)
		for name, doctypes in specs.COMPANY_DOCTYPES.items():
			scrub = frappe.scrub(name)
			module = importlib.import_module(f"card.card.report.{scrub}.{scrub}")
			source = inspect.getsource(module)
			known = set()
			for value in vars(module).values():
				if isinstance(value, str):
					known.add(value)
				elif isinstance(value, tuple):
					known.update(v for v in value if isinstance(v, str))
			for doctype in doctypes:
				with self.subTest(report=name, doctype=doctype):
					default = doctype == "Card Monthly Card" and "resolve_company(filters)" in source
					self.assertTrue(doctype in known or doctype in source or default)

	def test_every_report_directory_is_classified(self):
		root = frappe.get_app_path("card", "card", "report")
		known = {frappe.scrub(n) for n in (*specs.SPECS, *specs.SERVED_BY_STATEMENTS, *specs.NOT_OFFERED)}
		folders = {d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)) and d != "__pycache__"}
		self.assertEqual(folders, known)


class TestMobileReports(_AnalyticsBase):
	def setUp(self):
		super().setUp()
		self.equipment = self._sub_rental()
		self.card = self._card(self.equipment, [8, 8], submit=True)
		self.fill = self._direct_fill(self.equipment.name, litres=50, price=2)

	def tearDown(self):
		frappe.local.response.pop("filecontent", None)
		super().tearDown()

	# ---------- helpers ----------
	def _as(self, user, fn, *args, **kwargs):
		frappe.set_user(user)
		try:
			return fn(*args, **kwargs)
		finally:
			frappe.set_user("Administrator")
			frappe.clear_messages()

	def _desk(self, name, filters):
		"""The report as Desk runs it (the call of the report view)."""
		link_filters = mr._link_filters(mr.SPECS[name])
		return run(
			name, filters=frappe.as_json(filters), ignore_prepared_report=True, js_filters=link_filters
		)

	def _desk_rows(self, desk):
		rows = list(desk["result"])
		if desk.get("add_total_row") and rows:
			rows.pop()
		return rows

	def _first_batch(self):
		period = {"company": self.company, **PERIOD}
		return {
			"Equipment Diesel Consumption": dict(period),
			"Operating Cost by Project": dict(period),
			"Transport Cost by Project": dict(period),
			"Equipment Meter Reconciliation": {"company": self.company, "show": "All"},
			"Equipment Downtime": {**period, "include_drafts": 1},
			"Unbilled Card Work": dict(period),
		}

	def _both(self, user, name, filters):
		def go():
			if not mr._may_run(name):
				return None
			try:
				desk = self._desk(name, filters)
			except frappe.PermissionError:
				# the report itself refuses this user (a right on another DocType): the phone refuses him too
				with self.assertRaises(frappe.PermissionError):
					mr.get_report(name, json.dumps(filters))
				return None
			return desk, mr.get_report(name, json.dumps(filters))

		return self._as(user, go)

	# ---------- methods ----------
	def test_methods_are_get_only(self):
		for fn in (mr.list_reports, mr.get_report, mr.search_filter_values):
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["GET"], fn.__name__)
		# the export builds a file from a body of filters: it is a POST
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[mr.export_report], ["POST"])

	# ---------- the picker equals the Desk-runnable reports, per role ----------
	def test_picker_lists_exactly_the_desk_runnable_reports_per_role(self):
		candidates = [n for n in specs.SPECS if frappe.db.exists("Report", {"name": n, "module": "Card"})]
		listed = {}
		for role in ROLES:
			user = self._user([role])

			def go():
				expected = []
				for name in candidates:
					try:
						get_report_doc(name)
						expected.append(name)
					except (frappe.PermissionError, frappe.ValidationError, frappe.DoesNotExistError):
						pass
				try:
					answer = mr.list_reports()
				except frappe.PermissionError:
					answer = {"reports": []}
				return expected, answer["reports"], mr.reports_available()

			expected, reports, available = self._as(user, go)
			with self.subTest(role=role):
				self.assertEqual([r["name"] for r in reports], expected)
				self.assertEqual(available, bool(expected))
				for report in reports:
					ref = frappe.db.get_value("Report", report["name"], "ref_doctype")
					self.assertEqual(report["ref_doctype"], ref)
			listed[role] = expected
		for role in PLAIN:
			self.assertEqual(listed[role], [], role)
		for role in ("Card Manager", "Accounts Manager", "System Manager"):
			self.assertIn("Equipment Diesel Consumption", listed[role], role)

	def test_picker_filters_follow_the_specs_and_resolve_defaults(self):
		answer = mr.list_reports()
		by_name = {r["name"]: r for r in answer["reports"]}
		unbilled = {f["fieldname"]: f for f in by_name["Unbilled Card Work"]["filters"]}
		self.assertEqual(unbilled["side"]["default"], "All")
		self.assertEqual([o["value"] for o in unbilled["side"]["options"]], ["All", "Supplier", "Customer"])
		self.assertRegex(unbilled["from_date"]["default"], r"^\d{4}-01-01$")
		self.assertEqual(unbilled["include_drafts"]["fieldtype"], "Check")
		self.assertIn(self.company, answer["companies"])

	def test_picker_says_who_may_export_like_desk(self):
		manager = self._user(["Card Manager"])
		card_user = self._user(["Card User"])
		for user, expected in ((manager, True), (card_user, False)):
			reports = self._as(user, mr.list_reports)["reports"]
			report = next(r for r in reports if r["name"] == "Equipment Diesel Consumption")
			self.assertEqual(report["can_export"], expected, user)

	def test_a_report_the_user_may_not_run_is_refused(self):
		operator = self._user(["Card Operator"])
		with self.assertRaises(frappe.PermissionError):
			self._as(operator, mr.get_report, "Equipment Diesel Consumption", "{}")
		with self.assertRaises(frappe.PermissionError):
			self._as(operator, mr.list_reports)
		with self.assertRaises(frappe.PermissionError):
			mr.get_report("Equipment Customer Statement", "{}")  # not a screen of this endpoint
		with self.assertRaises(frappe.PermissionError):
			mr.get_report("No Such Report", "{}")

	# ---------- parity with Desk ----------
	def test_rows_equal_the_desk_report_rows_for_the_first_batch(self):
		accountant = self._user(["Accounts Manager", "Card Manager"])
		ran = set()
		for name, filters in self._first_batch().items():
			for user in ("Administrator", accountant):
				pair = self._both(user, name, filters)
				if pair is None:
					continue
				desk, phone = pair
				ran.add(name)
				with self.subTest(report=name, user=user):
					self.assertEqual(_plain(phone["rows"]), _plain(self._desk_rows(desk)))
					self.assertEqual(
						[(c["fieldname"], c["fieldtype"]) for c in phone["columns"]],
						[(c["fieldname"], c.get("fieldtype") or "Data") for c in desk["columns"]],
					)
					self.assertEqual(phone["total"], len(self._desk_rows(desk)))
					self.assertEqual(
						phone["total_row"] is not None, bool(desk.get("add_total_row") and desk["result"])
					)
					self.assertEqual(phone["report"], name)
		self.assertEqual(ran, set(self._first_batch()))

	def test_unbilled_work_rows_carry_the_submitted_card(self):
		phone = mr.get_report("Unbilled Card Work", json.dumps(self._first_batch()["Unbilled Card Work"]))
		self.assertIn(self.card.name, [r.get("card") for r in phone["rows"]])
		self.assertTrue(phone["total_row"])

	def test_the_other_card_reports_run_with_their_default_filters(self):
		ran = 0
		for name, spec in specs.SPECS.items():
			if name in self._first_batch():
				continue
			filters = {}
			for field in spec:
				value = mr._default(field["default"], self.company)
				if value not in (None, ""):
					filters[field["fieldname"]] = value
			pair = self._both("Administrator", name, filters)
			with self.subTest(report=name):
				self.assertIsNotNone(pair)
				desk, phone = pair
				self.assertEqual(_plain(phone["rows"]), _plain(self._desk_rows(desk)))
				ran += 1
		self.assertEqual(ran, len(specs.SPECS) - len(self._first_batch()))

	# ---------- money level ----------
	def test_a_user_without_the_money_level_gets_the_reduced_columns_of_desk(self):
		period = {"company": self.company, **PERIOD}
		months = {
			"company": self.company,
			"from_month": "09",
			"from_year": 2026,
			"to_month": "09",
			"to_year": 2026,
		}
		for name, module, filters in (
			("Unbilled Card Work", "unbilled_card_work", period),
			("Equipment Partial Margin", "equipment_partial_margin", period),
			("Equipment Customers Summary", "equipment_customers_summary", months),
		):
			target = f"card.card.report.{module}.{module}.role_reads_money"
			with self.subTest(report=name):
				full = mr.get_report(name, json.dumps(filters))
				with patch(target, return_value=False):
					desk = self._desk(name, filters)
					phone = mr.get_report(name, json.dumps(filters))
				self.assertEqual(
					[c["fieldname"] for c in phone["columns"]], [c["fieldname"] for c in desk["columns"]]
				)
				self.assertEqual(_plain(phone["rows"]), _plain(self._desk_rows(desk)))
				self.assertEqual(_plain(phone["summary"]), _plain(desk.get("report_summary") or []))
				if name == "Unbilled Card Work":
					self.assertIn("amount", [c["fieldname"] for c in full["columns"]])
					self.assertNotIn("amount", [c["fieldname"] for c in phone["columns"]])
					self.assertTrue(all("amount" not in row for row in phone["rows"]))
					self.assertEqual(phone["summary"], [])

	# ---------- company isolation ----------
	def test_a_company_the_user_may_not_see_is_refused(self):
		other = self._other_company()
		user = self._user(["Accounts Manager", "Card Manager"], restrict_to=self.company)
		tested = 0
		for name, filters in self._first_batch().items():

			def go(name=name, filters=filters):
				if not mr._may_run(name):
					return False
				try:
					mr.get_report(name, json.dumps(filters))
				except frappe.PermissionError:
					return False  # this user lacks a right of the report itself: nothing to prove here
				with self.assertRaises(frappe.PermissionError):
					mr.get_report(name, json.dumps({**filters, "company": other}))
				return True

			with self.subTest(report=name):
				tested += 1 if self._as(user, go) else 0
		self.assertGreaterEqual(tested, 3)

	def test_the_company_list_and_the_search_stay_inside_the_user_permissions(self):
		other = self._other_company()
		user = self._user(["Card Manager"], restrict_to=self.company)
		answer = self._as(user, mr.list_reports)
		self.assertEqual(answer["companies"], [self.company])
		self.assertNotIn(other, answer["companies"])
		found = self._as(user, mr.search_filter_values, "Equipment Diesel Consumption", "company", other)
		self.assertEqual(found["rows"], [])
		blank = self._as(
			user, mr.search_filter_values, "Equipment Diesel Consumption", "equipment", "", other
		)
		self.assertEqual(blank, {"rows": [], "more": False})

	# ---------- filter values ----------
	def test_filter_search_offers_the_desk_values(self):
		name = "Equipment Diesel Consumption"
		companies = mr.search_filter_values(name, "company", self.company[:6])
		self.assertIn(self.company, [r["value"] for r in companies["rows"]])
		projects = mr.search_filter_values(name, "project", self.project, self.company)
		self.assertIn(self.project, [r["value"] for r in projects["rows"]])
		machines = mr.search_filter_values(name, "equipment", self.equipment.name, self.company)
		self.assertIn(self.equipment.name, [r["value"] for r in machines["rows"]])
		with self.assertRaises(frappe.PermissionError):
			mr.search_filter_values(name, "from_date", "", self.company)
		with self.assertRaises(frappe.PermissionError):
			mr.search_filter_values(name, "no_such_field", "", self.company)

	# ---------- filter validation ----------
	def test_bad_filters_are_refused_before_the_report_runs(self):
		name = "Unbilled Card Work"
		for bad in (
			{"nope": 1},
			{"company": ["a"]},
			{"company": {"a": 1}},
			{"from_date": "01/09/2026"},
			{"from_date": "2026-13-45"},
			{"side": "Nobody"},
			{"include_drafts": 5},
			[1, 2],
			"[1]",
		):
			with self.subTest(bad=bad), patch.object(mr, "run") as fake:
				with self.assertRaises(frappe.ValidationError):
					mr.get_report(name, json.dumps(bad))
				fake.assert_not_called()
		with self.assertRaises(frappe.ValidationError):
			mr.get_report("Equipment Meter Reconciliation", json.dumps({"tolerance_pct": "abc"}))
		with self.assertRaises(frappe.ValidationError):
			mr.get_report("Equipment Diesel Analysis", json.dumps({"from_year": "x"}))

	def test_empty_values_are_not_sent_and_types_are_normalised(self):
		with patch.object(mr, "run", return_value={"columns": [], "result": []}) as fake:
			mr.get_report(
				"Equipment Meter Reconciliation",
				json.dumps({"company": self.company, "equipment": "", "tolerance_pct": "12.5", "show": None}),
			)
		sent = json.loads(fake.call_args.kwargs["filters"])
		self.assertEqual(sent, {"company": self.company, "tolerance_pct": 12.5})

	# ---------- the answer ----------
	def test_the_row_cap_and_the_total_row(self):
		fake = {
			"columns": [
				{"fieldname": "a", "label": "A", "fieldtype": "Data"},
				{"fieldname": "n", "label": "N", "fieldtype": "Float", "extra": "dropped"},
			],
			"result": [{"a": "x", "n": 1}, {"a": "y", "n": 2}, {"a": "z", "n": 3}, ["Total", 6]],
			"add_total_row": True,
			"report_summary": [{"label": "L", "value": 6}],
			"message": "m",
		}
		with patch.object(mr, "run", return_value=fake), patch.object(mr, "ROW_CAP", 2):
			out = mr.get_report("Equipment Consumption", "{}")
		self.assertEqual(out["rows"], [{"a": "x", "n": 1}, {"a": "y", "n": 2}])
		self.assertEqual((out["total"], out["more"], out["row_cap"], out["start"]), (3, True, 2, 0))
		self.assertEqual(out["total_row"], {"a": "Total", "n": 6})
		self.assertEqual(out["summary"], [{"label": "L", "value": 6}])
		self.assertEqual(out["message"], "m")
		self.assertNotIn("extra", out["columns"][1])

	def test_defaults_follow_the_desk_javascript(self):
		with patch.object(mr, "nowdate", return_value="2026-01-15"):
			values = {
				token: mr._default(token, "Co")
				for token in (
					"today",
					"month_start",
					"month_end",
					"year_start",
					"year_end",
					"prev_month",
					"prev_year",
					"this_month",
					"this_year",
					"$company",
					None,
					7,
				)
			}
		self.assertEqual(
			values,
			{
				"today": "2026-01-15",
				"month_start": "2026-01-01",
				"month_end": "2026-01-31",
				"year_start": "2026-01-01",
				"year_end": "2026-12-31",
				"prev_month": "12",
				"prev_year": 2025,
				"this_month": "01",
				"this_year": 2026,
				"$company": "Co",
				None: None,
				7: 7,
			},
		)

	# ---------- the filters the server enforces itself ----------
	def _months(self, **kw):
		return {
			"company": self.company,
			"from_month": "09",
			"from_year": 2026,
			"to_month": "09",
			"to_year": 2026,
			**kw,
		}

	def test_a_bad_request_is_refused_before_the_report_and_writes_no_error_log(self):
		errors = frappe.db.count("Error Log")
		months = "Equipment Customers Summary"
		meter = "Equipment Meter Reconciliation"
		unbilled = "Unbilled Card Work"
		bad = [
			(months, "abc"),  # not JSON
			(months, "{broken"),
			(months, self._months(from_year=0)),
			(months, self._months(from_year=-1)),
			(months, self._months(to_year=99999)),
			(months, self._months(from_year=2026, to_year=2025)),  # backwards
			(months, self._months(to_year=2030)),  # longer than 24 months
			(months, {"from_month": "09", "from_year": 2026}),  # no company
			(months, {k: v for k, v in self._months().items() if k != "from_month"}),
			(meter, {"company": self.company, "tolerance_pct": "nan"}),
			(meter, {"company": self.company, "tolerance_pct": "inf"}),
			(meter, {"company": self.company, "tolerance_pct": "1e999"}),
			(unbilled, {"company": self.company, "from_date": "2026-12-31", "to_date": "2026-01-01"}),
			(unbilled, {"company": self.company, "from_date": "2020-01-01", "to_date": "2026-12-31"}),
			(unbilled, {"company": self.company, "from_date": "1999-01-01"}),
			(unbilled, {"from_date": "2026-01-01", "to_date": "2026-02-01"}),  # no company
		]
		for name, filters in bad:
			raw = filters if isinstance(filters, str) else json.dumps(filters)
			with self.subTest(report=name, filters=raw), patch.object(mr, "run") as fake:
				with self.assertRaises(frappe.ValidationError):
					mr.get_report(name, raw)
				with self.assertRaises(frappe.ValidationError):
					mr.export_report(name, raw)
				fake.assert_not_called()
		self.assertEqual(frappe.db.count("Error Log"), errors)

	def test_a_period_of_a_fiscal_year_and_its_comparison_is_allowed(self):
		with patch.object(mr, "run", return_value={"columns": [], "result": []}) as fake:
			mr.get_report(
				"Unbilled Card Work",
				json.dumps({"company": self.company, "from_date": "2025-01-01", "to_date": "2026-12-31"}),
			)
			mr.get_report(
				"Equipment Customers Summary", json.dumps(self._months(from_year=2025, to_month="08"))
			)
		self.assertEqual(fake.call_count, 2)

	def test_one_end_of_a_period_alone_is_refused_and_no_dates_mean_the_last_two_years(self):
		name = "Equipment Diesel Consumption"
		with patch.object(mr, "run", return_value={"columns": [], "result": []}) as fake:
			for only in ({"from_date": "2000-01-01"}, {"to_date": "2026-12-31"}):
				with self.assertRaises(frappe.ValidationError):
					mr.get_report(name, json.dumps({"company": self.company, **only}))
				with self.assertRaises(frappe.ValidationError):
					mr.export_report(name, json.dumps({"company": self.company, **only}))
			fake.assert_not_called()
			mr.get_report(name, json.dumps({"company": self.company}))
		sent = json.loads(fake.call_args.kwargs["filters"])
		self.assertEqual(sent["to_date"], nowdate())
		self.assertEqual(date_diff(sent["to_date"], sent["from_date"]), mr.MAX_SPAN_DAYS - 1)

	def test_a_month_range_with_a_far_end_year_only_is_bounded(self):
		months = {"company": self.company, "from_month": "01", "from_year": 2026}
		with patch.object(mr, "run", return_value={"columns": [], "result": []}) as fake:
			with self.assertRaises(frappe.ValidationError):
				mr.get_report("Equipment Diesel Analysis", json.dumps({**months, "to_year": 2100}))
			fake.assert_not_called()
			mr.get_report("Equipment Diesel Analysis", json.dumps(months))
			fake.assert_called_once()

	# ---------- paging ----------
	def test_rows_beyond_the_first_block_are_reached_by_start(self):
		fake = {
			"columns": [{"fieldname": "a", "label": "A", "fieldtype": "Data"}],
			"result": [{"a": str(i)} for i in range(5)] + [["Total"]],
			"add_total_row": True,
		}
		with patch.object(mr, "run", return_value=fake), patch.object(mr, "ROW_CAP", 2):
			pages = [mr.get_report("Equipment Consumption", "{}", start) for start in (0, 2, 4)]
			beyond = mr.get_report("Equipment Consumption", "{}", 99)
			negative = mr.get_report("Equipment Consumption", "{}", -3)
		self.assertEqual([[r["a"] for r in p["rows"]] for p in pages], [["0", "1"], ["2", "3"], ["4"]])
		self.assertEqual([p["more"] for p in pages], [True, True, False])
		self.assertEqual({p["total"] for p in pages}, {5})
		self.assertEqual([p["start"] for p in pages], [0, 2, 4])
		# the total row is the total of all rows on every page
		self.assertEqual([p["total_row"] for p in pages], [{"a": "Total"}] * 3)
		self.assertEqual((beyond["rows"], beyond["more"], beyond["start"]), ([], False, 5))
		self.assertEqual(negative["start"], 0)

	# ---------- company: the rule of the reports (applicable_for) ----------
	def _permitted(self, roles, allow, value, applicable_for=None):
		user = self._user(roles)
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": user,
				"allow": allow,
				"for_value": value,
				"apply_to_all_doctypes": 0 if applicable_for else 1,
				"applicable_for": applicable_for,
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=user)
		return user

	def test_a_company_permission_for_another_doctype_does_not_refuse_the_company(self):
		other = self._other_company()
		roles = ["Card Manager", "Accounts Manager"]
		hr_only = self._permitted(roles, "Company", self.company, applicable_for="Employee")
		everything = self._permitted(roles, "Company", self.company)
		filters = json.dumps({"company": other, **PERIOD})
		with patch.object(mr, "run", return_value={"columns": [], "result": []}) as fake:
			self._as(hr_only, mr.get_report, "Equipment Diesel Consumption", filters)
			fake.assert_called_once()
			with self.assertRaises(frappe.PermissionError):
				self._as(everything, mr.get_report, "Equipment Diesel Consumption", filters)
			fake.assert_called_once()
		self.assertIn(other, self._as(hr_only, mr.list_reports)["companies"])
		self.assertNotIn(other, self._as(everything, mr.list_reports)["companies"])

	def test_the_company_check_covers_every_doctype_the_report_scopes_by(self):
		"""A Company permission for GL Entry only: the report scopes by GL Entry, so company B is refused BEFORE the run
		(a refusal inside the run writes an Error Log row)."""
		other = self._other_company()
		user = self._permitted(
			["Accounts Manager", "Card Manager", "System Manager"],
			"Company",
			self.company,
			applicable_for="GL Entry",
		)
		name = "Equipment Expenses Without Equipment"
		errors = frappe.db.count("Error Log")
		with patch.object(mr, "run") as fake:
			self.assertTrue(self._as(user, mr._may_run, name), "the user must be able to run the report")
			for call in (mr.get_report, mr.export_report):
				with self.assertRaises(frappe.PermissionError):
					self._as(user, call, name, json.dumps({"company": other, **PERIOD}))
			fake.assert_not_called()
		self.assertEqual(frappe.db.count("Error Log"), errors)

	# ---------- Link values the user may not read ----------
	def _records(self):
		"""Two records of each Link filter kind: ``{doctype: (first, second)}``."""
		if not frappe.db.exists("Gender", "Male"):
			frappe.get_doc({"doctype": "Gender", "gender": "Male"}).insert(ignore_permissions=True)
		out = {"Card Equipment": (self.equipment.name, self._sub_rental().name)}
		reasons = []
		for i in (1, 2):
			reason = frappe.get_doc(
				{
					"doctype": "Card Stop Reason",
					"company": self.company,
					"reason_name": f"TEST-MR-STOP-{i}-{frappe.generate_hash(length=6)}",
					"enabled": 1,
				}
			).insert(ignore_permissions=True)
			reasons.append(reason.name)
		out["Card Stop Reason"] = tuple(reasons)
		groups = []
		for i in (1, 2):
			group = frappe.new_doc("Equipment Operating Group")
			group.update({"company": self.company, "group_name": f"TEST-MR-GRP-{i}-{self.token}"})
			group.name = f"TEST-MR-GRP-{i}-{self.token}"
			group.db_insert()
			groups.append(group.name)
		out["Equipment Operating Group"] = tuple(groups)
		employees = []
		for i in (1, 2):
			employee = frappe.get_doc(
				{
					"doctype": "Employee",
					"first_name": f"Mr{i} {frappe.generate_hash(length=5)}",
					"gender": "Male",
					"date_of_birth": "1990-01-01",
					"date_of_joining": "2020-01-01",
					"company": self.company,
					"status": "Active",
				}
			).insert(ignore_permissions=True)
			employees.append(employee.name)
		out["Employee"] = tuple(employees)
		return out

	def _link_cases(self):
		period = {"company": self.company, **PERIOD}
		return (
			("Equipment Diesel Consumption", "equipment", period),
			("Equipment Downtime", "equipment", period),
			("Equipment Downtime", "stop_reason", period),
			("Diesel Group Analysis", "group", period),
			("Worker Custody", "employee", {}),
		)

	def test_a_link_value_the_user_may_not_read_is_refused_on_every_link_filter_kind(self):
		records = self._records()
		for name, fieldname, base in self._link_cases():
			doctype = next(f["options"] for f in mr.SPECS[name] if f["fieldname"] == fieldname)
			mine, theirs = records[doctype]
			user = self._permitted(["Card Manager", "Accounts Manager", "System Manager"], doctype, mine)
			stub = {"columns": [], "result": []}
			with (
				self.subTest(report=name, filter=fieldname),
				patch.object(mr, "run", return_value=stub) as fake,
			):
				self.assertTrue(self._as(user, mr._may_run, name), "the user must be able to run the report")
				self._as(user, mr.get_report, name, json.dumps({**base, fieldname: mine}))  # control
				self.assertEqual(fake.call_count, 1)
				for call in (mr.get_report, mr.export_report):
					with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
						self._as(user, call, name, json.dumps({**base, fieldname: theirs}))
				self.assertEqual(fake.call_count, 1)

	# ---------- export ----------
	def test_export_has_the_checks_of_the_screen(self):
		other = self._other_company()
		manager = self._permitted(["Card Manager", "Accounts Manager"], "Company", self.company)
		card_user = self._user(["Card User"])
		name = "Equipment Diesel Consumption"
		formed = []

		def capture():
			formed.append(dict(frappe.local.form_dict))

		with patch.object(mr, "export_query", side_effect=capture) as fake:
			# a company the user may not see
			with self.assertRaises(frappe.PermissionError):
				self._as(manager, mr.export_report, name, json.dumps({"company": other, **PERIOD}))
			# a role without the Desk export right
			with self.assertRaises(frappe.PermissionError):
				self._as(card_user, mr.export_report, name, json.dumps({"company": self.company, **PERIOD}))
			# a report the phone does not offer
			with self.assertRaises(frappe.PermissionError):
				self._as(manager, mr.export_report, "Equipment Customer Statement", "{}")
			fake.assert_not_called()
			self._as(manager, mr.export_report, name, json.dumps({"company": self.company, **PERIOD}))
		fake.assert_called_once()
		self.assertEqual(formed[0]["report_name"], name)
		self.assertEqual(formed[0]["file_format_type"], "CSV")
		self.assertEqual(json.loads(formed[0]["filters"]), {"company": self.company, **PERIOD})

	def test_csv_export_is_the_desk_function(self):
		mr.export_report("Operating Cost by Project", json.dumps({"company": self.company, **PERIOD}))
		self.assertTrue(frappe.response["filename"].endswith(".csv"))
		self.assertEqual(frappe.response["type"], "binary")

	# ---------- a role without the money level ----------
	def test_a_role_without_the_money_level_gets_the_reduced_answer_of_desk(self):
		"""A real role, no patching: it may run the report and read Monthly Cards but holds no permlevel-1 right."""
		from frappe.permissions import add_permission, update_permission_property

		name = "Equipment Customers Summary"
		role = frappe.get_doc(
			{"doctype": "Role", "role_name": "TEST-NOMONEY-" + self.token, "desk_access": 1}
		).insert(ignore_permissions=True)
		add_permission("Card Monthly Card", role.name, 0)
		for ptype in ("read", "report"):
			update_permission_property("Card Monthly Card", role.name, 0, ptype, 1)
		frappe.get_doc({"doctype": "Custom Role", "report": name, "roles": [{"role": role.name}]}).insert(
			ignore_permissions=True
		)
		frappe.clear_cache(doctype="Card Monthly Card")
		frappe.clear_document_cache("Report", name)
		user = self._user([role.name])
		filters = self._months()

		self.assertTrue(self._as(user, mr._may_run, name), "the test role must be able to run the report")
		self.assertFalse(self._as(user, role_reads_money), "the test role must not read the money level")
		full = mr.get_report(name, json.dumps(filters))
		desk = self._as(user, self._desk, name, filters)
		phone = self._as(user, mr.get_report, name, json.dumps(filters))

		self.assertEqual(
			[c["fieldname"] for c in phone["columns"]], [c["fieldname"] for c in desk["columns"]]
		)
		self.assertEqual(_plain(phone["rows"]), _plain(self._desk_rows(desk)))
		self.assertEqual(_plain(phone["summary"]), _plain(desk.get("report_summary") or []))
		self.assertGreater(len(full["columns"]), len(phone["columns"]))
		for key in ("accrued", "diff"):
			self.assertNotIn(key, [c["fieldname"] for c in phone["columns"]])
			self.assertTrue(all(key not in row for row in phone["rows"]))
			self.assertNotIn(key, phone["total_row"] or {})
		tiles = {t.get("label") for t in phone["summary"]}
		self.assertTrue({"Total accrued (cards)", "Not invoiced through Card"}.isdisjoint(tiles))

	# ---------- the menu entry is cheap ----------
	def test_the_menu_entry_does_not_load_a_report_for_a_user_no_report_names(self):
		operator = self._user(["Card Operator"])
		with patch.object(mr, "get_report_doc", side_effect=AssertionError("a report was loaded")):
			self.assertFalse(self._as(operator, mr.reports_available))
