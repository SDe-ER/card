# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""H-CARD-3: read-only whitelisted functions accept GET only. With methods=None Frappe
allows GET, POST, PUT and DELETE and validates CSRF for the last three only."""

import frappe
from frappe.tests import IntegrationTestCase

READ_ONLY = (
	"card.api.party_figures",
	"card.api.card_suppliers_query",
	"card.api.card_customers_query",
	"card.api.card_project_options",
	"card.api.report_defaults",
	"card.api.card_company_options",
	"card.diesel.get_card_diesel",
	"card.card.doctype.card_equipment.card_equipment.get_shift_heatmap",
	"card.gl.posting.preview_month",
	"card.gl.posting.posting_month_parties",
	"card.mobile.get_profile",
	"card.mobile.get_home_context",
	"card.mobile_management.get_management_context",
	"card.mobile_management.list_all_equipment",
	"card.mobile_management.list_monthly_cards",
	"card.mobile_management.list_projects",
	"card.mobile_daily_log.list_entry_projects",
	"card.mobile_daily_log.list_entry_equipment",
	"card.mobile_daily_log.list_logs_to_review",
	"card.mobile_daily_log.get_review_actions",
	"card.mobile_notifications.list_notifications",
	"card.mobile_notifications.get_unread_count",
	"card.mobile_monthly_cards.get_card_access",
	"card.mobile_monthly_cards.list_cards",
	"card.mobile_monthly_cards.get_card",
	"card.mobile_monthly_cards.get_new_card_defaults",
	"card.mobile_monthly_cards.search_options",
	"card.mobile_my_cards.list_my_cards",
	"card.mobile_my_cards.get_my_card",
	"card.mobile_diesel.get_equipment_diesel",
	"card.mobile_diesel.list_equipment_fills",
	"card.mobile_maintenance.list_maintenance_equipment",
	"card.mobile_maintenance.get_maintenance_summary",
	"card.mobile_maintenance.list_maintenance",
	"card.mobile_maintenance.get_maintenance",
	"card.mobile_statements.get_statement_access",
	"card.mobile_statements.search_parties",
	"card.mobile_statements.get_statement",
	"card.mobile_reports.list_reports",
	"card.mobile_reports.get_report",
	"card.mobile_reports.search_filter_values",
)


# Read-only, but called by the Autocomplete control, which calls frappe.call without a type (POST).
AUTOCOMPLETE_SOURCES = ("card.api.card_project_options", "card.api.card_company_options")


class TestReadEndpointsGetOnly(IntegrationTestCase):
	def test_read_only_functions_allow_expected_methods(self):
		for path in READ_ONLY:
			with self.subTest(path=path):
				fn = frappe.get_attr(path)
				expected = ["GET", "POST"] if path in AUTOCOMPLETE_SOURCES else ["GET"]
				self.assertEqual(sorted(frappe.allowed_http_methods_for_whitelisted_func[fn]), expected)
