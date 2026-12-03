# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""The filters of the Card reports that Card Mobile can run (issue #369, FR-213).

A Script Report keeps its filter definitions in its Desk JavaScript file, which a phone cannot run. This module
states the same filters as plain data (field name, label, type, required, default) so the phone can draw the form.
It holds NO logic of the report: the report's own Python still validates and runs every filter. A test
(``test_mobile_reports.TestFilterSpecsFollowDesk``) reads each report's JavaScript file and fails when a field name, a
field type or a "required" flag here differs from it, so the two cannot drift apart unnoticed.

Filter types the phone supports: ``Company`` (the Desk ``card.api.card_company_options`` Autocomplete), ``Project``
(the Desk ``card.api.card_project_options`` Autocomplete), ``Link`` (a Desk link search of one DocType), ``Select``,
``Date``, ``Int``, ``Float`` and ``Check``. A report with another filter type (``MultiSelectList``, ``Dynamic Link``)
is not offered; ``NOT_OFFERED`` says why. Labels are the msgids the Desk JavaScript already uses, so the Desk
translations apply unchanged."""

COMPANY = "Company"
PROJECT = "Project"
LINK = "Link"
SELECT = "Select"
DATE = "Date"
INT = "Int"
FLOAT = "Float"
CHECK = "Check"
SUPPORTED_TYPES = (COMPANY, PROJECT, LINK, SELECT, DATE, INT, FLOAT, CHECK)

MONTHS = tuple((f"{m:02d}", f"{m:02d}") for m in range(1, 13))


def _field(fieldname, label, fieldtype, reqd=0, default=None, options=None, link_filters=None):
	return {
		"fieldname": fieldname,
		"label": label,
		"fieldtype": fieldtype,
		"reqd": reqd,
		"default": default,
		"options": options,
		# a Link search is narrowed as the Desk filter narrows it; "$company" is the company chosen in the form
		"link_filters": link_filters,
	}


def company():
	return _field("company", "Company", COMPANY, reqd=1, default="$company")


def project():
	return _field("project", "Project", PROJECT)


def equipment(link_filters=None):
	return _field("equipment", "Equipment", LINK, options="Card Equipment", link_filters=link_filters)


def date_field(fieldname, label, default=None, reqd=0):
	return _field(fieldname, label, DATE, reqd=reqd, default=default)


def from_to(default_from, default_to, reqd=1):
	return [
		date_field("from_date", "From date", default_from, reqd),
		date_field("to_date", "To date", default_to, reqd),
	]


def select(fieldname, label, options, default=None, reqd=0):
	return _field(fieldname, label, SELECT, reqd=reqd, default=default, options=tuple(options))


def months_and_years(to_reqd=1, this_month=False):
	"""The month range of the monthly reports; the default is the previous month (``this_month``: the current one)."""
	month = "this_month" if this_month else "prev_month"
	year = "this_year" if this_month else "prev_year"
	return [
		select("from_month", "From month", MONTHS, month, reqd=1),
		_field("from_year", "From year", INT, reqd=1, default=year),
		select("to_month", "To month", MONTHS, month, reqd=to_reqd),
		_field("to_year", "To year", INT, reqd=to_reqd, default=year),
	]


# the first batch of #369 comes first, then the other reports in alphabetical order
SPECS = {
	"Equipment Diesel Consumption": [
		company(),
		*from_to(None, None, reqd=0),
		project(),
		equipment(),
	],
	"Operating Cost by Project": [company(), *from_to(None, None, reqd=0), project()],
	"Transport Cost by Project": [company(), *from_to(None, None, reqd=0), project()],
	"Equipment Meter Reconciliation": [
		company(),
		equipment(),
		select(
			"view",
			"View",
			(("Summary", "One row per equipment"), ("Readings", "Every reading")),
			"Summary",
		),
		select(
			"show",
			"Show",
			(("Needs attention", "Needs review only"), ("All", "All equipment")),
			"Needs attention",
		),
		_field("tolerance_pct", "Allowed difference %", FLOAT, default=10),
	],
	"Equipment Downtime": [
		company(),
		*from_to("month_start", "today"),
		select(
			"group_by",
			"Group downtime by",
			(
				("Reason", "Stop reason"),
				("Responsible party", "Responsible party"),
				("Equipment", "Equipment"),
				("Project", "Project"),
				("Month", "Month"),
				("Detail", "Each day"),
			),
			"Reason",
		),
		project(),
		equipment(),
		_field(
			"stop_reason",
			"Stop reason",
			LINK,
			options="Card Stop Reason",
			link_filters={"company": "$company"},
		),
		select(
			"responsible_party_type",
			"Responsible party",
			(
				("", ""),
				("Company", "Company"),
				("Supplier", "Supplier"),
				("Customer", "Customer"),
				("Other", "Other"),
			),
		),
		_field("include_drafts", "Include draft cards", CHECK, default=0),
	],
	"Unbilled Card Work": [
		company(),
		*from_to("year_start", "today"),
		select(
			"side",
			"Billing side",
			(
				("All", "Both billing sides"),
				("Supplier", "Supplier side"),
				("Customer", "Customer side"),
			),
			"All",
		),
		project(),
		equipment(),
		_field("include_drafts", "Include cards held by a draft posting", CHECK, default=0),
	],
	"Asset Mapping Review": [
		company(),
		select(
			"show",
			"Show",
			(("Needs attention", "Needs a decision only"), ("All", "All Assets")),
			"Needs attention",
		),
	],
	"Diesel Group Analysis": [
		company(),
		*from_to("month_start", "today"),
		_field(
			"group",
			"Operating group",
			LINK,
			options="Equipment Operating Group",
			link_filters={"company": "$company", "enabled": 1},
		),
	],
	"Diesel Variance Anomaly": [
		company(),
		*from_to("month_start", "today"),
		project(),
		equipment(),
		_field("equipment_type", "Equipment type", LINK, options="Card Equipment Type"),
	],
	"Equipment Consumption": [
		*from_to(None, None, reqd=0),
		_field("project", "Project", LINK, options="Project"),
		equipment(),
	],
	"Equipment Customers Summary": [company(), *months_and_years(), project()],
	"Equipment Diesel Analysis": [
		company(),
		*months_and_years(to_reqd=0, this_month=True),
		project(),
		equipment(),
	],
	"Equipment Expenses Without Equipment": [company(), *from_to("year_start", "year_end", reqd=0)],
	"Equipment Location History": [
		company(),
		*from_to("month_start", "month_end"),
		equipment({"company": "$company"}),
	],
	"Equipment Maintenance Cost": [
		company(),
		*from_to("month_start", "month_end"),
		project(),
		equipment(),
	],
	"Equipment Make Model Values": [
		_field("unlinked_only", "Without equipment model only", CHECK, default=1)
	],
	"Equipment Needs Summary": [
		_field("project", "Project", LINK, options="Project"),
		select(
			"approval_status",
			"Management approval",
			(("", ""), ("Pending", "Pending"), ("Approved", "Approved")),
			"Pending",
		),
	],
	"Equipment Partial Margin": [
		company(),
		*from_to("month_start", "month_end"),
		project(),
		equipment(),
	],
	"Equipment Suppliers Summary": [company(), *months_and_years(), project()],
	"Posting Source Integrity": [
		company(),
		*from_to("year_start", "today"),
		select(
			"show",
			"Show",
			(("Problems", "Problems only"), ("All", "All posted sources")),
			"Problems",
		),
	],
	"Project Invoice Profitability": [company(), *from_to("month_start", "month_end"), project()],
	"Repeat Equipment Requests": [
		_field("project", "Project", LINK, options="Project"),
		equipment(),
	],
	"Transport Accounting Review": [
		company(),
		*from_to("year_start", "today"),
		select(
			"show",
			"Show",
			(("Needs attention", "Needs attention"), ("All", "All transports")),
			"Needs attention",
		),
	],
	"Worker Custody": [_field("employee", "Employee", LINK, options="Employee")],
}

# The DocTypes each report with a company filter scopes the company by (the arguments of its own ``resolve_company``).
# The phone refuses a company outside ``permitted_companies(*these)`` before the run, so a refusal never happens inside
# ``run`` (which would write an Error Log row). A test checks that every name is one the report module knows.
COMPANY_DOCTYPES = {
	"Equipment Diesel Consumption": ("Project Diesel Fill", "Card Monthly Card"),
	"Operating Cost by Project": ("Project Diesel Fill", "Equipment Transport"),
	"Transport Cost by Project": ("Equipment Transport",),
	"Equipment Meter Reconciliation": ("Card Equipment", "Card Monthly Card"),
	"Equipment Downtime": ("Card Monthly Card",),
	"Unbilled Card Work": ("Card Monthly Card", "GL Posting Log"),
	"Asset Mapping Review": ("Asset", "Card Equipment"),
	"Diesel Group Analysis": ("Equipment Operating Group", "Project Diesel Fill", "Card Equipment"),
	"Diesel Variance Anomaly": ("Card Monthly Card", "Project Diesel Fill", "Equipment Meter Reading"),
	"Equipment Customers Summary": ("Card Monthly Card",),
	"Equipment Diesel Analysis": ("Card Monthly Card", "Project Diesel Fill"),
	"Equipment Expenses Without Equipment": ("GL Entry",),
	"Equipment Location History": ("Card Equipment", "Card Equipment Assignment", "Equipment Transport"),
	"Equipment Maintenance Cost": ("Purchase Invoice", "Stock Entry", "GL Entry"),
	"Equipment Partial Margin": (
		"Card Monthly Card",
		"Project Diesel Fill",
		"Equipment Transport",
		"Sales Invoice",
		"Purchase Invoice",
		"Stock Entry",
		"GL Entry",
	),
	"Equipment Suppliers Summary": ("Card Monthly Card",),
	"Posting Source Integrity": (
		"GL Posting Log",
		"Card Monthly Card",
		"Project Diesel Fill",
		"Equipment Transport",
	),
	"Project Invoice Profitability": ("Sales Invoice", "Purchase Invoice"),
	"Transport Accounting Review": ("Equipment Transport",),
}

# Card reports that exist but are not in SPECS, with the reason (a test checks that every Card report is in one place)
SERVED_BY_STATEMENTS = (
	"Equipment Customer Statement",
	"Equipment Supplier Statement",
)
NOT_OFFERED = {
	"Diesel Invoice Reconciliation": "its Diesel suppliers filter is a MultiSelectList",
	"Card Settlement Status": "its Party filter is a Dynamic Link that depends on the Party type",
}
