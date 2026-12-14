// Report: "Daily Meter vs Card Hours" — read-only; engine hours between two approved readings against the card hours (FR-217)
frappe.query_reports["Daily Meter vs Card Hours"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Autocomplete",
			reqd: 1,
			default: frappe.defaults.get_user_default("Company"),
			get_query: () => ({ query: "card.api.card_company_options" }),
		},
		{
			fieldname: "from_date",
			label: __("From date"),
			fieldtype: "Date",
			reqd: 1,
			default: frappe.datetime.month_start(),
		},
		{
			fieldname: "to_date",
			label: __("To date"),
			fieldtype: "Date",
			reqd: 1,
			default: frappe.datetime.get_today(),
		},
		{
			fieldname: "equipment",
			label: __("Equipment"),
			fieldtype: "Link",
			options: "Card Equipment",
		},
		{
			fieldname: "tolerance",
			label: __("Allowed difference (hours)"),
			fieldtype: "Float",
			default: 1,
		},
	],
};
