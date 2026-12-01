---
title: "API endpoints"
description: "Every whitelisted CARD API method with its HTTP methods and arguments."
editUrl: false
sidebar:
  order: 3
---

:::note
This page is generated from the CARD source code on every build. Edit the code, not this page. It follows the main branch, so it can describe changes that are merged but not released yet; see What's new.
:::

| Module | API endpoints |
|---|---|
| [`card.api`](#card-api) | 12 |
| [`card.approval_period`](#card-approval-period) | 1 |
| [`card.cancel_reason`](#card-cancel-reason) | 1 |
| [`card.card.dashboard_chart_source.card_monthly_values.card_monthly_values`](#card-card-dashboard-chart-source-card-monthly-values-card-monthly-values) | 1 |
| [`card.card.doctype.card_equipment.card_equipment`](#card-card-doctype-card-equipment-card-equipment) | 5 |
| [`card.card.doctype.card_monthly_card.card_monthly_card`](#card-card-doctype-card-monthly-card-card-monthly-card) | 3 |
| [`card.card.doctype.card_settings.card_settings`](#card-card-doctype-card-settings-card-settings) | 2 |
| [`card.card.doctype.equipment_transport.equipment_transport`](#card-card-doctype-equipment-transport-equipment-transport) | 3 |
| [`card.card.doctype.project_diesel_fill.project_diesel_fill`](#card-card-doctype-project-diesel-fill-project-diesel-fill) | 5 |
| [`card.card.report.equipment_customer_statement.statement_pdf`](#card-card-report-equipment-customer-statement-statement-pdf) | 1 |
| [`card.card.report.equipment_supplier_statement.statement_pdf`](#card-card-report-equipment-supplier-statement-statement-pdf) | 1 |
| [`card.card_value`](#card-card-value) | 6 |
| [`card.cash_disbursement`](#card-cash-disbursement) | 8 |
| [`card.catalog`](#card-catalog) | 2 |
| [`card.daily_log_generation`](#card-daily-log-generation) | 1 |
| [`card.diesel`](#card-diesel) | 1 |
| [`card.diesel_reconciliation`](#card-diesel-reconciliation) | 1 |
| [`card.fitment`](#card-fitment) | 2 |
| [`card.gl.integrity`](#card-gl-integrity) | 6 |
| [`card.gl.journal_link`](#card-gl-journal-link) | 1 |
| [`card.gl.period_run`](#card-gl-period-run) | 2 |
| [`card.gl.posting`](#card-gl-posting) | 5 |
| [`card.governance_workflows`](#card-governance-workflows) | 1 |
| [`card.materials`](#card-materials) | 8 |
| [`card.mobile`](#card-mobile) | 4 |
| [`card.mobile_daily_log`](#card-mobile-daily-log) | 4 |
| [`card.mobile_diesel`](#card-mobile-diesel) | 3 |
| [`card.mobile_docs`](#card-mobile-docs) | 6 |
| [`card.mobile_maintenance`](#card-mobile-maintenance) | 6 |
| [`card.mobile_management`](#card-mobile-management) | 4 |
| [`card.mobile_monthly_cards`](#card-mobile-monthly-cards) | 10 |
| [`card.mobile_my_cards`](#card-mobile-my-cards) | 2 |
| [`card.mobile_notifications`](#card-mobile-notifications) | 4 |
| [`card.mobile_transport`](#card-mobile-transport) | 4 |
| [`card.open_month`](#card-open-month) | 3 |
| [`card.tool_custody`](#card-tool-custody) | 8 |


<h2 id="card-api"><code>card.api</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.api.party_figures` | GET | `party_type: str`<br/>`party: str` |
| `card.api.refresh_supplier` | POST | `supplier: str \| None = None` |
| `card.api.card_suppliers_query` | GET | `doctype: str`<br/>`txt: str`<br/>`searchfield: str`<br/>`start: int`<br/>`page_len: int`<br/>`filters: dict` |
| `card.api.refresh_customer` | POST | `customer: str \| None = None` |
| `card.api.card_customers_query` | GET | `doctype: str`<br/>`txt: str`<br/>`searchfield: str`<br/>`start: int`<br/>`page_len: int`<br/>`filters: dict` |
| `card.api.card_project_options` | GET, POST | `txt: str \| None = None`<br/>`company: str \| None = None` |
| `card.api.report_defaults` | GET | none |
| `card.api.card_company_options` | GET, POST | `txt: str \| None = None` |
| `card.api.get_only_company` | GET | none |
| `card.api.get_asset_prefill` | GET | `asset: str` |
| `card.api.create_equipment_from_asset` | POST | `asset: str`<br/>`ownership: str = 'ملك'`<br/>`save: int \| str = 0` |
| `card.api.available_assets_query` | GET | `doctype: str`<br/>`txt: str`<br/>`searchfield: str`<br/>`start: int`<br/>`page_len: int`<br/>`filters: dict` |

- `party_figures` — Per-company figures of one registry party (supplier net / customer accrued = customer net), for the companies the caller may see only.
- `refresh_supplier` — Refresh one supplier, or all suppliers with submitted non-owned cards. Ported from Server Script "Card Equipment Supplier - Refresh" v1.1. System Manager only.
- `card_suppliers_query` — Link-filter query for the supplier reports: rows of the CARD supplier registry (Card Equipment Supplier, named by the supplier) with at least one Card Monthly Card in a company the user may see (drafts + submitted; cancelled excluded). The filter links to the registry — readable by every report role — because Frappe validates report Link filter values against the user's own permissions, and operational roles cannot read Supplier.
- `refresh_customer` — Refresh one customer, or all customers with submitted billing cards. Mirror of refresh_supplier. System Manager only.
- `card_customers_query` — Link-filter query for the customer reports: rows of the CARD customer registry (Card Equipment Customer, named by the customer) with at least one Card Monthly Card in a company the user may see — the owner's "customers with at least one card" rule. Links to the registry for the same reason as card_suppliers_query.
- `card_project_options` — Options for the reports' Project filter (an Autocomplete, not a Link: Frappe validates report Link filter values against the user's own permissions, and operational roles cannot read Project). Projects of the companies the user may see; the reports scope their rows by company too.
- `report_defaults` — Report filter defaults for any report role (Card Settings itself is not readable by Card User).
- `card_company_options` — Options for the reports' Company filter: the companies the user may see. An Autocomplete rather than a Link — Frappe checks Link filter values for read before select and posts a permission message for every operational user; each report validates the company server-side (resolve_company).
- `get_only_company` — The company a new CARD form takes when the user may see exactly one; else None. frappe already fills the user's default company; this covers a site with one company and no default. The field stays editable.
- `get_asset_prefill` — Values the equipment form fills from the chosen Asset (read only).
- `create_equipment_from_asset` — A Card Equipment prefilled from a submitted ERPNext Asset (maintenance plan M1: minimum input).
- `available_assets_query` — Link-filter query for Card Equipment.الأصل_في_erpnext: submitted Assets of the given company that are not Scrapped/Sold and not already linked to a Card Equipment. Only for users who may create or edit Card Equipment and may read Assets (linking needs Asset read, see CardEquipment.validate_asset_link), within the companies they may see for Card Equipment. frappe.get_list applies the Asset permissions and User Permissions.


<h2 id="card-approval-period"><code>card.approval_period</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.approval_period.get_approval_eligibility` | GET | `name: str` |

- `get_approval_eligibility` — Read-only: whether the card may be approved now and its earliest approval date (the form shows this; the rule itself is always enforced on the server).


<h2 id="card-cancel-reason"><code>card.cancel_reason</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.cancel_reason.cancel_with_reason` | POST | `doctype: str`<br/>`name: str`<br/>`reason: str \| None = None` |

- `cancel_with_reason` — The form's Cancel: store the reason and cancel the stored document in one request (a refused cancel rolls the reason back with it). Frappe's own cancel permission and the doctype's has_permission hook (company isolation) decide who may cancel.


<h2 id="card-card-dashboard-chart-source-card-monthly-values-card-monthly-values"><code>card.card.dashboard_chart_source.card_monthly_values.card_monthly_values</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.card.dashboard_chart_source.card_monthly_values.card_monthly_values.get` | POST | `chart_name: str \| None = None`<br/>`chart: str \| dict \| None = None`<br/>`no_cache: bool \| int \| str \| None = None`<br/>`filters: str \| dict \| list \| None = None`<br/>`from_date: str \| None = None`<br/>`to_date: str \| None = None`<br/>`timespan: str \| None = None`<br/>`time_interval: str \| None = None`<br/>`heatmap_year: str \| int \| None = None`<br/>`refresh: bool \| int \| str \| None = None` |


<h2 id="card-card-doctype-card-equipment-card-equipment"><code>card.card.doctype.card_equipment.card_equipment</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.card.doctype.card_equipment.card_equipment.get_unit_integrity_issues` | GET | `company: str \| None = None` |
| `card.card.doctype.card_equipment.card_equipment.resync_unit_component_flag` | POST | `equipment: str` |
| `card.card.doctype.card_equipment.card_equipment.get_shift_heatmap` | GET | `name: str` |
| `card.card.doctype.card_equipment.card_equipment.replace_component` | POST | `unit: str`<br/>`component: str`<br/>`new_component: str`<br/>`date: str`<br/>`reason: str \| None = None` |
| `card.card.doctype.card_equipment.card_equipment.move_component` | POST | `unit: str`<br/>`component: str`<br/>`target_unit: str`<br/>`date: str`<br/>`reason: str \| None = None` |

- `get_unit_integrity_issues` — Existing records that break the owned-only unit rule or whose unit-component flag does not match the component tables, for the equipment the user may read (Company User Permissions apply). Read-only; nothing is changed.
- `resync_unit_component_flag` — Set one equipment's unit-component flag to the value its component rows give (for a flag the migration kept because it was ambiguous). Card Manager level: the flag is permission level 1, like the components table.
- `get_shift_heatmap` — Per-shift daily operating hours, so two-shift equipment can show the day (نهاري) and night (ليلي) activity as two separate heatmaps with distinct palettes. Mirrors get_timeline_data but also groups by the card's shift. Returns {"day": {ts: hours}, "night": {ts: hours}, "has_night": bool}.
- `replace_component` — From `date`, `new_component` takes the place of `component` in `unit`.
- `move_component` — From `date`, `component` leaves `unit` and works in `target_unit` (same project).


<h2 id="card-card-doctype-card-monthly-card-card-monthly-card"><code>card.card.doctype.card_monthly_card.card_monthly_card</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.card.doctype.card_monthly_card.card_monthly_card.get_standard_month_hours` | GET | none |
| `card.card.doctype.card_monthly_card.card_monthly_card.get_card_context` | GET | `equipment: str`<br/>`month: str`<br/>`year: str`<br/>`project: str \| None = None` |
| `card.card.doctype.card_monthly_card.card_monthly_card.get_adjustment_type_names` | GET | `company: str \| None = None` |

- `get_standard_month_hours` — The standard month hours a per-month rate is spread over (Card Settings), so the card form prices exactly as the server does. Read-only; any user who can read monthly cards.
- `get_card_context` — V3.0.0: what the card form fills in by itself once equipment, month and year are picked — the projects the approved transports put the equipment on that month, and the days it was on the chosen (or only) project. Read-only.
- `get_adjustment_type_names` — For a new card that has no onload yet: the enabled addition/deduction type names of ``company``. Read-only. Needs create or write on Monthly Cards and a company the user may use for them. No company: none.


<h2 id="card-card-doctype-card-settings-card-settings"><code>card.card.doctype.card_settings.card_settings</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.card.doctype.card_settings.card_settings.getdoc` | GET, POST | `doctype: str`<br/>`name: str \| int` |
| `card.card.doctype.card_settings.card_settings.get_docinfo` | GET, POST | `doc: Document \| dict \| str \| None = None`<br/>`doctype: str \| None = None`<br/>`name: str \| int \| None = None` |

- `getdoc` — Override of ``frappe.desk.form.load.getdoc``: calls the previous override in the hook chain (or Frappe's method), then removes from the Card Settings timeline of a company-restricted user every row of another company.
- `get_docinfo` — Override of ``frappe.desk.form.load.get_docinfo``: as ``getdoc``.


<h2 id="card-card-doctype-equipment-transport-equipment-transport"><code>card.card.doctype.equipment_transport.equipment_transport</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.card.doctype.equipment_transport.equipment_transport.get_equipment_location` | GET | `equipment: str` |
| `card.card.doctype.equipment_transport.equipment_transport.record_financial_decision` | POST | `transport: str`<br/>`decision: str`<br/>`customer: str \| None = None`<br/>`billing_project: str \| None = None`<br/>`billing_amount: float \| None = None`<br/>`billing_mode: str \| None = None`<br/>`billing_reference: str \| None = None`<br/>`billing_document: str \| None = None`<br/>`absorption_reason: str \| None = None`<br/>`recovery_mode: str \| None = None`<br/>`recovery_amount: float \| None = None`<br/>`note: str \| None = None`<br/>`confirmed: int \| str = 0` |
| `card.card.doctype.equipment_transport.equipment_transport.billing_customer` | GET | `transport: str`<br/>`project: str \| None = None` |

- `get_equipment_location` — The current place of one machine, shown in the transport form as soon as it is picked.
- `record_financial_decision` — P1-2 (Owner D3/D4/D6/D7/D8, 2026-10-31): an Accounts Manager records the financial decision of a submitted transport whose cost the customer or the equipment supplier bears — bill the customer (agreed amount, authorization), the company absorbs it (documented reason), recover it from the equipment supplier, or reject it. Separation of duties: never the transport's creator, editor or submitter (nor those of the transport it amends). The decision is only recorded: customer billing, supplier recovery and absorption postings stay disabled until the accountant and the tax adviser decide.
- `billing_customer` — The billing project suggested for a transport's financial decision (its destination project, when that project names a customer) or the customer of the project the accountant picks — read only, for an Accounts Manager who may read the transport; the project must belong to the transport's company. The accountant confirms both before the decision is recorded.


<h2 id="card-card-doctype-project-diesel-fill-project-diesel-fill"><code>card.card.doctype.project_diesel_fill.project_diesel_fill</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.card.doctype.project_diesel_fill.project_diesel_fill.get_supplier_editable` | GET | none |
| `card.card.doctype.project_diesel_fill.project_diesel_fill.fill_link_query` | GET | `doctype: str`<br/>`txt: str`<br/>`searchfield: str`<br/>`start: int`<br/>`page_len: int`<br/>`filters: str \| dict \| None = None` |
| `card.card.doctype.project_diesel_fill.project_diesel_fill.get_diesel_price_context` | GET | `company: str \| None = None`<br/>`date: str \| None = None` |
| `card.card.doctype.project_diesel_fill.project_diesel_fill.use_company_price` | POST | `name: str`<br/>`reason: str \| None = None` |
| `card.card.doctype.project_diesel_fill.project_diesel_fill.remove_price_exception` | POST | `name: str`<br/>`reason: str \| None = None` |

- `get_supplier_editable` — Whether the fill form lets the current user change the diesel supplier (read only). Fill users cannot read Card Settings, so only this yes/no leaves the server.
- `fill_link_query` — Link search of the diesel fill form for Project, Cost Center and Supplier (read only).
- `get_diesel_price_context` — What the fill form needs before saving (read only): the company price on the fill date (today when empty) and whether the current user may grant a price exception. Fill users cannot read Card Settings.
- `use_company_price` — Explicit choice on a draft without an exception (the form offers it on Needs Review drafts): replace its price with the current company price. Owner 2026-10-20: changing a saved draft's price needs the exception role, a reason and an audit.
- `remove_price_exception` — End the price exception of a saved draft: it returns to the current company price. Owner 2026-10-20: needs the exception role and a written reason; audited like every price change.


<h2 id="card-card-report-equipment-customer-statement-statement-pdf"><code>card.card.report.equipment_customer_statement.statement_pdf</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.card.report.equipment_customer_statement.statement_pdf.download_pdf` | POST | `filters: str \| dict \| None = None` |

- `download_pdf` — Send the statement as a PDF file (Chrome generator). Same permissions as running and printing the report; the company is checked by the report.


<h2 id="card-card-report-equipment-supplier-statement-statement-pdf"><code>card.card.report.equipment_supplier_statement.statement_pdf</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.card.report.equipment_supplier_statement.statement_pdf.download_pdf` | POST | `filters: str \| dict \| None = None` |

- `download_pdf` — Send the statement as a PDF file (Chrome generator). Same permissions as running and printing the report; the company is checked by the report.


<h2 id="card-card-value"><code>card.card_value</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.card_value.supplier_cost_last_month` | POST | `filters: str \| dict \| list \| None = None` |
| `card.card_value.customer_value_last_month` | POST | `filters: str \| dict \| list \| None = None` |
| `card.card_value.internal_value_last_month` | POST | `filters: str \| dict \| list \| None = None` |
| `card.card_value.cards_without_internal_rate_last_month` | POST | `filters: str \| dict \| list \| None = None` |
| `card.card_value.hours_without_internal_rate_last_month` | POST | `filters: str \| dict \| list \| None = None` |
| `card.card_value.loads_last_month` | POST | `filters: str \| dict \| list \| None = None` |

- `loads_last_month` — The loads of last month on the submitted per-m³ cards, company-scoped like the other monthly values. total_loads is permlevel 0 (a count, not money), so every user who can read the card sees the number. Permission-checked read; drafts are not counted.


<h2 id="card-cash-disbursement"><code>card.cash_disbursement</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.cash_disbursement.request_cash_disbursement` | POST | `card: str`<br/>`row: str`<br/>`payment_date: str`<br/>`evidence: str` |
| `card.cash_disbursement.approve_cash_disbursement` | POST | `name: str` |
| `card.cash_disbursement.queue_posting` | POST | `name: str` |
| `card.cash_disbursement.request_cancellation` | POST | `name: str`<br/>`reason: str` |
| `card.cash_disbursement.request_replacement` | POST | `name: str`<br/>`reason: str`<br/>`payment_date: str`<br/>`evidence: str` |
| `card.cash_disbursement.run_posting_queue` | POST | `limit: int = 20` |
| `card.cash_disbursement.get_cash_row_status` | GET | `card: str` |
| `card.cash_disbursement.get_cash_disbursements` | GET | `card: str` |

- `request_cash_disbursement` — Record a Pending cash payment for a flagged row of a Draft card (the requester is the record owner).
- `approve_cash_disbursement` — Explicit approval by a Card Manager who is not the requester.
- `queue_posting` — Claim an Approved cash payment for the accounting executor (Approved -> Posting, under a row lock). Creates no accounting entry. Returns the Journal Entry when the payment is already Posted.
- `request_cancellation` — Record the reason for cancelling a posted cash payment. ERPNext's own Journal Entry cancellation (a human action) is then allowed; without this request the linked entry cannot be cancelled. The payment is not reversed, reposted or replaced here, and a replacement needs its own request and approval. An Approved or Posting Failed payment that has no Journal Entry is cancelled directly with the reason (nothing to cancel in ERPNext); a payment in Posting is refused.
- `request_replacement` — A correction after cancellation: a new Pending payment for the same flagged row, linked to the cancelled one (``replaces``) and carrying the mandatory reason. It needs its own approval by a different Card Manager (approve_cash_ disbursement refuses the requester). The cancelled payment and its Journal Entry stay as they are; nothing is posted by this call, so a click creates no ledger effect.
- `run_posting_queue` — The accounting executor's dispatch, run by the dedicated service identity.
- `get_cash_row_status` — The display state of every cash row of one card, keyed by the child row name, for the table of the Monthly Card. The caller must be permitted to read the card. Read only.
- `get_cash_disbursements` — Read-only status of the cash payments of one card, for the card's form. The caller must be permitted to read the card (its company). Each entry carries the posting status, the reconciliation status (kept separate), the cancellation state and whether a replacement is pending.


<h2 id="card-catalog"><code>card.catalog</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.catalog.search` | GET | `txt: str \| None = None`<br/>`item_group: str \| None = None`<br/>`brand: str \| None = None`<br/>`start: int = 0`<br/>`page_length: int = PAGE_LENGTH`<br/>`equipment: str \| None = None`<br/>`fits: int = 0` |
| `card.catalog.filter_options` | GET | `kind: str`<br/>`txt: str \| None = None`<br/>`start: int = 0`<br/>`page_length: int = PAGE_LENGTH` |

- `search` — One page of the catalogue for the search text (item code, item name, barcode, OEM number) and the filters (item group with its sub-groups, brand). ``has_more`` says whether another page exists; no total count is given. With ``equipment`` (phase 2b) every item carries its ``fit`` for that machine; ``fits`` lists only the items Confirmed for it (machine or model).
- `filter_options` — Values for the Item Group or Brand filter, searched and paged on the server, read with the user's rights (the restricted read for Card portal roles). Item Group names are translated by Frappe, so they are matched by name or by their translation.


<h2 id="card-daily-log-generation"><code>card.daily_log_generation</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.daily_log_generation.generate_monthly_cards` | POST | `company: str`<br/>`project: str`<br/>`month: str`<br/>`equipment: str \| None = None` |

- `generate_monthly_cards` — Create or update the draft monthly cards of one company, project and month (optionally one equipment) from the Approved daily logs. Never submits a card and never changes a submitted one (module docstring).


<h2 id="card-diesel"><code>card.diesel</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.diesel.get_card_diesel` | GET | `card: str` |

- `get_card_diesel` — Diesel allocated to one Card Monthly Card's equipment for its project + month, with its recorded (direct fill) and estimated (hours split) parts. Display only; it is NEVER written back and NEVER affects net_amount.


<h2 id="card-diesel-reconciliation"><code>card.diesel_reconciliation</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.diesel_reconciliation.diesel_supplier_options` | GET | `txt: str \| None = None`<br/>`company: str \| None = None` |

- `diesel_supplier_options` — Options for the report's supplier filter: suppliers of diesel sessions the user may read, in the companies the user may see for both doctypes (a list, not a Link to the Supplier master: report Link filters are checked against the user's own permissions).


<h2 id="card-fitment"><code>card.fitment</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.fitment.fit_for` | GET | `equipment: str`<br/>`items: str \| list` |
| `card.fitment.machines` | GET | `txt: str \| None = None`<br/>`start: int = 0` |

- `fit_for` — The fit of up to 50 Items for one machine (the inline item picker of Card Mobile).
- `machines` — Machines the caller may look up in the catalog: a Desk reader's own list (his DocPerms and User Permissions apply), or an operator's own machines. Searched and paged on the server.


<h2 id="card-gl-integrity"><code>card.gl.integrity</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.gl.integrity.accept_correction` | POST | `invoice_doctype: str`<br/>`invoice: str`<br/>`reason: str` |
| `card.gl.integrity.link_supplier_invoice` | POST | `invoice: str`<br/>`sources: str \| list`<br/>`reason: str \| None = None`<br/>`accept_difference: int \| str = 0` |
| `card.gl.integrity.link_customer_invoice` | POST | `invoice: str`<br/>`cards: str \| list`<br/>`reason: str \| None = None` |
| `card.gl.integrity.unlink_customer_invoice` | POST | `invoice: str`<br/>`reason: str \| None = None` |
| `card.gl.integrity.unlinked_customer_invoice_candidates` | GET | `company: str`<br/>`limit_start: int \| str = 0`<br/>`limit_page_length: int \| str = 50` |
| `card.gl.integrity.customer_invoice_link_info` | GET | `invoice: str`<br/>`with_cards: int \| str = 0` |

- `accept_correction` — An Accounts Manager accepts a corrected cost center / account on a CARD draft. Only those fields may differ; the acceptance is tied to the exact invoice content (any later edit needs a new acceptance).
- `link_supplier_invoice` — Record that an existing supplier Purchase Invoice (booked by hand) already pays for these CARD sources. Nothing is reposted and the invoice is not changed: a Linked GL Posting Log reserves the sources so CARD never builds them again, and the sources show the invoice once it is submitted.
- `link_customer_invoice` — Record that a submitted Sales Invoice, booked by hand in ERPNext, already bills these customer monthly cards. The customer mirror of ``link_supplier_invoice``: a Linked GL Posting Log holds the cards, so CARD never builds them again, and each card gets its customer invoice link. Nothing is posted; the invoice, the card amounts and the ledger are not changed.
- `unlink_customer_invoice` — Remove a wrong link between a customer Sales Invoice and its monthly cards (the undo of ``link_customer_invoice``), for a company that cannot cancel a submitted Sales Invoice (ZATCA). Nothing is posted, cancelled, amended or deleted; the Sales Invoice, the card amounts and the ledger are not changed.
- `unlinked_customer_invoice_candidates` — Read only: the submitted Sales Invoices of ``company`` that CARD did not build and that are not linked (no active GL Posting Log), for every customer that has customer-billing cards; with each one, the customer's unlinked approved cards on the invoice's projects, and whether a tested set of them totals the invoice net for each project (``match`` = "exact" or "none"). Returns, debit notes, opening invoices and invoices with a submitted credit note are left out. Newest first, ``limit_page_length`` invoices per call (at most 200), at most 100 cards per invoice (``more_cards`` says that there are more). It writes nothing and links nothing.
- `customer_invoice_link_info` — Read only: what the Desk buttons "Link to monthly cards" and "Remove link to monthly cards" of a submitted Sales Invoice show. ``linked`` says whether an active GL Posting Log holds the invoice (``log``, ``origin`` Linked or Built, and its cards in ``linked_cards``). An invoice that is not linked and that the link accepts (``eligible``) gets ``card_count``: how many unlinked approved cards of its customer are on its projects, as the candidates list reads them. With ``with_cards`` set, ``cards`` lists them, newest month first, at most 100 (``more_cards`` is true when ``card_count`` is larger); without it ``cards`` is empty, so the form asks for a smaller response on every refresh (the candidate query still runs, to count) and reads the list only when the dialog opens. ``net_total`` is the invoice net before VAT in the company currency.


<h2 id="card-gl-journal-link"><code>card.gl.journal_link</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.gl.journal_link.link_accrual_journal` | POST | `journal_entry: str`<br/>`cards: str \| list`<br/>`reason: str \| None = None`<br/>`accept_difference: int \| str = 0` |

- `link_accrual_journal` — Record that a submitted supplier accrual Journal Entry already recognised these submitted supplier monthly cards. Returns the GL Posting Log name.


<h2 id="card-gl-period-run"><code>card.gl.period_run</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.gl.period_run.build_run` | POST | `company: str`<br/>`month: str`<br/>`year: str` |
| `card.gl.period_run.period_run_status` | GET | `company: str`<br/>`month: str`<br/>`year: str` |

- `build_run` — Build (or rebuild) the draft period run of a company-month and return its name. A draft is saved again, which rebuilds its snapshot; a new run amends the latest cancelled run of the month, so its version and its preparers follow on. Card Manager or System Manager; Frappe's create/write permission and the company scope apply (no permission is skipped).
- `period_run_status` — The active run of a company-month and whether it is current and validly approved. Reads only (it rebuilds the live snapshot on each call). The totals are returned only to a user who may read the run's amounts (permlevel 1).


<h2 id="card-gl-posting"><code>card.gl.posting</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.gl.posting.rebuild_month` | POST | `company: str`<br/>`party_type: str`<br/>`party: str`<br/>`month: str`<br/>`year: str`<br/>`reviewed_invoices: str \| list \| None = None` |
| `card.gl.posting.post_month` | POST | `company: str`<br/>`party_type: str`<br/>`party: str`<br/>`month: str`<br/>`year: str`<br/>`reviewed_invoices: str \| list \| None = None` |
| `card.gl.posting.posting_month_parties` | GET | `company: str`<br/>`month: str`<br/>`year: str` |
| `card.gl.posting.preview_month` | GET | `company: str`<br/>`party_type: str`<br/>`party: str`<br/>`month: str`<br/>`year: str` |
| `card.gl.posting.posting_period_run` | GET | `company: str`<br/>`month: str`<br/>`year: str` |

- `rebuild_month` — Desk entry point for rebuilding a draft posting after late documents.
- `post_month` — Desk entry point (S4 wires the button). Card Manager / System Manager only. reviewed_invoices: supplier invoices an accountant declares unrelated (P0).
- `posting_month_parties` — Posting screen: the parties of the month with their posting status. Read only. Each side is listed only when the caller may build that side's postings.
- `preview_month` — Posting screen: the lines the next post (or rebuild) would create. Read only — nothing is inserted, saved, reserved or logged; post_month / rebuild_month write.
- `posting_period_run` — Posting screen: whether the company requires an approved period run before posting, the state of the month's run and why posting is refused. Read only (it rebuilds the run's live snapshot); no amounts. The same role and company checks as the party list.


<h2 id="card-governance-workflows"><code>card.governance_workflows</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.governance_workflows.return_for_correction` | POST | `doctype: str`<br/>`name: str`<br/>`reason: str \| None = None` |

- `return_for_correction` — The form's "Return for Correction": apply the Workflow action with its mandatory reason in one request. Frappe's ``apply_workflow`` checks the transition, the role and the document permission.


<h2 id="card-materials"><code>card.materials</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.materials.review_stock` | GET | `review: str` |
| `card.materials.pull_requests` | POST | `review: str` |
| `card.materials.approve_review` | POST | `review: str` |
| `card.materials.close_tool_handover` | POST | `custody: str`<br/>`reason: str` |
| `card.materials.make_tool_handover` | POST | `review_item: str` |
| `card.materials.get_portal_context` | GET | none |
| `card.materials.search_items` | GET | `txt: str \| None = None` |
| `card.materials.submit_needs` | POST | `equipment: str`<br/>`items: str \| list`<br/>`notes: str \| None = None` |

- `review_stock` — Stock hint per review line, read live with the reader's rights. The hint is never stored on the review (F2): a stored figure would show stock to every reader of the review. A line without an item, or in a warehouse the reader may not see, has no hint.
- `pull_requests` — Add every submitted, pending request line of the review's project (and dates) that no other review holds. Requested quantities are copied, never edited.
- `approve_review` — Management approval: every approved line goes into a draft ERPNext Material Request (Purchase, or Material Issue for parts from the store), with item, project, cost center and the equipment dimension on each row. Every approved tool line also gets a draft custody Handover for its worker: approval moves no stock and gives nobody a tool; the store side confirms the physical handover later. All stay drafts.
- `close_tool_handover` — The worker did not take the tool: the draft is closed with a reason, never submitted; nothing is counted or moved. A replacement draft is made only by a Card Manager.
- `make_tool_handover` — Card Manager only (Owner H-2): a replacement draft for the tools of an approved line that are not handed over yet, after a documented failed handover (closed or cancelled).
- `search_items` — Items an operator may pick, by code, name, barcode or OEM number: 20 at most, code, name and unit only. Operators have no Item read permission; this is the one deliberate exception, so they can name what their machine needs (G1). The rules and User Permissions are those of the catalog search (``card.catalog``), so the inline list never shows an item the catalog hides.
- `submit_needs` — The operator's own request for one of his machines, submitted at once.


<h2 id="card-mobile"><code>card.mobile</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.mobile.get_session_context` | GET | none |
| `card.mobile.get_profile` | GET | none |
| `card.mobile.set_language` | POST | `language: str` |
| `card.mobile.get_home_context` | GET | none |

- `get_session_context` — The signed-in user's Card Mobile context. Reads only.
- `get_profile` — The signed-in user's own profile: the Employee linked to the account, the CARD roles actually held, language and number format (no currency: Owner 2026-11-29, DEC-20261128-004). Reads only, and only the caller's own records: nothing here takes a name from the client. Personal data stops at what the profile shows.
- `set_language` — Switch the signed-in user's own interface language between Arabic and English. Self only; the Administrator account's language is never changed.
- `get_home_context` — What the home screen shows, by role. Operators get no KPI values at all; review roles get operational counts. No role gets money (DEC-20261128-004): nothing here computes revenue or cost, so there is nothing to leave out. The client is never the authority. Reads only.


<h2 id="card-mobile-daily-log"><code>card.mobile_daily_log</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.mobile_daily_log.list_entry_projects` | GET | none |
| `card.mobile_daily_log.list_entry_equipment` | GET | `project: str \| None = None`<br/>`txt: str \| None = None` |
| `card.mobile_daily_log.list_logs_to_review` | GET | none |
| `card.mobile_daily_log.get_review_actions` | GET | `name: str` |

- `list_entry_projects` — The projects a reviewer can register a daily log for, as ``{"rows", "truncated"}``: those with equipment on them, in his permitted companies and projects, each with the company of the Project (a log takes the project's company). ``truncated`` is true when the read of the equipment was cut at MAX_ROWS.
- `list_entry_equipment` — Machines a reviewer may put on a daily log, as ``{"rows", "truncated"}``: any machine of his permitted scope that is not ended, whoever operates it. ``project`` lists the machines now on it (at most MAX_ROWS); ``txt`` searches name and code; without a project at most SEARCH_LIMIT rows come back.
- `list_logs_to_review` — The submitted daily logs waiting for the signed-in reviewer's own action, newest first: the same sets as the home count (``card.mobile.daily_log_review_scopes``). The hours are not listed; the log opens on its own.
- `get_review_actions` — What the signed-in user may offer on one daily log: a subset of ``verify``, ``approve``, ``return``. A hint for the buttons only: the same rules run again when the approval is saved (``card.daily_log.check_transition``).


<h2 id="card-mobile-diesel"><code>card.mobile_diesel</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.mobile_diesel.get_equipment_diesel` | GET | `equipment: str`<br/>`days: int = diesel_burn.DEFAULT_DAYS` |
| `card.mobile_diesel.list_equipment_fills` | GET | `equipment: str`<br/>`start: int = 0`<br/>`page_length: int = 20` |
| `card.mobile_diesel.register_diesel_fill` | POST | `equipment: str`<br/>`litres: float`<br/>`date: str \| None = None`<br/>`remarks: str \| None = None`<br/>`request_id: str \| None = None` |

- `get_equipment_diesel` — The diesel figures of one machine over a rolling window of 7 to 90 days. Everyone gets ``BASE_KEYS``; only a Card Manager or System Manager also gets the standard rate, the deviation and the threshold (``MANAGER_KEYS``) and the warning state. A role without them gets ``state`` ``measured`` or ``not_enough_data`` only. No money. ``today`` is the server date (the form's latest date) and ``max_litres`` the limit of one fill.
- `list_equipment_fills` — The fill log of one machine, newest first, as ``{"rows", "has_more"}``: ``name``, ``date``, ``litres``, ``docstatus`` (0 is a draft waiting for approval in Desk, 1 is submitted) and ``project``. Cancelled fills are left out, and the user's Project User Permissions apply. Never a price, an amount, a supplier or an invoice.
- `register_diesel_fill` — Record a diesel fill of one machine as a DRAFT Project Diesel Fill, for a Card Manager or System Manager only. Nothing is submitted or approved: the operations review and the submit stay in CARD Desk. The draft is saved with the normal permissions and rules of the Desk form; the price is set by the server from the company price and never returned. The fill goes to the project the machine was on that day, which must be one of the user's permitted projects. ``request_id`` is the key the form made when it opened: the same key for the same machine returns the draft already made (``status`` ``existing``) when litres and date are the same, and is refused when they differ, checked with locking reads under a lock on the machine; a second fill with the same litres but another key is a new fill. Answers ``{"name", "status", "warnings"}``, ``warnings`` being the project-assignment notices of the save.


<h2 id="card-mobile-docs"><code>card.mobile_docs</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.mobile_docs.get_doc_form` | GET | `doctype: str` |
| `card.mobile_docs.list_docs` | GET | `doctype: str`<br/>`filters: str \| None = None`<br/>`txt: str \| None = None`<br/>`start: int \| None = None`<br/>`page_length: int \| None = None` |
| `card.mobile_docs.get_doc` | GET | `doctype: str`<br/>`name: str` |
| `card.mobile_docs.search_link` | GET | `doctype: str`<br/>`fieldname: str`<br/>`txt: str \| None = None`<br/>`table: str \| None = None` |
| `card.mobile_docs.save_doc` | POST | `doctype: str`<br/>`data: str` |
| `card.mobile_docs.delete_doc` | POST | `doctype: str`<br/>`name: str` |

- `get_doc_form` — The DocType's form for the signed-in user (see the module docstring) and the user's rights on it. For a new record the company is preset when the user may use exactly one. Reads only.
- `list_docs` — The records the user may read, as Desk's list shows them (``{"rows", "start", "page_length", "has_more"}``). ``filters`` is JSON over the DocType's filter fields only; a field the user cannot read is refused, a column the user cannot read is not returned. Reads only.
- `get_doc` — One record as Desk's form loads it for this user, and what the user may do with it. Reads only.
- `search_link` — Desk's link search of one Link field of the DocType (or of one of its tables), under the user's own read right on the field's DocType and on the field itself. The target comes from the field, never from the caller. ``[{"value", "label"}]``. Reads only.
- `save_doc` — Create a record (create right), or save one (write right on that record, and the write right of every level of a field that changes). ``data`` is JSON ``{"name"?, "modified"?, "values": {...}, "tables": {...}}``. A save of an existing record needs the ``modified`` the user saw.
- `delete_doc` — Desk's Delete (the right is the DocType's: System Manager).


<h2 id="card-mobile-maintenance"><code>card.mobile_maintenance</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.mobile_maintenance.list_maintenance_equipment` | GET | none |
| `card.mobile_maintenance.get_maintenance_summary` | GET | `equipment: str` |
| `card.mobile_maintenance.list_maintenance` | GET | `equipment: str`<br/>`maintenance_type: str \| None = None`<br/>`status: str \| None = None`<br/>`start: int = 0`<br/>`page_length: int = 20` |
| `card.mobile_maintenance.get_maintenance` | GET | `name: str` |
| `card.mobile_maintenance.report_maintenance` | POST | `equipment: str`<br/>`maintenance_type: str`<br/>`description: str`<br/>`machine_stopped: int = 0` |
| `card.mobile_maintenance.set_maintenance_status` | POST | `name: str`<br/>`status: str`<br/>`closing_notes: str \| None = None` |

- `list_maintenance_equipment` — The machines the caller can open the maintenance view of, as ``{"rows", "truncated"}``: an operator's own machines, a reviewer's fleet (not ended). Each row carries the number of open (not closed) reports.
- `get_maintenance_summary` — One machine's maintenance view: the next-service block (derived hours, see ``card.maintenance_hours``), the counts of its reports by status and type, and what the caller may do. No money.
- `list_maintenance` — The reports of one machine, newest first, paged on the server, as ``{"rows", "start", "page_length", "has_more"}``. The DocType permissions and row rules apply (``frappe.get_list``). No money.
- `get_maintenance` — One report with who and when of each step and the actions the caller may take. No money.
- `report_maintenance` — Report a problem on one machine. Everything else (company, project, reporter, time, hours) is set by the server. The same user repeating the same open report within ten minutes gets the existing one back.
- `set_maintenance_status` — Move a report one step: Reported to Under repair (Card Supervisor, Card Manager) or Under repair to Closed (Card Manager only). The controller enforces the order and the role; this call only asks.


<h2 id="card-mobile-management"><code>card.mobile_management</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.mobile_management.get_management_context` | GET | none |
| `card.mobile_management.list_all_equipment` | GET | `ownership: str \| None = None`<br/>`project: str \| None = None`<br/>`status: str \| None = None` |
| `card.mobile_management.list_monthly_cards` | GET | `year: int \| None = None`<br/>`month: int \| None = None` |
| `card.mobile_management.list_projects` | GET | `year: int \| None = None`<br/>`month: int \| None = None` |

- `get_management_context` — The ownership and status choices of the fleet filters. The ownership choices are empty for a user who does not read the permlevel 1 ownership field.
- `list_all_equipment` — Every machine that is not ended (stopped and in-maintenance machines stay in the fleet) in the user's permitted companies and projects, whoever operates it, with optional filters, as ``{"rows", "truncated"}`` (``truncated`` is true when more than MAX_ROWS machines matched). No money. ``ownership`` (permlevel 1) is returned, offered and accepted only for a user who reads that level.
- `list_monthly_cards` — Monthly cards of a period (default: the current month), draft and submitted, as ``{"rows", "truncated"}`` (``truncated`` is true when more than MAX_ROWS cards matched). No amount for any role (DEC-20261128-004); a Card Supervisor gets only the allowlisted fields (DEC-20261128-003).
- `list_projects` — One row per project of the permitted scope: machines now on it and the period's working hours and cards. No revenue, cost or result for any role (DEC-20261128-004).


<h2 id="card-mobile-monthly-cards"><code>card.mobile_monthly_cards</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.mobile_monthly_cards.get_card_access` | GET | none |
| `card.mobile_monthly_cards.list_cards` | GET | `company: str \| None = None`<br/>`project: str \| None = None`<br/>`equipment: str \| None = None`<br/>`year: int \| None = None`<br/>`month: str \| None = None`<br/>`shift: str \| None = None`<br/>`docstatus: int \| None = None`<br/>`workflow_state: str \| None = None`<br/>`txt: str \| None = None`<br/>`start: int \| None = None`<br/>`page_length: int \| None = None` |
| `card.mobile_monthly_cards.get_card` | GET | `name: str` |
| `card.mobile_monthly_cards.search_options` | GET | `doctype: str`<br/>`txt: str \| None = None` |
| `card.mobile_monthly_cards.get_new_card_defaults` | GET | `equipment: str`<br/>`month: str`<br/>`year: int`<br/>`project: str \| None = None` |
| `card.mobile_monthly_cards.save_card` | POST | `data: str` |
| `card.mobile_monthly_cards.amend_card` | POST | `name: str` |
| `card.mobile_monthly_cards.submit_card` | POST | `name: str`<br/>`modified: str \| None = None` |
| `card.mobile_monthly_cards.run_workflow_action` | POST | `name: str`<br/>`action: str`<br/>`reason: str \| None = None`<br/>`modified: str \| None = None` |
| `card.mobile_monthly_cards.delete_card` | POST | `name: str` |

- `get_card_access` — Which Monthly Cards screen the signed-in user gets and what the roles allow (the screen only draws it; every write endpoint checks again). Reads only.
- `list_cards` — The monthly cards the user may read, newest period first, as Desk's list shows them (``{"rows", "start", "page_length", "has_more"}``). The amounts are in a row only for a user who reads permlevel 1.
- `get_card` — One monthly card with its day rows and additions/deductions, as Desk's form loads it for this user, and the actions the user may take on it. Reads only.
- `search_options` — Desk's link search of the equipment and operator fields (``frappe.get_list``: the user's own read right, Company and Employee User Permissions), as ``[{"value", "label"}]``. Reads only.
- `get_new_card_defaults` — For a new card: what Desk's form fills in once the equipment, month and year are chosen: the projects the approved transports put the machine on, the days it was on the project, the machine's own location and operator (fields the user may read), the cards that already exist for the same period, and the stop reasons and addition/deduction types of the machine's company. Reads only; needs create on Monthly Cards.
- `save_card` — Create a draft card, save a draft, or save the days/additions/deductions/location of an open-month card.
- `amend_card` — Desk's Amend of a cancelled card: a new draft that copies it (``amended_from`` = the cancelled card, the server computed and approval fields not copied), then saved at once; edit it as any draft. Needs the amend right on the cancelled card and the create right on Monthly Cards (the insert checks it); a card is amended once.
- `submit_card` — Desk's Submit (the card's approval) on a draft card, when no Workflow is active. The month-end rule, the creator-never-approves rule and the approval tier are the controller's, run by ``submit``.
- `run_workflow_action` — Desk's Workflow action button (Send for Review, Approve, Return for Correction) when a Workflow is active. Return for Correction goes through the card's own method with its mandatory reason; the others through Frappe's ``apply_workflow``, which checks the transition, the role and the document permission.
- `delete_card` — Desk's Delete of a draft card (the right is the DocType's: System Manager).


<h2 id="card-mobile-my-cards"><code>card.mobile_my_cards</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.mobile_my_cards.list_my_cards` | GET | `year: int \| None = None`<br/>`month: int \| None = None`<br/>`start: int \| None = None`<br/>`page_length: int \| None = None` |
| `card.mobile_my_cards.get_my_card` | GET | `name: str` |

- `list_my_cards` — The signed-in operator's own monthly cards (draft and submitted, never cancelled) of one year (default: the current year), optionally of one month, newest month first, as ``{"rows", "start", "page_length", "has_more"}``. Hours only; the exact keys are ``CARD_FIELDS``. Reads only.
- `get_my_card` — One of the signed-in operator's own monthly cards with its day rows, as ``{"card", "days"}``: hours only, keys ``CARD_FIELDS`` and ``DAY_FIELDS``. A card that does not exist, that names another operator or that lies outside the user's companies or projects is refused with the same PermissionError. Reads only.


<h2 id="card-mobile-notifications"><code>card.mobile_notifications</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.mobile_notifications.list_notifications` | GET | `page_length: int = PAGE_DEFAULT`<br/>`unread_only: int = 0`<br/>`after_creation: str \| None = None`<br/>`after_name: str \| None = None` |
| `card.mobile_notifications.get_unread_count` | GET | none |
| `card.mobile_notifications.mark_read` | POST | `name: str` |
| `card.mobile_notifications.mark_all_read` | POST | none |

- `list_notifications` — The signed-in user's own notifications about CARD daily logs, newest first, as ``{"rows", "has_more", "unread"}``. A page is at most PAGE_MAX rows. The next page starts after a cursor, the ``creation`` and ``name`` of the last row the client has (``after_creation``, ``after_name``): a notification that arrives or changes between two requests never makes a row repeat or vanish, as an offset would. Reads only: nothing is marked read here.
- `get_unread_count` — How many unread notifications the signed-in user has (the badge on the shell).
- `mark_read` — Mark one of the signed-in user's own notifications read. A name that is not his answers like one that does not exist, so the answer does not say which names exist.
- `mark_all_read` — Mark all of the signed-in user's own unread CARD notifications read. Other apps' notifications of the same user stay as they are.


<h2 id="card-mobile-transport"><code>card.mobile_transport</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.mobile_transport.get_transport_actions` | GET | `name: str` |
| `card.mobile_transport.submit_transport` | POST | `name: str`<br/>`modified: str \| None = None` |
| `card.mobile_transport.run_transport_workflow_action` | POST | `name: str`<br/>`action: str`<br/>`reason: str \| None = None`<br/>`modified: str \| None = None` |
| `card.mobile_transport.amend_transport` | POST | `name: str` |

- `get_transport_actions` — What the signed-in user may do with this stored transport (each flag is checked again on its own call). Reads only.
- `submit_transport` — Desk's Submit (the approval of the transport) of a draft, when no Workflow is active. The second-person rule, the equipment status guard and the transfer of the machines are the controller's, run by ``submit``.
- `run_transport_workflow_action` — Desk's Workflow action button when a Workflow is active. Return for Correction goes through the DocType's own method with its mandatory reason; the others through Frappe's ``apply_workflow`` (transition, role and document permission; the native rule that the creator cannot approve).
- `amend_transport` — Desk's Amend of a cancelled transport: a new draft that copies it (``amended_from`` = the cancelled transport, the server-kept and approval fields not copied), saved at once; edit it as any draft. Needs the amend right on the cancelled transport and create (the insert checks it); a transport is amended once.


<h2 id="card-open-month"><code>card.open_month</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.open_month.reopen_card` | POST | `name: str`<br/>`reason: str` |
| `card.open_month.approve_open_month_card` | POST | `name: str` |
| `card.open_month.reopen_open_month_cards` | POST | `year: int`<br/>`month: str`<br/>`dry_run: int = 1`<br/>`reason: str \| None = None` |

- `reopen_card` — Reopen one approved card of an unfinished month on its own name (System Manager).
- `approve_open_month_card` — Final approval of an open-month card (manual only; refused before the card's month ends).
- `reopen_open_month_cards` — Recovery (System Manager): reopen every submitted card of (year, month) on its ORIGINAL name. Never creates, cancels or amends a card. A card with a posting or a linked financial document is refused and reported; a card already open is a no-op. Each card is reopened in its own savepoint (an error rolls that card back only). ``dry_run`` (default) returns the plan and changes nothing.


<h2 id="card-tool-custody"><code>card.tool_custody</code></h2>

| Method path | HTTP methods | Arguments |
|---|---|---|
| `card.tool_custody.context` | GET | none |
| `card.tool_custody.view` | GET | `tab: str = 'awaiting'`<br/>`employee: str \| None = None`<br/>`item_code: str \| None = None`<br/>`start: int = 0` |
| `card.tool_custody.employee_query` | GET | `doctype: str`<br/>`txt: str`<br/>`searchfield: str`<br/>`start: int`<br/>`page_len: int`<br/>`filters: dict` |
| `card.tool_custody.employee_company` | GET | `employee: str` |
| `card.tool_custody.store_query` | GET | `doctype: str`<br/>`txt: str`<br/>`searchfield: str`<br/>`start: int`<br/>`page_len: int`<br/>`filters: dict` |
| `card.tool_custody.item_query` | GET | `doctype: str`<br/>`txt: str`<br/>`searchfield: str`<br/>`start: int`<br/>`page_len: int`<br/>`filters: dict` |
| `card.tool_custody.confirm` | POST | `custody: str`<br/>`receipt: str \| None = None`<br/>`qty: float \| None = None`<br/>`serial_no: str \| None = None` |
| `card.tool_custody.move` | POST | `movement: str`<br/>`employee: str`<br/>`item_code: str`<br/>`qty: float`<br/>`to_employee: str \| None = None`<br/>`warehouse: str \| None = None`<br/>`serial_no: str \| None = None` |

- `context` — What the screen shows this user: tabs, default tab (Owner U-5) and the main buttons.
- `view` — One page of a tab. Reads only.
- `employee_query` — Link query for the screen's employee fields: active employees, name and full name only. Filters: `company` (a transfer stays in the worker's company), `exclude` (the worker himself), `any_status` (the page filter).
- `employee_company` — The company of an employee the screen may offer (the same scope as `employee_query`), so the movement dialog fills in that company's store and searches only its stores. Reads only.
- `store_query` — Link query for the screen's store field: enabled stores (not groups) the tools move from.
- `item_query` — Link query for the screen's item field: stock tools only.
- `confirm` — Confirm a waiting Handover, Return or Transfer in one step: quantity, serial no and the signed receipt, then the standard Submit (all of the controller's rules run).
- `move` — A new movement from the screen, saved as a draft with its defaults filled in (store from Card Settings; for a Handover the worker's machine and its project). It is confirmed with `confirm`, after its receipt is printed and signed (the receipt names this record).
