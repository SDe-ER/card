# CARD role and action matrix

FR-129 (#51, #35, #54). What each CARD DocType and each `@frappe.whitelist` endpoint allows, to which roles, how
company B's records stay out of a company-A user's reach, and what each endpoint writes. The two tables below are
generated from the source by `card/tests/test_bola_matrix.py`; `test_matrix_document_matches_the_source` fails when
they drift from the DocType JSON files, `card/hooks.py` or the endpoint table in that module.

Regenerate both tables after a DocType permission, hook or endpoint change (from a development bench directory;
no site is needed), then paste each output between its markers:

```bash
env/bin/python -c "from card.tests.test_bola_matrix import render_doctype_matrix as r; print(r())"
env/bin/python -c "from card.tests.test_bola_matrix import render_endpoint_matrix as r; print(r())"
```

## Amount rule for Card Mobile (Owner decision DEC-20261130-002, 2026-11-30)

DEC-20261130-002 supersedes DEC-20261128-004 ("no money on Card Mobile"). From now on an amount in Card Mobile follows
exactly the server-side permissions the same user has on Desk: the same permission levels, the same card-amount read
rules and the same report access helpers. A user who can read an amount on Desk sees it in the app; a user who cannot,
does not. A **Card Operator never sees an amount**. Every endpoint of a later parity phase applies this rule to its own
screens and carries the Desk action, the app screen, the server method and the permission check in its pull request.

This section is documentation only. No endpoint changed in this phase, and no endpoint below returns an amount yet:
the "no money" statements in the endpoint table describe how those endpoints work today and stay true until a phase
changes the endpoint and this table with it.

## Sources

- Roles and rights: the `permissions` of every `card/card/doctype/*/*.json` (level 0 in the action columns, higher
  levels under "Field levels"). Roles used: System Manager, Accounts Manager, Accounts User, Card Manager, Card User,
  Card Supervisor, Card Operator, Stock Manager, Stock User, Purchase User. CARD creates the four Card roles
  (`card/install.py` `CARD_ROLES`); the others are Frappe / ERPNext roles.
- Company isolation: a `company` Link field (Frappe applies Company User Permissions to it), and the
  `has_permission` / `permission_query_conditions` hooks of `card/hooks.py`.
- Endpoints: every `@frappe.whitelist` function in `card/` (tests excluded), found by the guard test
  `test_every_whitelisted_function_is_in_the_table`; the HTTP methods are checked against the decorators by
  `test_table_methods_match_the_decorators`.
- "(own)" after a role means an `if_owner` right. A child table has no rights of its own: its parent's apply.
- Card Monthly Card submit: the submit is the card's approval; the submitter must not be a preparer (its creator or
  an editor of the card or of its amendment chain) under the company's `card_approval_rule` (FR-143: "Warn only"
  by default, "Refuse" per company). No role is exempt.
- Equipment Transport submit: where the company turns `require_intake_second_person` on (FR-189, off by default),
  a transport with intake provenance, now or on an earlier save (server-written `intake_declared`), is not
  submitted by a user who entered it (its stored owner or an editor).
  No role is exempt. No DocPerm changes.

## DocTypes

<!-- doctype-matrix:start -->
| DocType | Kind | Read | Write | Create | Submit | Cancel | Delete | Field levels | Company isolation |
|---|---|---|---|---|---|---|---|---|---|
| Card Adjustment Type | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Card Agreement Responsibility | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Card Approval Delegation | Submittable | System Manager, Card Manager | System Manager, Card Manager | System Manager, Card Manager | System Manager, Card Manager | System Manager, Card Manager | System Manager | - | Company User Permission on `company`; has_permission `has_company_permission`; permission_query_conditions `company_query_conditions` |
| Card Approval Tier Threshold | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Card Cash Disbursement | Master | Card Manager, Accounts Manager, System Manager | Card Manager, System Manager | Card Manager, System Manager | - | - | System Manager | - | Company User Permission on `company`; has_permission `has_cash_disbursement_permission` |
| Card Company Settings | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Card Consumption Rate | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Card Daily Log | Submittable | System Manager, Card Manager, Card Supervisor, Card Operator (own), Card User | System Manager, Card Manager, Card Supervisor, Card Operator (own) | System Manager, Card Manager, Card Supervisor, Card Operator (own) | System Manager, Card Manager, Card Supervisor, Card Operator (own) | System Manager, Card Manager, Card Supervisor, Card Operator (own) | System Manager | - | Company User Permission on `company`; has_permission `has_company_permission`; permission_query_conditions `company_query_conditions` |
| Card Daily Log Row | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Card Daily Log Settings | Master | System Manager, Card Manager | System Manager | System Manager | - | - | System Manager | - | Company User Permission on `company`; has_permission `settings_permission`; permission_query_conditions `settings_query_conditions` |
| Card Diesel Price | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Card Diesel Variance Threshold | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Card Equipment | Master | System Manager, Card Manager, Card User, Accounts Manager, Card Supervisor | System Manager, Card Manager, Card User | System Manager, Card Manager | - | - | System Manager | L1 read: System Manager, Card Manager, Card User, Accounts Manager; write: System Manager, Card Manager<br>L2 read: System Manager, Card Manager, Accounts Manager; write: System Manager, Card Manager | Company User Permission on `company` |
| Card Equipment Assignment | Master | System Manager, Card Manager, Card User, Accounts Manager | System Manager, Card Manager | System Manager, Card Manager | - | - | System Manager | - | has_permission `has_assignment_permission`; permission_query_conditions `assignment_query_conditions` |
| Card Equipment Category | Master | System Manager, Card Manager, Card User, Accounts Manager | System Manager, Card Manager, Card User | System Manager, Card Manager, Card User | - | - | System Manager | - | None (global master) |
| Card Equipment Component | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Card Equipment Customer | Master | System Manager, Card Manager, Card User, Accounts Manager | System Manager, Card Manager | System Manager, Card Manager | - | - | System Manager | - | has_permission `has_registry_permission`; permission_query_conditions `customer_query_conditions` |
| Card Equipment Make | Master | System Manager, Card Manager, Card Supervisor, Card User, Accounts Manager | System Manager, Card Manager | System Manager, Card Manager | - | - | - | - | None (global master) |
| Card Equipment Model | Master | System Manager, Card Manager, Card Supervisor, Card User, Accounts Manager | System Manager, Card Manager | System Manager, Card Manager | - | - | - | - | None (global master) |
| Card Equipment Part | Master | System Manager, Card Manager, Card Supervisor | System Manager, Card Manager, Card Supervisor | System Manager, Card Manager, Card Supervisor | - | - | - | - | Company User Permission on `company`; has_permission `has_fitment_permission`; permission_query_conditions `fitment_query_conditions` |
| Card Equipment Supplier | Master | System Manager, Card Manager, Card User, Accounts Manager | System Manager, Card Manager | System Manager, Card Manager | - | - | System Manager | - | has_permission `has_registry_permission`; permission_query_conditions `supplier_query_conditions` |
| Card Equipment Type | Master | System Manager, Card Manager, Card User, Accounts Manager | System Manager, Card Manager, Card User | System Manager, Card Manager, Card User | - | - | System Manager | - | None (global master) |
| Card Location Cost Center | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Card Maintenance Report | Master | Card Operator, Card Supervisor, Card Manager, System Manager | Card Supervisor, Card Manager, System Manager | Card Operator, Card Supervisor, Card Manager, System Manager | - | - | System Manager | L1 read: Card Manager, System Manager; write: Card Manager, System Manager | Company User Permission on `company`; has_permission `has_report_permission`; permission_query_conditions `report_query_conditions` |
| Card Monthly Card | Submittable | System Manager, Card Manager, Card User, Accounts Manager | System Manager, Card Manager, Card User | System Manager, Card Manager, Card User | System Manager, Card Manager | System Manager, Card Manager | System Manager | L1 read: System Manager, Card Manager, Card User, Accounts Manager; write: System Manager, Card Manager | Company User Permission on `company`; has_permission `has_card_permission` |
| Card Monthly Card Adjustment | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Card Monthly Card Day | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Card Period Run | Submittable | System Manager, Card Manager, Accounts Manager | System Manager, Card Manager, Accounts Manager | System Manager, Card Manager | System Manager, Card Manager, Accounts Manager | System Manager, Card Manager, Accounts Manager | System Manager | L1 read: System Manager, Card Manager, Accounts Manager; write: - | Company User Permission on `company`; has_permission `has_company_permission`; permission_query_conditions `company_query_conditions` |
| Card Period Run Source | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Card Project Transport Price | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Card Rate Agreement | Submittable | System Manager, Card Manager, Accounts Manager, Card User | System Manager, Card Manager | System Manager, Card Manager | System Manager, Card Manager | System Manager, Card Manager | System Manager | - | Company User Permission on `company`; has_permission `has_company_permission`; permission_query_conditions `company_query_conditions` |
| Card Settings | Single | System Manager, Accounts Manager, Card Manager | System Manager, Accounts Manager | System Manager | - | - | - | L1 read: System Manager, Accounts Manager; write: System Manager, Accounts Manager<br>L2 read: System Manager, Accounts Manager, Card Manager; write: System Manager | Single: role permissions only |
| Card Stop Reason | Master | System Manager, Card Manager, Card Supervisor, Card User, Accounts Manager | System Manager, Card Manager | System Manager, Card Manager | - | - | System Manager | - | Company User Permission on `company` |
| Card Type Consumption Rate | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Diesel Dispense | Submittable | System Manager, Card Manager, Card User, Accounts Manager | System Manager, Card Manager, Card User | System Manager, Card Manager, Card User | System Manager, Card Manager | System Manager, Card Manager | System Manager | - | Company User Permission on `company`; has_permission `has_company_permission`; permission_query_conditions `company_query_conditions` |
| Diesel Fill Allocation | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Diesel Fill Equipment | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Employee Tool Custody | Submittable | System Manager, Card Manager, Stock Manager, Card Supervisor, Card User | System Manager, Card Manager, Stock Manager, Card Supervisor | System Manager, Card Manager, Stock Manager, Card Supervisor | System Manager, Card Manager, Stock Manager, Card Supervisor | System Manager, Card Manager, Stock Manager | System Manager, Card Manager | - | Company User Permission on `company`; has_permission `has_custody_permission` |
| Equipment Meter Reading | Submittable | Card Manager, Card Supervisor, Card User | Card Manager, Card Supervisor | Card Manager, Card Supervisor | Card Manager, Card Supervisor | Card Manager, Card Supervisor | Card Manager | - | Company User Permission on `company`; has_permission `has_company_permission`; permission_query_conditions `company_query_conditions` |
| Equipment Needs Request | Submittable | System Manager, Card Manager, Card Supervisor, Card Operator, Card User | System Manager, Card Manager, Card Supervisor, Card Operator | System Manager, Card Manager, Card Supervisor, Card Operator | System Manager, Card Manager, Card Supervisor, Card Operator | System Manager, Card Manager, Card Supervisor | System Manager, Card Manager | - | Company User Permission on `company`; has_permission `needs_request_permission`; permission_query_conditions `needs_request_query` |
| Equipment Needs Request Item | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Equipment Needs Review | Submittable | System Manager, Card Manager, Card Supervisor, Card User | System Manager, Card Manager, Card Supervisor | System Manager, Card Manager, Card Supervisor | System Manager, Card Manager, Card Supervisor | System Manager, Card Manager, Card Supervisor | System Manager, Card Manager | - | Company User Permission on `company`; has_permission `has_review_permission` |
| Equipment Needs Review Item | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Equipment Operating Group | Master | System Manager, Card Manager, Card Supervisor, Card User, Accounts Manager | System Manager, Card Manager | System Manager, Card Manager | - | - | System Manager, Card Manager | - | Company User Permission on `company`; has_permission `has_company_permission`; permission_query_conditions `company_query_conditions` |
| Equipment Operating Group Member | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Equipment Transport | Submittable | System Manager, Card Manager, Card User, Accounts Manager | System Manager, Card Manager, Card User | System Manager, Card Manager, Card User | System Manager, Card Manager | System Manager, Card Manager | System Manager | L1 read: System Manager, Card Manager, Accounts Manager; write: - | Company User Permission on `company`; has_permission `has_transport_permission` |
| Equipment Transport Item | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| GL Posting Log | Master | System Manager, Accounts Manager, Card Manager | - | - | - | - | - | - | Company User Permission on `company` |
| GL Posting Source | Child | - | - | - | - | - | - | - | Child table: the parent's permissions |
| Project Diesel Fill | Submittable | System Manager, Card Manager, Card User, Accounts Manager | System Manager, Card Manager, Card User | System Manager, Card Manager, Card User | System Manager, Card Manager | System Manager, Card Manager | System Manager | L1 read: System Manager, Card Manager, Card User, Accounts Manager; write: System Manager, Card Manager | Company User Permission on `company`; has_permission `has_diesel_fill_permission` |
<!-- doctype-matrix:end -->

## Endpoints

"Gate" is the check the endpoint itself runs before it reads or writes. "Company isolation" is how a user limited
to company A is kept from company B's records through that endpoint.

<!-- endpoint-matrix:start -->
| Endpoint | HTTP | Gate (server check) | Company isolation | Side effects |
|---|---|---|---|---|
| `card.api.available_assets_query` | GET | Card Equipment create or write by role; Asset read beyond select | query_companies(filters, Card Equipment); frappe.get_list on Asset | None (read only) |
| `card.api.card_company_options` | GET, POST | assert_report_role | permitted_companies (Company User Permission) | None (read only; also POST because the Autocomplete control posts) |
| `card.api.card_customers_query` | GET | assert_report_role | query_companies(filters) / permitted_companies (Company User Permission) | None (read only) |
| `card.api.card_project_options` | GET, POST | assert_report_role | query_companies (requested company only when permitted) | None (read only; also POST because the Autocomplete control posts) |
| `card.api.card_suppliers_query` | GET | assert_report_role | query_companies(filters) / permitted_companies (Company User Permission) | None (read only) |
| `card.api.create_equipment_from_asset` | POST | Card Equipment create; Asset read on the record; insert with the user's own permissions | Asset read on the record (Company User Permission); company taken from the Asset | With save=1 and nothing missing: inserts one Card Equipment; otherwise returns the prefilled values |
| `card.api.get_asset_prefill` | GET | Card Equipment read; Asset read on the record | frappe.has_permission(Asset, read, asset) (Company User Permission); fields filtered by Card Equipment read levels | None (read only) |
| `card.api.get_only_company` | GET | Company read or select, else None | frappe.get_list on Company (Company User Permission) | None (read only) |
| `card.api.party_figures` | GET | assert_report_role; read on the registry row (has_registry_permission) | has_registry_permission (party with a card in a permitted company); figures limited to permitted_companies() | None (read only) |
| `card.api.refresh_customer` | POST | System Manager role (frappe.throw otherwise) | None: global registry, no company field | Inserts or saves Card Equipment Customer rows (aggregates cleared); may rename a misnamed row |
| `card.api.refresh_supplier` | POST | System Manager role (frappe.throw otherwise) | None: global registry, no company field | Inserts or saves Card Equipment Supplier rows (aggregates cleared); may rename a misnamed row |
| `card.api.report_defaults` | GET | assert_report_role | None: two Card Settings flags, no company data | None (read only) |
| `card.approval_period.get_approval_eligibility` | GET | read on the card | doc.check_permission(read) on the card (has_card_permission) | None (read only) |
| `card.cancel_reason.cancel_with_reason` | POST | CARD transaction doctype only; cancel on the record (Frappe cancel right) | doc.check_permission(cancel) (has_card_permission / has_transport_permission / has_diesel_fill_permission) | Stores the reason and cancels the document; one Info Comment |
| `card.card.dashboard_chart_source.card_monthly_values.card_monthly_values.get` | POST | Dashboard Chart read when named; Card Monthly Card read | frappe.get_list on Card Monthly Card / Card Equipment (Company User Permission); no shared cache | None (read only; POST because the chart widget posts) |
| `card.card.doctype.card_equipment.card_equipment.get_shift_heatmap` | GET | Card Equipment read on the record; Card Monthly Card read | frappe.has_permission on the record (Company User Permission) | None (read only) |
| `card.card.doctype.card_equipment.card_equipment.get_unit_integrity_issues` | GET | Card Equipment read | frappe.get_list on Card Equipment (Company User Permission) | None (read only) |
| `card.card.doctype.card_equipment.card_equipment.move_component` | POST | write on both units and write level of components (level 1) | doc.check_permission on both records (Company User Permission) | Closes the row in the source unit, appends it to the target unit; saves both; syncs flags |
| `card.card.doctype.card_equipment.card_equipment.replace_component` | POST | write on the unit and write level of components (level 1); read on the new component | doc.check_permission on both records (Company User Permission) | Closes one component row and appends another; saves the unit |
| `card.card.doctype.card_equipment.card_equipment.resync_unit_component_flag` | POST | write on the record and write level of is_unit_component (level 1) | doc.check_permission(write) (Company User Permission) | Sets is_unit_component on the listed equipment |
| `card.card.doctype.card_monthly_card.card_monthly_card.get_adjustment_type_names` | GET | create or write on Card Monthly Card | company in permitted_companies(Card Monthly Card) | None (read only) |
| `card.card.doctype.card_monthly_card.card_monthly_card.get_card_context` | GET | Card Equipment read on the record | doc.check_permission(read) (Company User Permission) | None (read only) |
| `card.card.doctype.card_monthly_card.card_monthly_card.get_standard_month_hours` | GET | Card Monthly Card read (frappe.has_permission, throw) | None: one global Card Settings number, no company data | None (read only) |
| `card.card.doctype.card_settings.card_settings.get_docinfo` | GET, POST | override of frappe.desk.form.load.get_docinfo: Frappe read check (CardSettings.has_permission) | FR-133: other companies' Card Settings Version changes removed | None (read only; GET and POST as the Desk form timeline loads) |
| `card.card.doctype.card_settings.card_settings.getdoc` | GET, POST | override of frappe.desk.form.load.getdoc: Frappe read check (CardSettings.has_permission) | FR-133: other companies' Card Settings rows and their Version changes removed | None (read only; GET and POST as the Desk form loads) |
| `card.card.doctype.equipment_transport.equipment_transport.billing_customer` | GET | Accounts Manager role; read on the transport | doc.check_permission(read) (has_transport_permission); project must be of the transport's company | None (read only) |
| `card.card.doctype.equipment_transport.equipment_transport.get_equipment_location` | GET | Card Equipment read on the record | doc.check_permission(read) (Company User Permission) | None (read only) |
| `card.card.doctype.equipment_transport.equipment_transport.record_financial_decision` | POST | Accounts Manager role; read on the transport; not its creator, editor or submitter | has_transport_permission and permitted_companies(Equipment Transport) | db_set of the financial decision fields; one Version; one Info Comment |
| `card.card.doctype.project_diesel_fill.project_diesel_fill.fill_link_query` | GET | Project Diesel Fill create or write | form company must be in permitted_companies(Project Diesel Fill); User Permissions of the linked doctype | None (read only) |
| `card.card.doctype.project_diesel_fill.project_diesel_fill.get_diesel_price_context` | GET | Project Diesel Fill read | company must be in permitted_companies(Project Diesel Fill), else price 0 | None (read only) |
| `card.card.doctype.project_diesel_fill.project_diesel_fill.get_supplier_editable` | GET | Project Diesel Fill read | None: a yes/no answer about the session user | None (read only) |
| `card.card.doctype.project_diesel_fill.project_diesel_fill.remove_price_exception` | POST | write on the fill; diesel_price_exception_role; a reason | doc.check_permission(write) (has_diesel_fill_permission) | Saves the draft fill without its price exception (audited) |
| `card.card.doctype.project_diesel_fill.project_diesel_fill.use_company_price` | POST | write on the fill; diesel_price_exception_role; a reason | doc.check_permission(write) (has_diesel_fill_permission) | Saves the draft fill with the company price (audited) |
| `card.card.report.equipment_customer_statement.statement_pdf.download_pdf` | POST | print on the report's doctype (Card Monthly Card); the standard report run | resolve_company (Company User Permission); report rows by the user's permissions | One Access Log; the PDF in the response |
| `card.card.report.equipment_supplier_statement.statement_pdf.download_pdf` | POST | print on the report's doctype (Card Monthly Card); the standard report run | resolve_company (Company User Permission); report rows by the user's permissions | One Access Log; the PDF in the response |
| `card.card_value.cards_without_internal_rate_last_month` | POST | Card Monthly Card read (frappe.has_permission) | frappe.get_list on Card Monthly Card / Card Equipment (Company User Permission, has_card_permission) | None (read only; POST because the number card widget posts) |
| `card.card_value.customer_value_last_month` | POST | Card Monthly Card read (frappe.has_permission) | frappe.get_list on Card Monthly Card / Card Equipment (Company User Permission, has_card_permission) | None (read only; POST because the number card widget posts) |
| `card.card_value.hours_without_internal_rate_last_month` | POST | Card Monthly Card read (frappe.has_permission) | frappe.get_list on Card Monthly Card / Card Equipment (Company User Permission, has_card_permission) | None (read only; POST because the number card widget posts) |
| `card.card_value.internal_value_last_month` | POST | Card Monthly Card read (frappe.has_permission) | frappe.get_list on Card Monthly Card / Card Equipment (Company User Permission, has_card_permission) | None (read only; POST because the number card widget posts) |
| `card.card_value.loads_last_month` | POST | Card Monthly Card read (frappe.has_permission) | frappe.get_list on Card Monthly Card (has_permission read; Company User Permission; company filter) | None (read only; POST because the number card widget posts) |
| `card.card_value.supplier_cost_last_month` | POST | Card Monthly Card read (frappe.has_permission) | frappe.get_list on Card Monthly Card / Card Equipment (Company User Permission, has_card_permission) | None (read only; POST because the number card widget posts) |
| `card.cash_disbursement.approve_cash_disbursement` | POST | Card Manager or System Manager; a Pending payment; not the requester; no closed period | doc.save: has_cash_disbursement_permission (Company User Permission on company) | Sets the payment to Approved with the approver and time (audited); creates no entry |
| `card.cash_disbursement.get_cash_disbursements` | GET | read on the card (its company checked) | doc.check_permission(read) on the card (Company User Permission on the card's company) | None (read only) |
| `card.cash_disbursement.get_cash_row_status` | GET | read on the card (its company checked) | doc.check_permission(read) on the card (Company User Permission on the card's company) | None (read only); the display state of each cash row of the card |
| `card.cash_disbursement.queue_posting` | POST | Card Manager or System Manager; an Approved payment; company check on the record | check_permission(write): has_cash_disbursement_permission (Company User Permission on company) | Claims an Approved payment for the accounting executor (Approved -> Posting); creates no entry |
| `card.cash_disbursement.request_cancellation` | POST | Card Manager or System Manager; a Posted payment with no active allocation; a reason | doc.save: has_cash_disbursement_permission (Company User Permission on company) | Sets the payment to Cancellation Requested with the reason (audited); cancels nothing |
| `card.cash_disbursement.request_cash_disbursement` | POST | write on the card (its company checked); a flagged cash row with an amount above zero; evidence; one payment per row; the Supplier the card keeps | doc.check_permission(write) on the card (Company User Permission on the card's company) | Inserts one Pending cash payment for the row (audited); no ledger effect |
| `card.cash_disbursement.request_replacement` | POST | Card Manager or System Manager; a Cancelled payment with no live replacement; a reason; evidence; a valid payment date | check_permission(write) on the cancelled payment (Company User Permission on company), before any state is revealed | Inserts one Pending replacement linked to the cancelled payment (audited); no ledger effect, nothing posted |
| `card.cash_disbursement.run_posting_queue` | POST | the dedicated accounting service identity only; the queue the caller is permitted for | explicit Company User Permission grants only (no grant = no company); selection and execute_posting both check the company; no journal entry for an ungranted company | Posts each queued payment as one submitted Journal Entry; a failure is recorded as Posting Failed |
| `card.catalog.filter_options` | GET | check_catalog_user | None: Item Group and Brand are global masters | None (read only) |
| `card.catalog.search` | GET | check_catalog_user (Item read or a CARD catalog role); machine access when equipment is given | Items are global; equipment: fitment.check_equipment_access (record read or own machine) | None (read only) |
| `card.daily_log_generation.generate_monthly_cards` | POST | Card Monthly Card create on a probe card of the company and project (DocPerm, has_card_permission); Card Daily Log read | probe card company (Company User Permission, has_card_permission); project and equipment of the company; frappe.get_list on Card Daily Log (FR-131); insert() / save() of each card with the user's permissions | Creates or updates draft Card Monthly Cards from Approved daily logs; never submits; submitted cards unchanged |
| `card.diesel.get_card_diesel` | GET | Card Monthly Card read on the record | frappe.has_permission on the record (has_card_permission) | None (read only) |
| `card.diesel_reconciliation.diesel_supplier_options` | GET | assert_report_role; report permitted; role read on Project Diesel Fill and Purchase Invoice | permitted_companies of both doctypes; frappe.get_list on Project Diesel Fill | None (read only) |
| `card.fitment.fit_for` | GET | check_catalog_user; machine access | fitment.check_equipment_access (record read, Company User Permission, or own machine) | None (read only) |
| `card.fitment.machines` | GET | check_catalog_user | frappe.get_list on Card Equipment (Company User Permission); operators: their own machines | None (read only) |
| `card.gl.integrity.accept_correction` | POST | Accounts Manager or System Manager; write on the invoice; a reason | doc.check_permission(write) and permitted_companies(sources, invoice, GL Posting Log) | db_set of accepted_signature, accepted_by, correction_reason on the GL Posting Log |
| `card.gl.integrity.customer_invoice_link_info` | GET | Accounts Manager or System Manager; read on the Sales Invoice and on Card Monthly Card | permitted_companies(sources, Sales Invoice, GL Posting Log) on the invoice's company; cards through get_list | None (read only) |
| `card.gl.integrity.link_customer_invoice` | POST | Accounts Manager or System Manager; read and submit on the invoice; read on customer and every card; a reason | permitted_companies(sources, Sales Invoice, GL Posting Log); each card of the invoice's company, customer and project | Inserts one Linked GL Posting Log; sets sales_invoice, posted and gl_posting on each card; one Info comment on the invoice and on each card |
| `card.gl.integrity.link_supplier_invoice` | POST | Accounts Manager, Accounts User or System Manager; read and submit on the invoice; read on supplier and every source | permitted_companies(sources, Purchase Invoice, GL Posting Log); each source of the invoice's company | Inserts one Linked GL Posting Log |
| `card.gl.integrity.unlink_customer_invoice` | POST | System Manager and read on the Sales Invoice (an accounts role: System Manager alone has no read on it); read on every card of the link; a reason | permitted_companies(sources, Sales Invoice, GL Posting Log) on the invoice's company; only the cards of the invoice's own active Linked log | Sets the Linked GL Posting Log to Cancelled (kept, audit text in remarks); clears sales_invoice, posted and gl_posting on each card; one Info comment on the invoice and on each card |
| `card.gl.integrity.unlinked_customer_invoice_candidates` | GET | Accounts Manager or System Manager; read on Sales Invoice and Card Monthly Card | permitted_companies(sources, Sales Invoice, GL Posting Log); invoices and cards through get_list | None (read only) |
| `card.gl.journal_link.link_accrual_journal` | POST | Accounts Manager, Accounts User or System Manager; read and submit on the Journal Entry; read on supplier and every card | permitted_companies(sources, Journal Entry, GL Posting Log); each card of the entry's company | Inserts one Linked GL Posting Log (type Journal Entry) |
| `card.gl.period_run.build_run` | POST | Card Manager or System Manager; Card Period Run create; the company permitted for Card Monthly Card and Card Period Run | permitted_companies(Card Monthly Card, Card Period Run); insert/save under the record's own permission and has_company_permission | Inserts or saves one draft Card Period Run (its snapshot); no GL, invoice or source-document write |
| `card.gl.period_run.period_run_status` | GET | Card Period Run read; the company permitted for Card Monthly Card and Card Period Run; totals only with level-1 read | permitted_companies(Card Monthly Card, Card Period Run); run.check_permission(read) (has_company_permission) | None (read only) |
| `card.gl.posting.post_month` | POST | Card Manager or System Manager; party read | _checked_endpoint_args: permitted_companies(sources, invoice, GL Posting Log) | Builds a draft Purchase / Sales Invoice and a GL Posting Log (builder inserts with ignore_permissions after the gate) |
| `card.gl.posting.posting_month_parties` | GET | Card Manager or System Manager | _checked_endpoint_args per side; parties the caller cannot read are left out | None (read only) |
| `card.gl.posting.posting_period_run` | GET | Card Manager or System Manager (either posting side); run details only with Card Period Run read | _checked_endpoint_args per side: permitted_companies(sources, invoice, GL Posting Log) | None (read only) |
| `card.gl.posting.preview_month` | GET | Card Manager or System Manager; party read | _checked_endpoint_args; review invoices listed only when readable | None (read only) |
| `card.gl.posting.rebuild_month` | POST | Card Manager or System Manager; party read | _checked_endpoint_args: permitted_companies(sources, invoice, GL Posting Log) | Rebuilds the draft Purchase / Sales Invoice and its GL Posting Log (builder inserts with ignore_permissions after the gate) |
| `card.governance_workflows.return_for_correction` | POST | CARD transaction doctype only; non-empty reason; write on the record, then Frappe apply_workflow (transition, role, active Workflow) | doc.check_permission(write) (has_card_permission / has_transport_permission / has_diesel_fill_permission) | Returns the document to Draft through its Workflow, stores return_reason; one Info Comment |
| `card.materials.approve_review` | POST | Card Manager or System Manager; Material Request create; read on the review; not a preparer (FR-121) | doc.check_permission(read) (Company User Permission); documents made in the review's company | Inserts draft Material Requests and draft custody Handovers; db_set of the approval; request status |
| `card.materials.close_tool_handover` | POST | write on the custody record; Card Manager or the store side; not the worker; a reason | doc.check_permission(write) (Company User Permission) | Saves the draft handover as Not handed over |
| `card.materials.get_portal_context` | GET | Card Operator, Card Supervisor, Card Manager or System Manager | the session user's own Employee: his machines and his requests | None (read only) |
| `card.materials.make_tool_handover` | POST | Card Manager role; read on the review | review.check_permission(read) (Company User Permission) | Inserts one draft Employee Tool Custody (Handover); links it on the review line |
| `card.materials.pull_requests` | POST | write on the review (draft only) | doc.check_permission(write) (Company User Permission); requests of the review's project | Appends request lines and saves the draft review |
| `card.materials.review_stock` | GET | read on the review; stock shown only with role read on Bin and Warehouse | doc.check_permission(read) (Company User Permission); stock limited to the review's company | None (read only) |
| `card.materials.search_items` | GET | Card Operator, Card Supervisor, Card Manager or System Manager | None: Items are global (catalog rules and Item User Permissions) | None (read only) |
| `card.materials.submit_needs` | POST | portal role; linked Employee; the machine is operated by that Employee (check_requester) | check_requester: the machine must be the session employee's; company from the machine | Inserts and submits one Equipment Needs Request |
| `card.mobile.get_home_context` | GET | has_app_permission; operational KPIs for Card Supervisor, Card Manager or System Manager; no money for any role, Card Manager and System Manager included (DEC-20261128-004) | card.mobile_scope.scoped_rows: read right, permitted companies and Project User Permissions; the Employee User Permission is bypassed on purpose (a reviewer sees every machine, whoever operates it; DEC-20261128-002); empty when another User Permission applies | None (read only) |
| `card.mobile.get_profile` | GET | has_app_permission (portal role, or catalog-only Card User) | None: the session user's own profile | None (read only) |
| `card.mobile.get_session_context` | GET | has_app_permission (portal role, or catalog-only Card User) | None: the session user's own context | None (read only) |
| `card.mobile.set_language` | POST | has_app_permission; own account only; Arabic or English; never the Administrator account | None: the session user's own language | Saves the language of the session user's own User record |
| `card.mobile_daily_log.get_review_actions` | GET | Card Supervisor, Card Manager or System Manager; read on the daily log | doc.check_permission(read) (Company User Permission, FR-131 company scope); a hint only, the approval is checked again on save | None (read only) |
| `card.mobile_daily_log.list_entry_equipment` | GET | Card Supervisor, Card Manager or System Manager; read on Card Equipment | card.mobile_scope.scoped_rows: read right (shares ignored), permitted companies and Project User Permissions; at most 30 rows for a text search; no money | None (read only) |
| `card.mobile_daily_log.list_entry_projects` | GET | Card Supervisor, Card Manager or System Manager; read on Card Equipment | card.mobile_scope.scoped_rows: read right (shares ignored), permitted companies and Project User Permissions; projects and companies of the user's own scope only; no money | None (read only) |
| `card.mobile_daily_log.list_logs_to_review` | GET | Card Supervisor, Card Manager or System Manager; read on Card Daily Log | card.mobile_scope.scoped_rows with the review sets of card.mobile.daily_log_review_scopes: permitted companies and Project User Permissions; no hours, no money | None (read only) |
| `card.mobile_diesel.get_equipment_diesel` | GET | Card Supervisor, Card Manager or System Manager; or a Card Operator for a machine he operates; read on Card Equipment; the standard rate, the deviation and the warning only for Card Manager and System Manager; no money for any role (DEC-20261128-004) | card.mobile_scope.scoped_rows (reviewers: read right, permitted companies, Project User Permissions) or card.materials.operator_equipment (operator: own machine from the day he was put on it, permitted company); Project User Permissions limit the figures and the fill log for every role; another company's machine and an unknown name are refused alike | None (read only) |
| `card.mobile_diesel.list_equipment_fills` | GET | Card Supervisor, Card Manager or System Manager; or a Card Operator for a machine he operates; Card Supervisor reads the fill log through the mobile-only read grant of card.mobile_scope (no DocPerm on Project Diesel Fill, a fixed list of non-money fields); no price, amount or supplier for any role (DEC-20261128-004) | card.mobile_scope.scoped_rows (reviewers: read right, permitted companies, Project User Permissions) or card.materials.operator_equipment (operator: own machine from the day he was put on it, permitted company); Project User Permissions limit the figures and the fill log for every role; another company's machine and an unknown name are refused alike | None (read only) |
| `card.mobile_diesel.register_diesel_fill` | POST | Card Manager or System Manager only (create on Project Diesel Fill, checked by doc.insert); no other role records a fill on mobile (Owner decision DEC-20261129-003 item 5) | card.mobile_scope.scoped_rows on Card Equipment (permitted companies and Project User Permissions); the draft takes the company of the machine and the company checks of the Desk save | Creates one draft Project Diesel Fill (never submitted, no ledger or stock document); a repeat of the same request key returns the same draft (status existing); the answer carries the project notices of the save and no price or amount |
| `card.mobile_docs.delete_doc` | POST | the app gate and a role read on the DocType without an owner restriction (Card Equipment or Card Equipment Assignment only; any other DocType is refused); a Card Operator and an Accounts User are refused; the delete right on that record (System Manager) | the document's own check_permission and its has_permission hook before any change; only fields the user's roles write are applied; the controller rules (identity keys, commercial change reason, unit components, assignment overlap) run unchanged; no ignore_permissions | Deletes one Card Equipment or Card Equipment Assignment |
| `card.mobile_docs.get_doc` | GET | the app gate and a role read on the DocType without an owner restriction (Card Equipment or Card Equipment Assignment only; any other DocType is refused); a Card Operator and an Accounts User are refused | frappe.get_list / frappe.get_doc + check_permission on the DocType: DocPerm, Company and Project User Permissions, the DocType's has_permission and permission_query_conditions hooks; a field above the user's read level is never described or returned | None (read only) |
| `card.mobile_docs.get_doc_form` | GET | the app gate and a role read on the DocType without an owner restriction (Card Equipment or Card Equipment Assignment only; any other DocType is refused); a Card Operator and an Accounts User are refused | the DocType's own meta cut to the user's read levels; the default company only when the user may use exactly one | None (read only) |
| `card.mobile_docs.list_docs` | GET | the app gate and a role read on the DocType without an owner restriction (Card Equipment or Card Equipment Assignment only; any other DocType is refused); a Card Operator and an Accounts User are refused | frappe.get_list / frappe.get_doc + check_permission on the DocType: DocPerm, Company and Project User Permissions, the DocType's has_permission and permission_query_conditions hooks; a field above the user's read level is never described or returned; filters only on the registry's filter fields the user may read | None (read only) |
| `card.mobile_docs.save_doc` | POST | the app gate and a role read on the DocType without an owner restriction (Card Equipment or Card Equipment Assignment only; any other DocType is refused); a Card Operator and an Accounts User are refused; create right for a new record, write right on that record and the write right of every level of a changed field; the version the user saw (modified) for an existing record | the document's own check_permission and its has_permission hook before any change; only fields the user's roles write are applied; the controller rules (identity keys, commercial change reason, unit components, assignment overlap) run unchanged; no ignore_permissions | Inserts or saves one Card Equipment or Card Equipment Assignment |
| `card.mobile_docs.search_link` | GET | the app gate and a role read on the DocType without an owner restriction (Card Equipment or Card Equipment Assignment only; any other DocType is refused); a Card Operator and an Accounts User are refused; the Link field must be one the user may read; the target DocType needs a read right | frappe.get_list on the field's target DocType under the user's own permissions; the target comes from the field, never from the caller; at most 20 rows | None (read only) |
| `card.mobile_maintenance.get_maintenance` | GET | Card Operator (own machine only), Card Supervisor, Card Manager or System Manager; read on the report; no money | doc.check_permission(read): Company User Permission, the report's company scope and the operator row rule; an unknown name answers like another company's | None (read only) |
| `card.mobile_maintenance.get_maintenance_summary` | GET | Card Operator (own machine only), Card Supervisor, Card Manager or System Manager; derived next-service hours only, never a meter reading row; no money | equipment scope first (scoped_rows for a reviewer, own machines for an operator; another company's or an unknown machine is refused alike), then frappe.get_list on the DocType | None (read only) |
| `card.mobile_maintenance.list_maintenance` | GET | Card Operator (own machine only), Card Supervisor, Card Manager or System Manager; server-side paging of at most 50 rows; no money | equipment scope first (as get_maintenance_summary), then frappe.get_list on Card Maintenance Report (DocPerm, Company User Permission, operator row rule); people shown by full name only | None (read only) |
| `card.mobile_maintenance.list_maintenance_equipment` | GET | Card Operator (own machines, Active Employee), Card Supervisor, Card Manager or System Manager; no money | card.mobile_scope.scoped_rows for a reviewer (permitted companies and Project User Permissions); an operator's own machines (card.daily_log._operator_equipment_on); open report counts through frappe.get_list | None (read only) |
| `card.mobile_maintenance.report_maintenance` | POST | Card Operator (own machine only), Card Supervisor, Card Manager or System Manager; create on Card Maintenance Report | equipment scope first; the controller sets company, project, reporter, time and hours on the server and refuses a company the user may not use | Creates one Card Maintenance Report in status Reported (a repeat within ten minutes returns the existing one); no Asset, Asset Repair, stock or GL record |
| `card.mobile_maintenance.set_maintenance_status` | POST | Card Supervisor, Card Manager or System Manager (a Card Operator is refused); write on the report; Under repair by a Card Supervisor or Card Manager, Closed by a Card Manager only and never by the person who reported it (checked again in the controller) | doc.check_permission(read and write): Company User Permission, the report's company scope and the Project User Permission on the stored project | Moves one Card Maintenance Report one step and stamps who and when; never writes an Asset Repair |
| `card.mobile_management.get_management_context` | GET | Card Supervisor, Card Manager or System Manager | Reads the DocType meta only: no record, no company value | None (read only) |
| `card.mobile_management.list_all_equipment` | GET | Card Supervisor, Card Manager or System Manager; read on Card Equipment | card.mobile_scope.scoped_rows: read right (shares ignored), permitted companies and Project User Permissions; the Employee User Permission is bypassed on purpose (every machine, whoever operates it; DEC-20261128-002); empty when another User Permission applies; no money | None (read only) |
| `card.mobile_management.list_monthly_cards` | GET | Card Supervisor, Card Manager or System Manager; read on Card Monthly Card (Card Supervisor: the mobile-only read grant of DEC-20261128-003, no DocPerm, a fixed list of non-money fields, no amount); no amount for any role (DEC-20261128-004) | card.mobile_scope.scoped_rows: read right (shares ignored), permitted companies and Project User Permissions; the Employee User Permission is bypassed on purpose (every machine, whoever operates it; DEC-20261128-002); empty when another User Permission applies | None (read only) |
| `card.mobile_management.list_projects` | GET | Card Supervisor, Card Manager or System Manager; no revenue, cost or result for any role (DEC-20261128-004) | card.mobile_scope.scoped_rows: read right (shares ignored), permitted companies and Project User Permissions; the Employee User Permission is bypassed on purpose (every machine, whoever operates it; DEC-20261128-002); empty when another User Permission applies | None (read only) |
| `card.mobile_monthly_cards.amend_card` | POST | the full monthly cards screen; read and the amend right on the cancelled card, and create (Card Manager, System Manager) | the document's own check_permission and has_card_permission (company of the stored and the sent equipment) before any change; the controller rules (month-end approval, creator-never-approves, approval tier, open-month edits, workflow guards) run unchanged; no ignore_permissions | Inserts one draft card that amends a cancelled card |
| `card.mobile_monthly_cards.delete_card` | POST | the full monthly cards screen; the delete right on that card (System Manager); a draft only | the document's own check_permission and has_card_permission (company of the stored and the sent equipment) before any change; the controller rules (month-end approval, creator-never-approves, approval tier, open-month edits, workflow guards) run unchanged; no ignore_permissions | Deletes one draft card |
| `card.mobile_monthly_cards.get_card` | GET | has_app_permission (a Card portal role, a catalog-only Card User, or a role that reads Card Monthly Card by DocPerm) and a role that reads Card Monthly Card without an owner restriction (the full monthly cards screen); a Card Operator, a Card Supervisor and an Accounts User are refused | frappe.get_list / frappe.get_doc + check_permission on Card Monthly Card: DocPerm, Company and Project User Permissions, has_card_permission hook and field levels as Desk; an amount only for a role that reads permlevel 1 | None (read only) |
| `card.mobile_monthly_cards.get_card_access` | GET | has_app_permission; answers the screen the user gets (full, review, operator) and the role rights of Card Monthly Card; nothing record level | None: no record is read; the answer comes from the user's own roles | None (read only) |
| `card.mobile_monthly_cards.get_new_card_defaults` | GET | the full monthly cards screen and the create right on Card Monthly Card; read on the Card Equipment | Card Equipment check_permission (Company User Permission) and the equipment's company among the user's permitted companies; stop reasons and types of that company only | None (read only) |
| `card.mobile_monthly_cards.list_cards` | GET | has_app_permission (a Card portal role, a catalog-only Card User, or a role that reads Card Monthly Card by DocPerm) and a role that reads Card Monthly Card without an owner restriction (the full monthly cards screen); a Card Operator, a Card Supervisor and an Accounts User are refused | frappe.get_list / frappe.get_doc + check_permission on Card Monthly Card: DocPerm, Company and Project User Permissions, has_card_permission hook and field levels as Desk; an amount only for a role that reads permlevel 1 | None (read only) |
| `card.mobile_monthly_cards.run_workflow_action` | POST | the full monthly cards screen; read on that card; an active Workflow (Frappe's apply_workflow checks the transition and the role); Return for Correction through card.governance_workflows.return_for_correction | the document's own check_permission and has_card_permission (company of the stored and the sent equipment) before any change; the controller rules (month-end approval, creator-never-approves, approval tier, open-month edits, workflow guards) run unchanged; no ignore_permissions | Applies one Workflow action to one card |
| `card.mobile_monthly_cards.save_card` | POST | the full monthly cards screen; create on Card Monthly Card for a new card, write on that card (state draft, or open-month) and the write right of every changed permlevel (Frappe) | the document's own check_permission and has_card_permission (company of the stored and the sent equipment) before any change; the controller rules (month-end approval, creator-never-approves, approval tier, open-month edits, workflow guards) run unchanged; no ignore_permissions | Inserts or saves a draft card, or updates the days, additions/deductions and location of an open-month card |
| `card.mobile_monthly_cards.search_options` | GET | the full monthly cards screen; read on the searched DocType (Card Equipment or Employee only); any other DocType is refused | frappe.get_list under the user's own read right: Company and Employee User Permissions as Desk's link search; at most 20 rows | None (read only) |
| `card.mobile_monthly_cards.submit_card` | POST | the full monthly cards screen; the submit right on that card (Card Manager, System Manager); the controller's month-end, creator-never-approves and approval-tier checks | the document's own check_permission and has_card_permission (company of the stored and the sent equipment) before any change; the controller rules (month-end approval, creator-never-approves, approval tier, open-month edits, workflow guards) run unchanged; no ignore_permissions | Submits (approves) one draft card |
| `card.mobile_my_cards.get_my_card` | GET | a Card portal role and an Active Employee linked to the user | frappe.get_all on Card Monthly Card filtered by name, the user's own Employee as operator, permitted companies and Project User Permissions; a card of another operator or company answers like an unknown name; fixed hours-only field allowlist; no money | None (read only) |
| `card.mobile_my_cards.list_my_cards` | GET | a Card portal role and an Active Employee linked to the user | frappe.get_all on Card Monthly Card with the user's own Employee as operator, permitted companies and Project User Permissions in the query; fixed hours-only field allowlist; no money | None (read only) |
| `card.mobile_notifications.get_unread_count` | GET | has_app_permission (portal role, or catalog-only Card User) | None: counts the session user's own unread Notification Log rows about a Card Daily Log | None (read only) |
| `card.mobile_notifications.list_notifications` | GET | has_app_permission (portal role, or catalog-only Card User) | None: the session user's own Notification Log rows (for_user = session user) about a Card Daily Log; paged on the server; no money | None (read only) |
| `card.mobile_notifications.mark_all_read` | POST | has_app_permission (portal role, or catalog-only Card User) | None: the session user's own unread Notification Log rows about a Card Daily Log; other apps' rows stay unread | Sets read = 1 on the session user's own unread Card notifications |
| `card.mobile_notifications.mark_read` | POST | has_app_permission; the log must be the session user's own (for_user), else Not permitted (also for an unknown name) | for_user = session user in the lookup: another user's notification is refused like an unknown one | Sets read = 1 on one of the session user's own Notification Log rows |
| `card.open_month.approve_open_month_card` | POST | submit on the card; card in the open-month state; month ended (Riyadh); SoD and tier checks | doc.check_permission(submit) on the card (has_card_permission) | Final approval of the open card (state Approved, approval fields); Info Comment |
| `card.open_month.reopen_card` | POST | System Manager; write on the card; month not ended; no posting or financial link | doc.check_permission(write) on the card (has_card_permission) | State Open – month not ended on the same card; approval fields withdrawn; Info Comment |
| `card.open_month.reopen_open_month_cards` | POST | System Manager; per card: write on the card and the reopen rules | frappe.get_list (permitted cards only) and doc.has_permission(write) per card | Dry run by default; reopens permitted cards of the month on their own names; Info Comments |
| `card.tool_custody.confirm` | POST | screen role; submit on the custody record (controller rules on submit) | doc.check_permission(submit) (Company User Permission) | Submits the movement; Handover / Return create and submit a Stock Entry |
| `card.tool_custody.context` | GET | Card Supervisor, Card Manager, Stock Manager or System Manager, and Employee Tool Custody read | None: flags about the session user | None (read only) |
| `card.tool_custody.employee_company` | GET | screen role and Employee Tool Custody read; the employee is in the employee_query scope | query_companies(None, Employee Tool Custody); Employee User Permissions | None (read only) |
| `card.tool_custody.employee_query` | GET | screen role and Employee Tool Custody read | query_companies(filters, Employee Tool Custody); Employee User Permissions | None (read only) |
| `card.tool_custody.item_query` | GET | screen role and Employee Tool Custody read (then Item get_all with ignore_permissions) | None: Items are global masters | None (read only) |
| `card.tool_custody.move` | POST | screen role; create on the new record (check_permission before any read for the worker); insert with the user's own permissions | has_custody_permission: the companies of the employee and the receiving employee (FR-129) | Inserts one draft Employee Tool Custody |
| `card.tool_custody.store_query` | GET | screen role and Employee Tool Custody read | query_companies(filters, Employee Tool Custody); Warehouse User Permissions | None (read only) |
| `card.tool_custody.view` | GET | screen role and Employee Tool Custody read | frappe.get_list on Employee Tool Custody (Company User Permission) | None (read only) |
<!-- endpoint-matrix:end -->

## Negative tests

`card/tests/test_bola_matrix.py` builds a second company B with its own project, equipment, card, transport,
diesel fill, review, custody records, invoice, journal entry, asset, employees and store, and generates per endpoint:

- `test_cross_company__*`: a company-A user with the endpoint's roles aims it at company B. The call is refused with
  `PermissionError`, or it answers without any company-B value (for lists, options and totals); nothing is written.
  Where the answer is a list, an Administrator control call proves the probe would see the company-B value.
- `test_role_refused__*`: users without the endpoint's role (no role at all, and near-miss roles) are refused;
  nothing is written.
- `test_read_makes_no_write__*` (read endpoints): an allowed company-A call runs no write query and changes no row
  count or `modified` value of the watched tables.
- `test_rest_create_other_company__*`: Frappe's own insert (`frappe.client.insert`, also with `docstatus` 1, which
  inserts and submits in one call) on the CARD DocTypes whose company the server sets in `validate`: refused with
  `PermissionError`, no record or Stock Entry added, and the refusal names no company-B value (no custody balance);
  the same user then creates the company-A record (positive control).
- `test_allowed_on_own_company__*` (a representative set of writing endpoints): the same company-A user succeeds on
  company A.
- `test_draft_cannot_be_moved_to_other_company`: a company-A draft re-pointed to company B (custody employee, request
  equipment, review project) is refused on save.
- `test_server_set_company_doctypes_check_the_company`: every non-child CARD DocType with a read-only (server-set)
  `company` field has a `has_permission` hook or a REST create probe.

## Fixed in this change (FR-129 security fix)

The first version of this suite found that a user limited to company A could create, and with `docstatus` 1 also
submit, records in company B:

| Path | Before the fix |
|---|---|
| `card.tool_custody.move` and `frappe.client.insert` on Employee Tool Custody | A company-A Card Supervisor created a Transfer for two company-B employees; the insert response returned the record (and `may_confirm`). With `docstatus` 1 a Loss was created and submitted in company B, its draft Material Issue made with `ignore_permissions` (`_make_stock_entry`), changing B's custody balances; a Loss above the balance answered with B's balance ("B1 holds 2 of ..."). |
| `frappe.client.insert` on Equipment Needs Request | A draft (or, with `docstatus` 1, submitted) request for a company-B machine and its operator. |
| `frappe.client.insert` on Equipment Needs Review | A draft review on a company-B project. |

Cause: Frappe checks create (and submit) on the values the client sends: `company` empty, the user's default
company filled in by Frappe for a new document, or whatever was sent. `validate` then set the real company from the
employee, equipment or project, as found for Card Monthly Card (D2) and Equipment Transport (D3) before their hooks.

Fix: record-level hooks that decide on the company the server will set, for every path (read, create, insert with
`docstatus` 1, save, submit, cancel):

- `employee_tool_custody.py` `has_custody_permission`: after the existing delete rule, the stored company (saved
  record) and the companies of `employee` and `to_employee`; the company sent only when no employee is set.
- `card/materials.py` `needs_request_permission`: the same check (stored company plus the equipment's company) before
  the operator rule.
- `equipment_needs_review.py` `has_review_permission` (new, registered in `card/hooks.py`): stored company plus the
  project's company.
- `card.tool_custody.move` checks create on the new record before it reads anything for the worker (defence in depth;
  the custody record's own rule, because the screen roles hold no Employee read).

A user without a company restriction (no Company User Permission, or one that covers every company) is not affected.

## `ignore_permissions` sites

`IGNORE_PERMISSIONS_ALLOWED` in the test module lists every `ignore_permissions=True`,
`.ignore_permissions = True` and `flags["ignore_permissions"] = True` in production code (`card/`, tests and patches excluded) per file and function, with
its count and a one-line reason; `test_ignore_permissions_sites_are_allowed` fails on any new or moved site. The
sites without their own check in the same function are proven to sit behind Frappe's permission check:

| Site | Reached from | Test |
|---|---|---|
| `card/transfer.py` `_apply_row_transfer`, `reverse_transfer` (assignment close / open / delete / reopen) | Equipment Transport submit / cancel | `test_transport_cannot_move_other_company_equipment`: a user of company B cannot submit or cancel a company-A transport, nor insert a transport (company B or empty) with company-A equipment; the equipment's assignments are unchanged |
| `card/card/doctype/employee_tool_custody/employee_tool_custody.py` `_make_stock_entry` (Loss / Damage draft Material Issue), `on_cancel` (draft entry deletion) | Employee Tool Custody submit / cancel, including `frappe.client.insert` with `docstatus` 1 | Before the FR-129 fix a company-A user reached `_make_stock_entry` for company B by inserting a submitted Loss (see above); now `has_custody_permission` refuses it first: `test_rest_create_other_company__employee_tool_custody_loss_submitted`, `..._loss_over_balance`, `test_loss_entry_needs_the_custody_rights_of_its_company` (a user of company A cannot submit or cancel a company-B Loss; a role without submit is refused on its own company's Loss; no Stock Entry added or deleted) |
| `card/api.py` `_sync_registry_row` | `CardMonthlyCard._sync_supplier` / `_sync_customer` (card submit / cancel); `card.api.refresh_supplier` / `refresh_customer` (the recompute loop; System Manager only); the rename hooks below | `test_registry_sync_needs_the_card_rights_of_its_company`; `test_role_refused__api_refresh_supplier` / `_customer` |
| `card/party_registry.py` `before_rename`, `after_rename` | Supplier / Customer rename and merge | `test_supplier_rename_without_write_is_refused` |

Note on `before_rename`: Frappe runs a DocType's `before_rename` hooks before its own rename permission check
(`frappe/model/rename_doc.py` `rename_doc` calls `run_method("before_rename")`, then `validate_rename`). On a merge
CARD's hook therefore deletes the merged party's registry row before a user without Supplier write is refused; the
refusal rolls the request back and the row returns (the test models that rollback with a savepoint). Nothing
persists, but the hook writes before the check.

## Other observations

- `card.api.refresh_supplier` / `refresh_customer`: gated by the System Manager role only. The registries have no
  company field and store no figures, so there is no company scope to apply.
- `card.tool_custody.item_query` reads Item with `ignore_permissions=True` after its screen-role gate (Items are
  global; the screen roles hold no Item DocPerm). Existing, documented in the function.
- `card.gl.posting.rebuild_month` / `post_month`: the builder inserts invoices with `ignore_permissions` after the
  endpoint's company gate (`_checked_endpoint_args`), which the tests cover.
- Number cards, the dashboard chart source and the Autocomplete sources accept POST although they only read,
  because the Frappe widgets post; their no-write tests cover them like the GET endpoints.
