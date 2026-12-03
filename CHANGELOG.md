# Changelog

All notable changes to the Card app are documented here. Format based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

> **Published ≠ deployed.** A version listed here is a published GitHub release. Which version
> runs on a given site is a deployment fact, verified on that site — never inferred from this file.

Per-version documentation (complete feature inventory, comparison matrix, upgrade guidance):
[docs/releases/](docs/releases/VERSION-HISTORY.md) —
[Version History](docs/releases/VERSION-HISTORY.md) ·
[Version Comparison](docs/releases/VERSION-COMPARISON.md) ·
[Which Version Should I Use?](docs/releases/WHICH-VERSION.md)

## [Unreleased]

### Added
- **Card Mobile: equipment transport with Desk parity (phase c of DEC-20261130-002, FR-207).** A user whose roles
  read Equipment Transport in Desk now has the list (search, state filter), the form with its machine rows and the
  transitions of Desk at `/cdms/transports`: create and edit a draft, submit (the approval), the Workflow actions when
  a Workflow is active (Return for Correction with its reason), cancel with a reason, amend a cancelled transport,
  delete a draft (System Manager), print, and for an Accounts Manager the financial decision (the existing Desk method).
  The price (`amount`) is permlevel 0 on this DocType, so every reader sees it, as on Desk; the financial decision
  fields (permlevel 1) reach Card Manager, Accounts Manager and System Manager only; Card Operator and Card Supervisor
  have no right on the DocType and get nothing. New `card/mobile_transport.py`: GET `get_transport_actions`; POST
  `submit_transport`, `run_transport_workflow_action`, `amend_transport`; Equipment Transport joins the generic
  endpoints of `card/mobile_docs.py` (an existing record is edited only while it is a draft). Every transition runs the
  document's own `submit` / `cancel` / `insert`, so the second person for a transport entered from evidence, the
  transport price editor role, the move-day rule, the equipment status guard, the cancel guards and company isolation
  run unchanged; a save or a submit of an existing transport carries the `modified` the user saw. Impact: permissions:
  none widened (no DocPerm, role or permlevel change); the Card Mobile gate also admits a reader of Equipment Transport
  (session context `transports`). Accounting: none; nothing is posted (financial approval, submission and decisions stay
  human actions through the normal permission checks). Data: none, no patch. API: 4 new whitelisted methods (matrix
  rows added, sorted). Under an active Workflow the app refuses a direct submit, offers no action the user may not
  take on their own record (no self approval) and lets a draft be edited only by a role that may edit in its state;
  an amended draft is copied as Desk copies it (the intake source key and evidence stay) and starts without the
  assignment links the cancel removed and without the financial decision. Rollback: revert the pull request and
  rebuild Card Mobile; no data change to undo. Also in this
  branch: the Arabic placeholders of selects and date fields and the Arabic field labels (from phase b, #397). Not in
  this phase: attachments, the separate-invoice method of the financial decision (needs an attached document, stays in
  Desk), comments, sharing and history.
- **Card Mobile: equipment and assignments with Desk parity (phase b of DEC-20261130-002, FR-208).** A user whose
  roles read Card Equipment in Desk now has a list (search, status and ownership filters the roles allow), a record
  form and the machine's assignments at `/cdms/equipment`; a user who reads Card Equipment Assignment as well (every shipped
  role that does also reads Card Equipment) opens and edits assignments at `/cdms/assignments`. The forms are the DocType's own meta cut to the user's read levels, so a field
  above the user's read level is never described or returned: a rate, ownership or company (permlevel 1) and a cost
  center or internal rate (permlevel 2) reach only the roles Desk shows them to; Card Operator has no right on the
  DocTypes and gets nothing. A field is typable only when the user's roles write its level; tables (components,
  consumption rates) follow the table's level. New `card/mobile_docs.py`: GET `get_doc_form`, `list_docs`, `get_doc`,
  `search_link`; POST `save_doc`, `delete_doc`. Writes load the stored record and call its own `insert` / `save` /
  `delete`, so identity keys, the commercial-change reason, unit components, assignment overlap and company isolation
  run unchanged; a save of an existing record must carry the `modified` the user saw; a table row name sent twice is
  refused. The unit actions (replace or move a component) call the existing Desk methods. Impact: permissions: none
  widened (no DocPerm, role or permlevel change); the Card Mobile gate (`card.mobile.has_app_permission`) also admits a
  reader of Card Equipment (session context `equipment`). Accounting: none. Data: none, no patch. API: 6 new
  whitelisted methods (matrix rows added). Rollback: revert the pull request and rebuild Card Mobile; no data change to
  undo. Not in this phase: file attachments, the activity heatmap, Desk's connections panel, "Create from Asset", the
  conditional show/hide of fields, the equipment image, comments, sharing and history.
- **Card Mobile: monthly cards with Desk parity (phase a of DEC-20261130-002, FR-205).** A user whose roles read
  Card Monthly Card in Desk now has the same work in Card Mobile at `/cdms/monthly-cards`: the list with the Desk
  filters (year, month, state, text), a card form with the days grid and the additions and deductions, create and edit
  a draft, submit (the approval), the workflow actions, final approval of an open-month card, return for correction,
  cancel with a reason, amend, reopen for the open month (System Manager), delete a draft (System Manager) and print
  (the standard PDF of the card print format). New `card/mobile_monthly_cards.py`: GET `get_card_access`,
  `list_cards`, `get_card`, `get_new_card_defaults`, `search_options`; POST `save_card`, `submit_card`,
  `run_workflow_action`, `amend_card`, `delete_card`. Each write loads the stored card and calls its own `insert`,
  `save`, `submit` or `delete`, so the month-end approval (FR-191), creator-never-approves (FR-143), the approval tier
  (FR-159), the open-month rules, the workflow guards and the company and project scope run unchanged; Cancel,
  final approval, reopen and return for correction call the same methods as the Desk buttons. No `ignore_permissions`.
  **Amounts follow Desk exactly**: a field above the user's read level is never returned, so an amount reaches
  only a user whose roles read permlevel 1 of the card (Card User, Card Manager, Accounts Manager, System Manager); a
  Card Operator never gets one, and a Card Supervisor keeps the read-only hours list. Wide screens (1024 px and up)
  use a table and a side panel; phones keep one column. Impact: permissions: none widened (no DocPerm, role or
  permlevel change); the Card Mobile entry gate (`card.mobile.has_app_permission`) now also admits a user who reads
  Card Monthly Card by DocPerm, so an Accounts Manager can open the app (the session context gets `monthly_cards`).
  A save of an existing card, a submit and a workflow action must carry the `modified` the user saw and are refused
  (TimestampMismatchError) when it is missing or old; a repeated child row name is refused. Accounting: none (the controller rules decide; Card still posts nothing). Data: none, no patch. API: 10 new
  whitelisted methods (matrix rows added). Rollback: revert the pull request and rebuild Card Mobile; no data
  change to undo. Not in this phase: cash payment actions (phase f), the loads column of a per-m3 card, changing the
  equipment or month of a saved draft, the card image, comments, sharing and history.

### Planned
- **Full CARD Mobile** (a later release; design approved 2026-10-19): role-based navigation on real
  permissions; daily operating hours entered by operators, reviewed by supervisors and approved by
  a different manager (separation of duties enforced on the server); equipment, projects,
  assignment, transport, monthly cards, diesel, materials, tools and custody, suppliers, costs and
  reports on the phone; in-app notifications. Accounting documents stay in ERPNext Desk.
- **Ship the native `Sidebar` for fresh 16.50+ installs.** The desk renders `Sidebar` (not the
  deprecated `Workspace Sidebar`). Upgraded sites get the curated Card sidebar via the v1.0.1 fold;
  fresh installs currently get frappe's computed fallback. When the app drops pre‑16.50 support, ship
  the authoritative `Sidebar` file (generated by frappe's `mark_as_standard`, not hand‑encoded) under
  `card/card/sidebar/card/` and remove the now‑inert `Workspace Sidebar` fixture. Kept backward‑safe
  for now because a static `Sidebar` file breaks doc‑sync on pre‑16.50 frappe (doctype absent).
- **Configurable billing basis for the "باليوم" (per‑day) method**, per equipment/contract: the
  current behaviour is **hours‑prorated** — `amount = total_working_hours × (rate / daily_hours)`
  (e.g. 88 h at rate 600 / 10 h‑day → 5,280). Add an option for **full‑day** billing
  (`amount = working_days × rate`). Current behaviour is unchanged until the owner confirms the
  default and the switch.
- **Dated rate agreements** for equipment rates (owner decision 2026-10-19: postponed).
- **Tank diesel in posting and in the margin (issue 31).** Owner decision 2026-11-24: an estimated allocation to
  equipment is allowed as a labelled display figure, and a measured quantity always wins (FR-185). Posting and
  Equipment Partial Margin still keep a project-tank fill at project level (owner decision 2026-11-10, #118 rule
  7); whether an estimate may ever reach them is not decided.


## [4.19.0] — 2026-12-01

> **Prepared 2026-12-01** (release pull request open; tag and deployment need the Owner). Published ≠ deployed (see DEPLOYMENTS.md).
> Minor release on top of v4.18.0. Card Mobile gets maintenance reports per machine (PR #390, FR-203), becomes an installable app
> with an update banner (PR #393, FR-204) and gets the monthly cards with Desk parity (PR #394, FR-205). It also carries a security fix: the service worker no
> longer stores page copies (found in the security review of #393). The amount rule for Card Mobile changes by Owner
> decision DEC-20261130-002 (documentation only in #393; #394 applies it to the monthly cards). No new role, no change to an
> existing DocPerm, no accounting entry, no patch. **Schema: one new DocType, `Card Maintenance Report` (an empty
> table is created by `bench migrate`; no other DocType or field changes).** Card Mobile must be rebuilt for
> the change to show: run `bench build --app card`.

### Added
- **Card Mobile: maintenance reports per machine** (issue #362, FR-203; Owner decision DEC-20261129-003 item 6, schema
  addition approved). New DocType `Card Maintenance Report` (module Card, `CMR-.#####`, not submittable, no Workflow):
  an operator reports a problem on a machine he operates, a Card Supervisor sets it **Under repair**, only a Card
  Manager (or System Manager) **closes** it. The controller enforces the order (`Reported` to `Under repair` to
  `Closed`), the role of each step and the server-written fields (company, project, reporter, who and when of each
  step, the hour snapshots), so Desk, REST and the phone obey the same rules; a closed report is frozen. An optional
  `Asset Repair` link (permission level 1, Card Manager and System Manager) is only read: it must belong to the same
  company and to the equipment's Asset, and CARD never creates, edits or submits an Asset, Asset Repair, Asset
  Maintenance or Asset Maintenance Log. No amount, cost, stock or GL field exists on the report.
  Separation of duties (Owner principle DEC-20261129-003 item 2e, applied to this record): the person who reported a
  report can never close it, even as Card Manager or System Manager (controller, so REST obeys it too). The row rule
  also applies the Project User Permission to the stored project of a saved report and to the machine's own project
  for a new one (never the project the client sends), and an operator keeps reading the reports he wrote after the
  monthly card of the machine changes. Linking an Asset Repair needs read on it, and every refusal reads alike.
  New module `card/maintenance_hours.py`: the next service of a machine is derived on every read (never stored) from the
  service interval, the last service (the later of the latest closed Preventive report and the machine's own
  `last_service_*` fields), the latest submitted meter reading and the submitted card hours after it (the meter value of
  a closed report is worked out at read time from the readings and the card days submitted so far, not from the
  snapshot stored at the close; a service meter newer than the latest reading falls back to the card hours since the
  service date); a warning shows
  when 50 h or fewer remain, overdue below zero; a meter reset or a reading below the baseline gives no number.
  New endpoints in `card/mobile_maintenance.py`: GET `list_maintenance_equipment`, `get_maintenance_summary`,
  `list_maintenance`, `get_maintenance`; POST `report_maintenance` (idempotent for ten minutes) and
  `set_maintenance_status`. Row rules in the DocType hooks: company scope plus, for an operator, his own machines
  only (`card.daily_log._operator_equipment_on`). New Card Mobile screens (`/cdms/maintenance`). Pull request #390.
  Permissions: new DocPerms on the new DocType only (Card Operator read and create; Card Supervisor read, write and
  create; Card Manager read, write, create and report; System Manager also delete; permission level 1: Card Manager
  and System Manager read and write); no existing DocPerm or role changed; nobody holds share, export or print. Data:
  one new table, no patch, no backfill. Accounting: none. API: six new methods with explicit `methods=`. Rollback:
  revert the pull request; the empty table can stay (a site with reports keeps them until a person deletes them).
- **Card Mobile is an installable app (PWA) and the amount rule changes (docs only), FR-204** (Owner decision
  DEC-20261130-002, phase 0 of the Card Mobile parity program). Manifest: name and short name `Card`, icons 144, 192,
  256, 384, 512 and a maskable 512 (the 144, 256 and 384 files are new, scaled from the existing 512 file), standalone,
  start page and scope `/cdms/`, `lang` ar and `dir` rtl by default (the page still sets English left to right at run
  time), colours from the Card Mobile tokens. The service worker still precaches built files only; it now waits for the
  user (`SKIP_WAITING` message) instead of taking over at once, and a new "A new version of Card is available" banner
  with an Update button; only the tab where Update is pressed reloads (once), other tabs keep working and keep the banner,
  and the first visit never reloads. The button reads the waiting worker at click time. The build-output check in CI now also asserts the manifest name and sizes
  and that the built worker holds no API url (its source has no runtime route: tested). Install button on the Profile screen: unchanged (it
  already existed and hides when installed or unsupported). Files: `frontend/src/pwaManifest.ts`, `update.ts`,
  `components/UpdateBanner.vue`, `public/sw.js`, `vite.config.ts`, tests `pwa.spec.ts` and `update.spec.ts`.
  Permissions: none changed. API: none changed. Data: none; the worker stores no server answer. Accounting: none.
  Rollback: revert the pull request (code only; a browser keeps the old worker until its next load).
- **Security fix: the service worker no longer stores page copies (found in the security review of #393; also present in
  v4.18.0 and earlier).** The built worker listed relative precache URLs (`assets/x.js`); the browser resolved them against
  `/cdms/sw.js` to `/cdms/assets/x.js`, which Frappe answers with the rendered page (boot data with the session CSRF
  token), so about 60 page copies sat in Cache Storage and survived logout. Now every entry is the real static URL
  `/assets/card/frontend/...` (`modifyURLPrefix`), `manifest.webmanifest` is no longer precached, the cache has a new name,
  and on activation the worker deletes every other cache and every entry that is not a static file, so copies already on
  devices go when the new worker activates. Logout also deletes any non-static cache entry. Both purges touch only Card's own caches (the old `workbox-precache-v2-<origin>/cdms/` and `card-mobile-*`); caches of other apps on the same origin, such as Frappe HR, are never touched. `card/pwa.py` serves the worker
  only at `/cdms/sw.js` (the alias `/cdms-sw` could be registered with a whole-origin scope). CI runs
  `frontend/scripts/check-sw.mjs` on the built worker: every entry under `/assets/card/frontend/`, only js, css, woff2 or
  png, no html, no API url. No data, permission or API change. Rollback: revert the pull request (code only).
- **Amount rule for Card Mobile, documentation only.** DEC-20261128-004 ("no money on Card Mobile") is superseded by
  DEC-20261130-002: an amount in Card Mobile follows exactly the server-side permissions of the same user on Desk
  (permlevels, card-amount read rules, report access); a Card Operator never sees an amount; each parity phase applies
  the rule to its own screens. No endpoint changes in this pull request and no screen shows an amount yet. Updated:
  FEATURE-REGISTRY (FR-204), ROLE-ACTION-MATRIX, the Card Mobile pages (EN and AR) and What's new.
- **Card Mobile: monthly cards with Desk parity (phase a of DEC-20261130-002, FR-205).** A user whose roles read
  Card Monthly Card in Desk now has the same work in Card Mobile at `/cdms/monthly-cards`: the list with the Desk
  filters (year, month, state, text), a card form with the days grid and the additions and deductions, create and edit
  a draft, submit (the approval), the workflow actions, final approval of an open-month card, return for correction,
  cancel with a reason, amend, reopen for the open month (System Manager), delete a draft (System Manager) and print
  (the standard PDF of the card print format). New `card/mobile_monthly_cards.py`: GET `get_card_access`,
  `list_cards`, `get_card`, `get_new_card_defaults`, `search_options`; POST `save_card`, `submit_card`,
  `run_workflow_action`, `amend_card`, `delete_card`. Each write loads the stored card and calls its own `insert`,
  `save`, `submit` or `delete`, so the month-end approval (FR-191), creator-never-approves (FR-143), the approval tier
  (FR-159), the open-month rules, the workflow guards and the company and project scope run unchanged; Cancel,
  final approval, reopen and return for correction call the same methods as the Desk buttons. No `ignore_permissions`.
  **Amounts follow Desk exactly**: a field above the user's read level is never returned, so an amount reaches
  only a user whose roles read permlevel 1 of the card (Card User, Card Manager, Accounts Manager, System Manager); a
  Card Operator never gets one, and a Card Supervisor keeps the read-only hours list. Wide screens (1024 px and up)
  use a table and a side panel; phones keep one column. Impact: permissions: none widened (no DocPerm, role or
  permlevel change); the Card Mobile entry gate (`card.mobile.has_app_permission`) now also admits a user who reads
  Card Monthly Card by DocPerm, so an Accounts Manager can open the app (the session context gets `monthly_cards`).
  A save of an existing card, a submit and a workflow action must carry the `modified` the user saw and are refused
  (TimestampMismatchError) when it is missing or old; a repeated child row name is refused. Accounting: none (the controller rules decide; Card still posts nothing). Data: none, no patch. API: 10 new
  whitelisted methods (matrix rows added). Rollback: revert the pull request and rebuild Card Mobile; no data
  change to undo. Not in this phase: cash payment actions (phase f), the loads column of a per-m3 card, changing the
  equipment or month of a saved draft, the card image, comments, sharing and history.

## [4.18.0] — 2026-11-30

> **Prepared 2026-11-30** (release pull request open; tag and deployment need the Owner). Published ≠ deployed (see DEPLOYMENTS.md).
> Minor release on top of v4.17.0. Card Mobile gets a notifications inbox (PR #386, issue #360, FR-200), a diesel screen
> for one machine (PR #388, issue #361, FR-201) and a read-only view of an operator's own monthly cards (PR #385,
> issue #359, FR-202). Card Mobile shows no money (DEC-20261128-004). No new role, no DocPerm change, no accounting
> entry, no patch. **Schema: `Project Diesel Fill` gets one new hidden field, `client_request_id`; `bench migrate` adds
> the column, no patch is needed.** The Arabic locale file changes. Card Mobile must be rebuilt for the change to
> show: run `bench build --app card`.

### Added
- **Card Mobile phase 4: notifications inbox and system states** (issue #360, FR-200). The store is Frappe's own
  `Notification Log`; no DocType, field or schema was added. When a Card Daily Log is returned for correction, each
  user who prepared it (creator, submitter, editors, verifier; never the returner) gets one in-app notification with
  the daily log, project, date and the return reason (at most 500 characters, stored escaped, in the user's language).
  A retry makes no second one. **No email is sent or queued**: every log has the type `Alert`, which Frappe's hook
  `notification_skip_email_types` excludes from email (frappe `version-16`: `notification_log.py:60-67`,
  `notification_settings.py:84`, `hooks.py:104`), and `test_mobile_notifications` proves it with an empty
  Email Queue, also for a user whose email notifications are on. New `card/mobile_notifications.py`: GET
  `list_notifications` (own logs only, paged on the server, at most 50 rows) and `get_unread_count`, POST `mark_read`
  and `mark_all_read` (only the session user's own logs about a Card Daily Log; another user's name is refused like an
  unknown one). Card Mobile: a bell with an unread badge on every top bar, an inbox page (`/cdms/notifications`, All
  and Unread, mark all as read, load more) and the shared states `StateView` (empty, offline, error, locked period)
  used by My daily logs, My requests, Fleet, Projects and Monthly cards. Not built: notifications for approval requests
  (reviewers use the To review tab), push notifications, and the period-lock alerts of Card Settings. Affected:
  `card/card/doctype/card_daily_log/card_daily_log.py` (`on_update_after_submit`). Pull request: stacked on #381.
  Permissions: no role created, no DocPerm or grant changed. No GL entry, no amount on any screen (DEC-20261128-004).
  Review fixes: the inbox pages by a cursor (creation and name of the last row), not an offset; each insert runs in
  a savepoint and a database error (deadlock, timeout) is raised, not swallowed; only a user who may read the log is
  told; the inbox lists, counts and marks only CARD return notifications (type `Alert`, CARD link), never a Desk
  mention, assignment or share. **`card/daily_log.py`**: `prepare`, and `check_transition` keep `owner`
  as stored, so a REST body that sets `owner` can no longer change who prepared a log (before, it could also choose
  who is notified of a return).
  Rollback: revert the pull request (code only); existing Notification Log rows stay and are harmless.
- **Card Mobile: an operator reads his own monthly cards, hours only** (issue #359, FR-202, Owner decision
  DEC-20261129-003 item 2a, Stitch reference "card_8"). A new screen **My monthly cards** lists the operator's own
  cards of a year (the current year by default, a month filter, paged on the server) and opens one card with its period,
  machine, project, shift, working days, total hours and the hours of each day. Read only: no hour can be changed. New
  read-only GET methods in `card/mobile_my_cards.py`: `list_my_cards` and `get_my_card`. They read with a FIXED
  allowlist of permlevel 0 fields (card name, equipment, equipment name, project, year, month, from and to date, shift,
  document status, working days, total working hours; per day: date, day status, working hours, stopped hours) and
  return no rate, amount, invoice, customer, supplier, cost or stop-responsibility field. An operator sees only the
  cards that name his own Employee as operator, inside his permitted companies and projects; another operator's card, a
  card of another company and an unknown name all answer with the same PermissionError. Pull request #385 (stacked on
  #381). Permissions: **no DocPerm and no role grant was added on Card Monthly Card** (a read right would open the
  amounts through REST, reports and exports); Card Operator still cannot read the DocType anywhere else. No schema,
  no GL entry, no amount on any screen (DEC-20261128-004). Rollback: revert the pull request (code only).
- **Card Mobile: diesel of one machine** (issue #361, FR-201; Owner decisions DEC-20261129-003 item 5). A new screen
  per machine, reachable from the fleet list (review roles) and from the operator's machine list, shows the machine
  tank, the measured litres, the hours and the actual litres per hour over a rolling window of 7, 30 or 90 days,
  and the fill log (date, litres, draft or submitted, project). Only a Card Manager or System Manager also sees the
  standard litres per hour, the deviation and the warning state, and only they record a fill: a DRAFT
  `Project Diesel Fill`, never submitted (submit and approval stay in Desk). A Card Supervisor sees any machine of his
  permitted scope, a Card Operator only a machine he operates, without the standard, the deviation or the warning.
  No role gets a price, amount, supplier or invoice. New: `card/diesel_burn.py` (the calculation, reusing the readers
  of the Diesel Variance Anomaly report), `card/mobile_diesel.py` with `get_equipment_diesel` (GET),
  `list_equipment_fills` (GET, paged) and `register_diesel_fill` (POST; litres above zero, finite and at most 5000 per fill, date
  not in the future, the Settings diesel supplier set, the machine in the user's company scope; saved with
  `doc.insert()` under the user's own permissions, no `ignore_permissions`, and only for the roles that see the
  standard rate, the same rule as `can_register`). The fill goes to the project the machine was on that day (its
  assignments), which must be one of the user's permitted projects, and the Desk notice "equipment not assigned to the project on that date" is returned to the manager
  as `warnings`. The form sends a key made when it opens (`request_id`, stored in the new hidden field
  `client_request_id` of Project Diesel Fill); the same key for the same machine and user returns the draft already
  made (`status` `existing`) when litres and date are the same (otherwise the call is refused, never silently dropped), checked with locking reads under a row lock on the machine, and a second fill with the same litres but
  another key is saved as a new fill. The figures and the fill log respect the user's Project User Permissions for
  every role, use the report's hours basis (engine hours from the meter readings when they cover the period and the
  user may read them, otherwise card hours), and an operator sees a machine only from the day he was put on it (its
  assignment date, or the first day of the earliest month whose monthly card names him). `card/mobile_scope.py`: a mobile-only read grant of Project Diesel Fill for Card Supervisor with a fixed
  list of level-0, non-money fields; no DocPerm is added (it would expose price and amount through REST and export).
  Frontend: `frontend/src/pages/EquipmentDiesel.vue`, `frontend/src/data/diesel.ts`, route `/equipment/:name/diesel`.
  Permissions: no role created, no DocPerm changed; the Card Settings threshold table already has level 2, where only
  System Manager writes (now covered by a test). Schema: one new hidden, read-only Data field `client_request_id`
  (indexed) on Project Diesel Fill; `bench migrate` adds the column, no patch, no stored value changes. No GL entry.
  Rollback: revert the pull request (the column stays, unused; the draft fills already saved stay as ordinary
  drafts).

### Changed
- **Diesel variance threshold default: 10 %** (issue #361, DEC-20261129-003 item 5). The Diesel Variance Anomaly
  report and the mobile diesel screen now share one rule, `card.diesel_burn.variance_threshold`: the company's row in
  Card Settings `diesel_variance_thresholds`, or, when the company has no row, a default variance threshold of 10 %
  (no litre minimum; the fill-without-hours and hours-without-fill flags stay off). Before, a company with no row had
  no anomaly flag at all, so the report now marks a month whose variance reaches 10 % for such a company. A row with
  every value off still flags nothing. The report message says when the default is used, and says that the thresholds are switched off for a
  row with every value off. No permission change. Rollback: revert the pull request.

### Migration
No patch (`card/patches.txt` is unchanged). `bench migrate` syncs one DocType JSON: `Project Diesel Fill` gets a new
hidden field `client_request_id` (the migrate adds the column; no patch, no stored value changes). Run
`bench build --app card`, `bench --site <site> clear-cache` and restart so the new Card Mobile files are served.
Rollback: run the previous image (v4.17.0); the extra column is unused and harmless.

## [4.17.0] — 2026-11-29

> **Prepared 2026-11-29** (release pull request open; tag and deployment need the Owner). Published ≠ deployed (see DEPLOYMENTS.md).
> Minor release on top of v4.16.0. Card Mobile phase 3 (issue #359, FR-199): reviewers register, approve, verify and
> return daily logs on the phone (PR #381). Daily logs: a preparer never approves his own log, an operator back-fills
> only assigned days of an open month, a future-day log is refused (PR #384, DEC-20261129-003). Card Mobile shows no
> money (DEC-20261128-004). No new role, no DocPerm change, no accounting entry. No patch. One DocType JSON changes
> (`Card Daily Log Settings`: the self-approval field becomes hidden and read-only; no field is removed) and the
> Arabic locale file changes. Card Mobile must be rebuilt for the change to show: run `bench build --app card`.

### Added
- **Card Mobile phase 3: a review role registers and approves daily logs for any equipment** (issue #359, FR-199).
  A Card Supervisor, Card Manager or System Manager picks any project and any machine of the permitted scope on the
  phone and saves, submits, approves, verifies or returns a daily log; a return needs a reason and the operator reads
  it in the returned-correction flow of FR-150. The log is saved through Frappe's standard routes, so the existing
  Card Daily Log DocPerms, the company scope and the approval rules of `card/daily_log.py` stay the only enforcement.
  New read-only GET methods in `card/mobile_daily_log.py`: `list_entry_projects`, `list_entry_equipment`,
  `list_logs_to_review` and `get_review_actions` (the last one only says which buttons to show; the approval is
  checked again on save). `card/mobile.py`: `daily_log_review_scopes` is shared by the home count and the new list.
  Affected: `card/mobile_scope.py` (`scoped_rows` takes the company narrowing of `scoped_count`), the Card Mobile
  daily log screens. Pull request #381. Permissions: no role created, no DocPerm or grant changed. No schema, no GL
  entry, no amount on any screen (DEC-20261128-004). Rollback: revert the pull request (code only).
- **Daily log: a preparer never approves it, and an operator back-fills only assigned days of an open month**
  (issue #359, Owner decision DEC-20261129-003, stacked on pull request #381). `card.daily_log.self_approval_rule`
  now always refuses: the creator, editor, submitter and verifier of a Card Daily Log can never approve it, on Desk and
  on mobile, for any role, whatever `Card Daily Log Settings.self_approval_rule` holds (the field is kept, hidden and
  read-only; no schema removal) and `self_approved` is never set on a daily log. The monthly card and period run
  self-approval rules are unchanged. Back-fill is month-level, because no dated operator history exists:
  `check_operator_equipment` accepts equipment whose Card Monthly Card of the log's month names the operator (draft or
  submitted); in the current month the equipment's own `operator` link counts too, but only from its
  `assignment_date` on. A day of a past month is accepted only through that month's card. Residual: an operator on a
  card, or linked this month, may log any day of that month from his floor on. On every operator save, today
  included, a submitted Card Monthly Card for that equipment and month refuses the log. A daily log for a future day
  is refused whatever its hours or loads (a zero-hour future log used to hold the duplicate-guard slot). The project
  and company error no longer names the other company. Review roles are not restricted by the back-fill rule. Also:
  the mobile equipment search error and the review error no longer disappear (frontend only), and unused Arabic
  msgids were removed or reworded. Rollback: revert the pull request (code and one field flag).
- **Server rule: a Card Operator logs only the equipment he operates** (issue #359). `card.daily_log.check_operator_equipment`
  runs in `validate` of Card Daily Log, so it covers Card Mobile, REST and Desk. Before, the DocPerm `if_owner`
  limited whose log an operator could read and write, not which machine he could put on it. A user who is only a Card
  Operator is refused (PermissionError) for equipment he does not operate (the machines of the log month and of today);
  an extra role such as Card User does not lift the rule. The limits of the exceptions: a draft keeps its stored rows
  only while its project and date are unchanged, and a correction keeps the rows of the log it amends only when that
  log has the same company, project and date and the user prepared it. A row without equipment is a validation error.
  Users with Card Supervisor, Card Manager or System Manager are not limited. Rollback: revert the pull request.
  The entry reads return the company of the Project, never the equipment's company (a Card Equipment field of level 1),
  and bound their lists with a `truncated` flag; a return reason is limited to 500 characters on the server.

### Migration
No patch (`card/patches.txt` is unchanged). `bench migrate` syncs one DocType JSON, `Card Daily Log Settings`: the
field `self_approval_rule` becomes hidden and read-only (no column is added or removed and no stored value changes).
Run `bench build --app card`, `bench --site <site> clear-cache` and restart so the new Card Mobile files are served.
Rollback: run the previous image (v4.16.0); there is no data to undo.

## [4.16.0] — 2026-11-29

> **Prepared 2026-11-29** (release pull request open; tag and deployment need the Owner). Published ≠ deployed (see DEPLOYMENTS.md).
> Minor release on top of v4.15.0. Frontend only: Card Mobile (`/cdms`) gets one set of design tokens and motion
> (PR #379, FR-198). The only Python change is the version number. No schema, patch, fixture, endpoint, role,
> permission or locale change; Card posts no accounting entry. No money is shown on mobile (DEC-20261128-004). A draft
> daily log shows the amber pending colour (Owner approved, DEC-20261129-002). The palette follows the body text of the
> design document (the Owner kept it). Motion is off with `prefers-reduced-motion`. Card Mobile must be rebuilt for the
> change to show: run `bench build --app card`.

### Changed
- **Card Mobile visual polish: design tokens and motion** (PR #379, FR-198; Owner decision DEC-20261129-001 item 4).
  Reason: one consistent look and feel on the phone. Colour, type scale, spacing, radius and motion are defined once
  in `frontend/src/tokens.css` and the Tailwind theme (`frontend/tailwind.config.js`); the frappe-ui semantic
  variables follow them, so every component does. Every badge takes its colour from one mapping
  (`frontend/src/data/statusTone.ts`). Text colours pass WCAG AA (checked by `frontend/src/tokens.spec.ts`); the
  secondary text and status text colours are darker than the design draft where the draft failed AA. Motion uses CSS
  and Vue `Transition` only (transform and opacity, 150-300 ms): page transitions, staggered cards, press feedback,
  count-up numbers (`frontend/src/composables/useCountUp.ts`), skeleton loaders and a fade on filter change; all of it
  is off with `prefers-reduced-motion`. Logical properties keep Arabic and English correct. A draft daily log now
  shows the pending colour (amber) like every other draft. Files: `frontend/src/` (App, TopBar, BottomNav, pages,
  components, `tokens.css`, `motion.css`, `style.css`), `frontend/tailwind.config.js`; the docs screenshot set
  (`website/scripts/screenshots/`, `docs-screenshots.yml`) gets seven more mobile shots and a manual motion recorder.
  Impact: user interface only; no server code, API, permission, accounting or dependency change; no money is shown.
  Rollback: revert the commit.

### Migration
No patch. `bench migrate` writes nothing for this release. Run `bench build --app card` and restart so the new
Card Mobile files are served. Rollback: run the previous image (v4.15.0); there is no data to undo.

### Known limitations
- Not checked on a real phone by the Owner yet.
- Everything listed for v4.15.0 that this release does not change.

## [4.15.0] — 2026-11-29

> **Prepared 2026-11-29** (release pull request open; tag and deployment need the Owner). Published ≠ deployed (see DEPLOYMENTS.md).
> Minor release on top of v4.14.4. Card Mobile (`/cdms`) gets a profile page, a role-based home (phase 1, PR #373,
> FR-196) and a management view of fleet, projects and monthly cards (phase 2, PR #377, FR-197). Six new GET
> methods and one new POST method (`set_language`, own account only). No schema change, no role or DocPerm change; Card
> posts no accounting entry. **No money is shown on mobile to any role** (DEC-20261128-004), and the profile shows no
> currency (Owner 2026-11-29, DEC-20261129-001). A reviewer sees every machine (DEC-20261128-002). A Card Supervisor
> reads monthly cards on mobile without amounts (DEC-20261128-003). Card Mobile is rebuilt in this release (the first
> rebuild since v4.2.x); it also ships the FR-150 daily-log screens that were already in `main`. Run `bench build --app card`.

### Fixed (code review of the release pull request)
- `card/mobile_scope.py`: with System Settings "Apply Strict User Permissions" on, a Project User Permission no longer
  lets rows with an empty project through (same rule as `frappe.get_list`); new `strict_user_permissions()`.
- `card/locale/ar.po`: the Desk status "Posted" of Card Monthly Card is «مُرحَّل» again; the mobile badge "Submitted"
  is «مُقدَّم» (the two translations had been swapped).
- `set_language` refuses a language whose Language record is missing or disabled; the profile hides the language
  switch for Administrator (whose language is never changed).

### Added
- **Card Mobile profile page and role-based home** (issue #357, FR-196). The profile (`/cdms/profile`) shows the
  signed-in user's live data: name, employee ID, designation, company, branch, email, phone, the CARD roles the
  user actually holds with a one-line summary each, number format (no currency, Owner 2026-11-29), connection state, app version, a
  language switch (Arabic or English) and sign-out. The home adds, for review roles, fleet counts, items waiting for
  review and an expiring-documents alert; no money is shown to any role, Card Manager and System
  Manager included (owner decision DEC-20261128-004: the home does not compute or return revenue or cost). New methods in `card/mobile.py`: `get_profile` (GET), `get_home_context` (GET) and
  `set_language` (POST, own account only, Arabic or English, never the Administrator account). Review roles read
  through `card/mobile_scope.py`, deliberately not through the caller's own list permissions: the role read right, the
  permitted Company and Project User Permissions are applied; the Employee User Permission is not (a reviewer sees every
  machine, whoever operates it, DEC-20261128-002); any other User Permission that applies makes the read fail closed. Operators and Card User receive no KPI values. Pull request #373. Permissions: none
  changed, no role created ("Card Project Manager" of the mockups maps to Card Manager, owner decision 2026-11-28).
  Accounting, data and schema: unchanged; no GL entry. Rollback: revert the pull request (code only; a changed user
  language stays as the user set it). Profit, dues and every other amount are not shown on CARD Mobile (DEC-20261128-004).

- **Card Mobile management view** (issue #358, FR-197; stacked on #357). Card Supervisor, Card Manager and System
  Manager open Fleet (every active machine), Projects (machines, cards and hours of the month) and Monthly cards from the
  Home screen; the routes are reviewer-only and the server refuses everyone else. New GET methods in
  `card/mobile_management.py`: `get_management_context`, `list_all_equipment`, `list_monthly_cards`, `list_projects`.
  Reads use `card/mobile_scope.py`: read right (a document share does not count), permitted companies and Project User
  Permissions; a reviewer sees every machine whoever operates it (the Employee User Permission is bypassed on purpose,
  DEC-20261128-002, issue #358); any other User Permission that applies empties the result. No role receives any amount, revenue, cost or result (owner decision DEC-20261128-004: the endpoints do not
  compute or return money; the `money` flag of the filter options is removed), and the ownership field (permlevel 1) only to users who read that level.
  A Card Supervisor reads monthly cards and the card counts and hours on mobile only, read-only and without any amount (as every other role),
  through a fixed allowlist of non-money fields in `card/mobile_scope.py` (Owner decision 2026-11-28, DEC-20261128-003);
  no DocPerm was added, so Desk and REST still refuse him. No role, DocPerm or schema change; no GL entry. Rollback: revert the pull request. Not
  yet built: equipment detail tabs and per-equipment production. CARD Mobile shows no money to any role (DEC-20261128-004).

### Changed
- **The `modified` timestamp of the Page `card-monthly-posting` is raised** (`card/card/page/card_monthly_posting/card_monthly_posting.json`,
  2026-11-10 to 2026-11-29). The title in the file is already `Card Monthly Posting` (v4.14.4, application name `Card`,
  DEC-20261128-001), but the old timestamp meant that `bench migrate` did not import it again. With the new timestamp,
  migrate reloads the Page and the stored title reads `Card Monthly Posting`. No other field changes.

## [4.14.4] — 2026-11-28

> **Prepared 2026-11-28** (release pull request open; tag and deployment need the Owner). Published ≠ deployed (see DEPLOYMENTS.md).
> Patch release on top of v4.14.3. Two changes: Desk buttons on the Sales Invoice to link it to its monthly cards and to
> remove the link (PR #355, FR-194 and FR-195), and the application name `Card` in every language (PR #372, Owner
> decision 2026-11-28, WS-024). One new read-only method. No schema change, no role or DocPerm change; Card posts no
> accounting entry. The new Desk script and the changed Card Mobile files need `bench build`.

### Added
- **Desk buttons to link a customer Sales Invoice to its monthly cards and to remove the link (FR-194, FR-195;
  owner decision 2026-11-27).** On a submitted Sales Invoice the group `Card` shows `Link to monthly cards` for an
  Accounts Manager or a System Manager when the invoice is not linked, and `Remove link to monthly cards` for a
  System Manager when a person linked it. The link dialog lists the unlinked approved cards of the customer on the
  invoice projects, shows the invoice net and the selected total, and asks for a reason; the buttons call the
  existing `link_customer_invoice` and `unlink_customer_invoice`, which keep every check. New read-only method
  `card.gl.integrity.customer_invoice_link_info` (GET) with the gates of the candidates list; it writes nothing.
  New form script `card/public/js/customer_invoice_link.js` for `Sales Invoice` (`doctype_js`). No patch, no schema
  change, no role or permission change; Card posts no accounting entry. Owner approval of the UI is required before
  merge. Arabic wording in `ar.po`. PR #355. Rollback: code only; remove the release that adds it. The buttons write
  nothing themselves: only the link or the unlink that a user confirms in the dialog writes, and the existing
  methods keep their own checks and audit comments.

### Changed
- **The application name shows as `Card` in every language** (WS-013, FR-084; final Owner decision 2026-11-28,
  which reverses the decision of 2026-10-26 and PR #135 that made it `CARD`). `app_title`, the two apps-screen
  titles (`Card`, `Card Mobile`), the Card Mobile page titles and manifest, the Monthly Posting page title and every
  user-facing message that named the application now read `Card`. In every locale, msgid `Card` maps to
  `Card`, and every translation that wrote the name as `CARD` writes `Card`. Record names, routes (`/app/card`,
  `/cdms`), DocType, role and field names, the literal tax template name `CARD VAT <rate>% - <abbr>`, the workspace
  and report names that end with `(CARD)` and the Select value `All CARD approvals` are stored data and do not
  change. Patch `v4_1_3.remove_app_name_translations` now keeps site Translations of `Card` that read `Card` and
  removes the others (a site that already ran it is not affected). No schema change, no permission change, no new
  method, no accounting effect. Rollback: revert this change and release again.

## [4.14.3] — 2026-11-27

> **Published 2026-11-27** (tag `v4.14.3`, owner approval 2026-11-27). Published ≠ deployed (see DEPLOYMENTS.md).
> Patch release on top of v4.14.2. Translations and one display fix only (PR #354): the word `CARD` that v4.14.2 and
> v4.14.1 added to translations reads `Card` again (owner decision 2026-11-27), and a read-only `Workshop` value reads in
> Arabic in the Equipment Transport screens. The only record with no application change is the Production record of
> v4.14.2 (PR #353). No patch, no schema change, no fixture change, no hook change, no new method, no role or DocPerm
> change; CARD posts no accounting entry. One DocType form script changes and one DocType list script is new: see the
> release notes for how they reach the Desk.

### Changed
- **The word `CARD` added to translations in v4.14.1 and v4.14.2 is back to `Card`** (Owner decision
  2026-11-27: no global change of the spelling). In every `card/locale/*.po`, each msgstr added or changed since
  v4.14.0 that contained `CARD` now reads `Card`: 274 entries in 43 locales (ar 28, de 8, ur 7, five locales
  5 each, the rest 6 each). Older entries keep `CARD`, as do the msgid `Card` -> msgstr `CARD` rule, `CARD VAT`
  record names, `app_title`, fixtures and msgids. To keep every number card visible (FR-168), 175 older row-label
  translations ending "(CARD)" were set to "(Card)" so that they equal the new record-name translations.

### Fixed
- **A read-only `Workshop` value reads "ورشة صيانة" in Arabic** in the Equipment Transport form (destination and
  source place), its list view and the transport item grid (from place). The Select value is now translated with
  the DocType context (`frappe.meta.set_formatter` and a list-view formatter in `equipment_transport_list.js`).
  Report view, group-by sidebar and Kanban are not covered.

### Documentation
- `docs/releases/DEPLOYMENTS.md` records the Production upgrade to v4.14.2 (PR #353).

## [4.14.2] — 2026-11-27

> **Published 2026-11-27** (tag `v4.14.2`, owner approval 2026-11-27). Published ≠ deployed (see DEPLOYMENTS.md).
> Patch release on top of v4.14.1. Fixes only (Refs #340): the locking follow-ups of the customer and supplier
> invoice links, of the accrual Journal Entry link and of the monthly build (PR #349), the Arabic wording that no
> longer clashes with HRMS (PR #350), and about eighty CARD messages that now show in Arabic (PR #351). Records with no
> application change: the Production record of v4.14.1 (PR #348) and four replaced documentation screenshots
> (PR #347). No patch, no schema change, no fixture change, no hook change, no new method, no role or DocPerm change;
> CARD posts no accounting entry. The form script of the Card Cash Disbursement changes (the label of the status
> `Approved`): see the release notes for how it reaches the Desk.

### Fixed
- **Locales: About eighty CARD messages that had no Arabic entry now show in Arabic (refs #340).** `ar.po` gains the
  CARD-only messages of the GL integrity, cash payment, monthly card and supplier statement code. Generic words
  that frappe, erpnext or hrms already translate stay out of `ar.po`, so they keep their own wording site-wide.
- **Locales: three Arabic words and the cash payment status no longer replace HRMS wording; the override guard
  covers HRMS (follow-up of #340).** Reason: `card` loads last, so a plain `msgid` in `ar.po` replaces the same
  `msgid` of every other app on the site. Changes:
  - `ar.po`: `Deductions` (statement report column), `Workshop` (transport place option) and `Effective from`
    (operating group member label) move from plain entries to `msgctxt` entries of the CARD DocTypes and
    reports that use them. The two statement reports pass `context=` for the column, so CARD screens keep the
    CARD Arabic and HRMS keeps its own wording. A read-only `Workshop` value is drawn by Frappe with the plain
    text, so it shows the HRMS wording on a site that has HRMS.
  - `Approved` in `card_cash_disbursement.js` and in `cash_disbursement.py` passes the DocType context, so the
    status of a cash payment shows the CARD Arabic `معتمد`.
  - Tests: `test_no_generic_msgid_overrides` compares with every installed app that ships a `locale` folder
    (new helper `other_apps_with_locale`, with its own test); `GENERIC_WORDS` lists the three words.
  - `card/locale/main.pot` is regenerated with Frappe's own extractors (`frappe/gettext`, `version-16`, Babel
    2.16.0, run without a bench, `card/tests` left out) and merged with the old file. 146 old entries stay by hand because no extractor
    reads their source (workspace, number card and print format fixtures, and strings that left the code), and
    the 14 hand-set msgstr values stay because `test_every_new_msgid_is_translated_in_every_locale` reads them.
    A later `bench generate-pot-file` run drops these entries, so merge the old file again before a commit.
  - Docs screenshot tooling (`website/scripts/screenshots/`): `ci_bootstrap.py` adds the roles also to an
    existing demo user; `capture.mjs` also guards `/desk/query-report/` routes and records `requestfailed`
    events of the report run with their error text.
- **Locking follow-ups of the invoice links and of the monthly build (issue #340, PR #349).** Reason: the review
  of FR-194 and FR-195 left six points open. No schema change, no patch, no new method, one new message, no role
  or DocPerm change.
  - **Lock order and wide locks.** `card.gl.integrity.link_customer_invoice` found the active log of the invoice
    with a locking read filtered on `posting_doc`, which has no index: the read locked rows of other postings. New
    helper `_locked_invoice_log` reads the name plainly, locks that one row by its name and checks its state on the
    locked row (the sequence of `unlink_customer_invoice`). A link of the same invoice that another transaction
    committed after the snapshot is not visible to the plain read; new helper `_link_committed_meanwhile` reads it
    with a locking read on the unique `posting_key` of the Linked log (one index entry; key from the new
    `linked_posting_key` in `gl_posting_log.py`). The order is now the same on every path: the invoice row, the
    source rows in name order, then posting logs. `unlink_customer_invoice` locked the log before the cards; it now
    locks the cards first (their names come from a plain read of the source rows of the log, which never change).
    Not reordered: the link still locks the existing log of its own invoice before the cards and stops there,
    because the other order changes which refusal a caller gets. Accepted lock scope: the read that finds the
    active holder of a source (`card.gl.events.locked_active_holders`) filters on `source_name` and on the log
    status, which have no index, so it locks the GL Posting Source and GL Posting Log rows it scans until the
    transaction ends; other links and builds wait for it. This is accepted for this release (review of PR #349):
    the two tables are small, and a narrow lock needs an index on GL Posting Source, which is a schema change.
    `link_supplier_invoice` runs this read once for each source type, not once for each source.
  - **Amounts under the locks.** `link_customer_invoice` compared the invoice net and the card amounts from the
    snapshot it took before the locks. It now reads `base_net_total`, the header `project` and the lines of the
    Sales Invoice, and `customer_net_amount` and `project` of each card, with locking reads, and compares and
    stores those values. The invoice and each card are loaded from their locked rows
    (`frappe.get_doc(..., for_update=True)`), so the company, the customer, the posting date and the total of
    the invoice, and the company, the customer and the direction of a card, are the committed values in the
    checks and in the log. The credit note check is a locking read. If a credit note of the invoice is being
    submitted at that moment, the database can end one of the two transactions as a deadlock; that user
    repeats the action.
  - **Build path.** After `lock_sources`, `card.gl.posting._plan_monthly_posting` checked the holder of each source
    with a plain read (`_held_by_active_log`), which answers from the snapshot taken before the wait. It now uses
    the locking read `locked_active_holders`, so a build that waited for a link is refused and creates no draft
    invoice with a linked source.
  - **Candidates list.** `unlinked_customer_invoice_candidates` leaves out an invoice in another currency than the
    company currency (the link refuses it). The excluded invoices (active log, submitted credit note, opening
    invoice) are no longer passed as a `not in` list of names that grows with every logged invoice: the query of
    `frappe.get_list` (same permissions) gets three conditions (two NOT EXISTS, one on the opening flag). Same
    rows, same order, same paging.
  - **Supplier link parity.** `link_supplier_invoice` reads the Purchase Invoice and each source from the locked
    rows (`frappe.get_doc(..., for_update=True)`), uses the same two log checks and the locking holder read, refuses
    one source listed under two spellings and stores the name of the record in the log. One-year window:
    `card.reconciliation.cards_invoiced` read supplier posting logs only for the years around the period. That
    window is right for a built posting (its log carries the month of its cards). It is wrong for a Linked
    Purchase Invoice log: the log carries the date of the invoice, the link sets no limit between that date and
    the month of a card, and the customer side already reads Linked logs without the window (FR-194). Linked logs
    of both sides are now read without the window; each card still counts in its own month. A source entry
    without a text name is refused with the message of an empty list.
  - **Accrual Journal Entry link.** `card.gl.journal_link.link_accrual_journal` reads each card from its locked
    row and finds its holder with the locking read, as the two invoice links.
  - **Message.** `GLPostingLog.validate_builder_insert` compares the log with a plain read of the invoice. When
    that read and the locked invoice of a link differ (company, party, or a cancelled invoice), the user now
    gets "{0} changed while it was being linked; try again." (new message, `ar.po` and `main.pot`), not the
    text for a log created outside CARD. `GLPostingLog.validate` takes the key of a Linked log from
    `linked_posting_key`.
  - **`card/report_access.py`** imports `frappe.permissions`. `import frappe` alone does not load it, so
    `permitted_companies` failed with AttributeError in a console run without a request.
  - Tests: `card/tests/test_link_locking.py` (33 tests; a value committed by another transaction is simulated by
    patching the plain reads, one test connection cannot run two transactions).
  - Impact. Permissions: none. Accounting: none, CARD posts nothing; a link or a build that used a stale value is
    now refused. Data: no existing record changes; a new supplier link stores the record name of each source.
    API: no signature changes; `unlinked_customer_invoice_candidates` no longer lists invoices in another
    currency; the Equipment Supplier Statement and the supplier summary count a card that was linked to a
    Purchase Invoice dated more than one year from the card month as invoiced through Card.
  - Rollback: revert the commits; no data step. Links made meanwhile stay valid.

### Documentation
- Four documentation screenshots (Asset Mapping Review and Equipment Meter Reconciliation, English and Arabic) are
  replaced by captures taken after the report finished loading (PR #347, issue #266; fictitious data only).
- `docs/releases/DEPLOYMENTS.md` records the Production upgrade to v4.14.1 (PR #348).

## [4.14.1] — 2026-11-26

> **Published 2026-11-26** (tag `v4.14.1`, owner approval 2026-11-26). Published ≠ deployed (see DEPLOYMENTS.md).
> Patch release on top of v4.14.0. Fixes: the Card workspace draws all its number cards again (FR-168, PR #336), and
> every locale translates the navigation layer (PR #345). One addition: a System Manager can remove a wrong customer
> invoice link (FR-195, PR #344). The release has this one new method, and it is numbered as a patch release by owner
> decision 2026-11-26; under Semantic Versioning a new method is a minor change. One changed rule: the `posted` flag of a
> card stays 1 when a submitted posting log holds the other side without an invoice link on the card (a linked
> accrual Journal Entry), in the unlink and on the cancel paths. Documentation tooling: the screenshot capture
> (PR #336, PR #343). Records with no application change: the Production record of v4.14.0 (PR #341) and the captured
> documentation screenshots (PR #342). No patch, no schema change, no fixture change, no role or DocPerm change; CARD
> posts no accounting entry.


### Added
- **Unlink a wrong customer invoice link (FR-195, owner decision 2026-11-26).** Reason: a link made with
  `link_customer_invoice` (FR-194) could be removed only by cancelling the Sales Invoice, and a company under ZATCA
  cannot cancel a submitted Sales Invoice; the only way left was a data correction on the database, after which the
  invoice could not be linked again.
  - New method `card.gl.integrity.unlink_customer_invoice(invoice, reason)` (POST). It works only on a submitted
    Sales Invoice that is the posting document of an active GL Posting Log with origin Linked (customer side). A
    posting that CARD built (origin Built or empty) or a CARD credit note is always refused.
  - Authorization: System Manager only (Accounts Manager is refused) and read on the Sales Invoice (the System
    Manager role alone gives no read on it, so the caller also needs an accounts role); the company scope of the
    link (`permitted_companies` of the posting sources, Sales Invoice and GL Posting Log); read on every card of
    the link; a mandatory reason (HTML stripped).
  - Refusals, all before the first write (nothing is partly undone): the invoice is not submitted; no active link;
    the log names another document; cancelled-and-amended chain mismatch (another Sales Invoice has `amended_from`
    = this invoice, or an invoice up the `amended_from` chain of this one still has an active posting log; new
    helper `_check_unlink_chain`); a source of the log is not a monthly card; a card that is not submitted, is not
    marked posted, whose `sales_invoice` is not this invoice, or whose `gl_posting` is neither this log nor the
    active supplier-side log that holds the card (sub-rental). The message names the card.
  - Effect: on each card `sales_invoice` is cleared, `posted` is set to 0 (1 stays when the supplier side is still
    posted) and `gl_posting` is cleared when it points at this log, with `frappe.db.set_value(...,
    update_modified=False)` as `card.gl.events.before_cancel` does; `modified` and the amounts of the card do not
    change. The log is set to Cancelled and its `posting_key` is cleared; the log is never deleted. Its `remarks`
    keep the link text and get who, when, the reason, the invoice, the log and the cards with their amounts. One
    Info comment is added on the invoice and on each card (escaped). The invoice row, the log row (found with a
    plain read, locked by its name and checked again) and the card rows are locked in the order of the link; the
    invoice status, the log and the link fields of the cards are read under the locks. The amendment chain and
    the supplier-side log of a sub-rental card are plain reads.
  - `card.gl.events._other_side_still_posted` (changed): a card is still posted on the other side when a
    submitted posting log of that side holds it, also when the card has the link field of that side and it is
    empty. This is the case of a supplier side recognised by a linked accrual Journal Entry
    (`link_accrual_journal` sets `posted` without a purchase invoice). Without it, the unlink would clear
    `posted` on such a sub-rental card. The same function serves `card.gl.events.before_cancel` and
    `card.gl.journal_link.before_cancel`, so this also corrects the cancel of a linked or CARD-built invoice:
    `posted` now stays 1 on a card whose other side is held by a submitted posting log without an invoice
    link on the card.
  - `GLPostingLog.validate_builder_insert` (new helper `has_another_log`): a Cancelled Linked customer log of a
    Sales Invoice no longer stops a new Linked log of the same invoice. Every other existing log still does. This
    is what lets `link_customer_invoice` link the invoice again after an unlink (and after the manual data
    correction that the v4.14.0 documentation described).
  - Tests: `card/tests/test_unlink_customer_invoice.py`; the row of the method in `card/tests/test_bola_matrix.py`
    (cross-company call and refused roles). Docs: `docs/governance/ROLE-ACTION-MATRIX.md`, FEATURE-REGISTRY
    FR-195, the customer link pages of the site (English and Arabic), "What's new", the regenerated Reference
    pages. New strings in `card/locale/main.pot` with Arabic in `card/locale/ar.po`.
  - Impact: permissions — one new POST method for System Manager only; no DocType permission or role changes.
    Accounting — none: no GL Entry, no Payment Ledger Entry, no tax row; the Sales Invoice is not saved, cancelled
    or amended, and no ZATCA record is touched. Data — writes only the three link columns of the cards of the log,
    `status`, `posting_key` and `remarks` of the log, and Comment rows; no schema change, no patch, nothing for
    `migrate` to write. API — one new method; `link_customer_invoice` now accepts an invoice whose earlier link
    was removed. After an unlink the customer reports show the cards as not invoiced and the invoice as outside
    CARD again.
  - Rollback: reverting the code removes the method; it does not undo an unlink that was made. An unlink is undone
    with `link_customer_invoice` for the same invoice and cards (the first log stays Cancelled, a new log is
    written). With the older code, an invoice whose link was removed cannot be linked again by the method.
    Tested in CI without ksa_compliance; not checked on a Desk. Pull request: #344.

### Fixed
- **Locales: the navigation layer is translated in every language (follow-up of FR-168; owner decision
  2026-11-26).** Reason: the review of #336 found number card titles in English in Urdu, one label without its
  "(CARD)" suffix, and navigation text that most locales did not translate. Changes, locale files only:
  - `ur.po`: the 8 number card labels that were English are Urdu (row label and record name carry the same
    text, so the cards still show); the 6 other Number Card and Dashboard Chart names are Urdu too.
  - 42 locales (English included): the label "Loads last month (CARD)" keeps "(CARD)", as the English source
    label and the other number cards of the same locale do. Arabic labels carry no "(CARD)" and do not change.
  - 41 locales: 60 new entries each (53 in `bn`, `hi`, `ur`) for the titles of the 9 module sidebars, their links
    (CARD DocTypes, reports, pages) and the Number Card and Dashboard Chart names. Before, the sidebars showed in
    English and the workspace chart title in Arabic. `bn.po` and `hi.po` translate the 6 record names that were
    English. `en.po` gets a display name for the sidebar "Card Materials".
  - `ar.po`: the 36 empty entries are filled, 78 source strings without an entry are added (field labels and
    descriptions of the newer DocTypes, the report names "Equipment Meter Reconciliation" and "Asset Mapping
    Review"), and the second copy of "Card {0}" is removed (the catalogue kept the first copy, so no shown text
    changes). Ten generic words that are field labels or Select options of CARD DocTypes (Approved, Posted,
    Taxable, Installation, Exclusive, Inclusive, Built, Integrity, Origin, Replaces) are translated under
    `msgctxt "<DocType>"` (13 new context entries). Frappe uses the DocType as context for a field or section
    label, a list header and an option of an editable dropdown (`form/controls/base_input.js`,
    `form/controls/select.js`, `frappe._` in `translate.js`); it draws a read-only Select value and a list cell
    with the plain text (`form/formatters.js`), and CARD's own scripts call the plain form too. So "Posted",
    "Built" and "Installation" also have a plain entry: none of them is a msgid of the frappe, erpnext or hrms
    `version-16` catalogues, so nothing is overridden. The other seven words have no plain entry, because a plain
    entry would replace the wording of Frappe, ERPNext or HRMS on the whole site. "Approved" is an HRMS string:
    its plain form (a read-only status value, a list cell) shows the HRMS wording «تمت الموافقة», which is
    accepted.
  - `bn.po`, `hi.po`, `ur.po`: the 57 Arabic texts that showed in English (stored Select values such as «إيجار»,
    older workspace labels, one field description) are translated into Bengali, Hindi and Urdu. Stored values do
    not change; only the shown text does.
  - «بالمتر المكعب» was the English "Per m³" in `af`, `fi`, `id`, `nb`, `nl`, `sv` and `ur`; it is translated.
  - Every locale except Arabic gets the 12 Arabic labels of the older sidebar fixture
    (`card/fixtures/workspace_sidebar.json`; 9 new entries in `bn`, `hi`, `ur` and `en`).
  - Wording: Urdu uses one word for equipment («مشینری»), for last month («گزشتہ ماہ») and for reconciliation
    («مطابقت») in all its entries; "Worker Custody" in `es`, `it`, `pt`, `pt_BR`, `id` names tools entrusted to
    workers; German "Karten ohne internen Satz"; Serbian "Equipment Needs Summary" differs from "Equipment Needs
    Review".
  - Language coverage: `frappe` and `erpnext` (`version-16`) ship 40 `.po` files and `main.pot`, `hrms` a subset of
    them; CARD has all 40 plus `bn`, `en`, `ur`. No language was missing.
  Not changed: the full catalogue of forms and messages stays English and Arabic; ERPNext names in the sidebars
  and the generic word "Catalog" are left to Frappe and ERPNext; `main.pot` (it is older than the source and needs
  the bench i18n flow). Tests: new `card/tests/test_locale_navigation_layer.py` (fixtures, sidebars and locale
  files; no site needed): no entry twice, placeholders kept, navigation layer and number card labels translated,
  "(CARD)" kept, no Arabic text left in English, generic words under a context only, different names read
  differently, and no empty entry in the hand-written locales (`ar.po` and `en.po` are the full catalogues, where
  `bench update-po-files` writes empty entries). `TestNoArabicFallback` requires an Urdu-only letter in each
  `ur.po` translation, because Urdu is written in the Arabic script. Impact: display only. No fixture, DocType, role, permission, accounting, data or API change; no patch. A
  DocType or report of the sidebars now shows its translated name in these languages wherever Frappe shows the
  name. Rollback: revert the commits and compile the locale files again. Pull request: #345.
- **Card workspace: the hidden number cards show again (FR-168; found in issue 266).** Reason: Frappe draws a
  number card block of a workspace only when the label of its row equals the translated record name
  (`row.label == __(number_card_name)`; frappe `desk/desktop.py` `get_number_cards`, `views/workspace/blocks/block.js`
  `make`). Since v4.10.0 the row labels are English source text with their own translations, and the record names
  were translated in a different way or not at all. Result: in Arabic 4 of the 9 number cards were not drawn
  (customer value, supplier value, internal value, operating hours without rate), in English all 9, and no other
  locale matched all rows. Fix, locale files only: every `card/locale/*.po` now translates each number card
  record name as the label of its row (38 locales get 8 new entries, `ar.po` 4; `en.po`, `bn.po` and `hi.po`
  change their 8 existing ones; `ur.po` uses the English label text for both, because its names must stay free of
  Arabic script, `TestNoArabicFallback`), and the row label "Loads last month (CARD)" is translated as the record
  name "Loads last month". The 5 cards that Arabic users see today keep their text; the 4 hidden ones show with the
  labels FR-168 gave them. `card/fixtures/workspace.json` and the Number Card records are not changed, and no
  patch is needed: the new translations reach a site when the app's locale files are compiled (build or migrate),
  and no Workspace record is written, so a workspace customised on a site is not touched. Test:
  `card/tests/test_workspace_number_card_labels.py` (reads the fixture and every locale file; no site needed).
  Docs: the number card names in `website/src/content/docs/features/workspace-dashboard.md` (English and Arabic),
  "What's new", FEATURE-REGISTRY FR-168. Impact: display only. No role, permission, accounting, data or API
  change; each card still gets its value from its own permission-checked method, so a user without money read
  still gets no figure. Rollback: revert the commit and compile the locale files again. Pull request: #336.

### Documentation
- **Documentation screenshots: the failed per-m³ captures and the blank Arabic images (issue 266).** Reason: the
  capture run 45656288398 of 2026-11-25 failed the image gate. Three images per language were missing and seven
  Arabic images were the same plain white picture. Causes and fixes, in `website/scripts/screenshots/`:
  - `volume-billing-equipment-commercial`: the customer rate fields are on the tab "Cost and rental", and the
    capture stayed on the first tab. The shot now clicks the tab (`click`) and waits for the load volume field.
  - `volume-billing-card-totals`: "Total loads" is in the collapsible section "Accounting", which is closed when
    the form opens. The shot now opens the section (`expandSection`, new) and waits for the field.
  - `volume-billing-loads-card` (Arabic) and the white Arabic images: a new site draws charts and number cards as
    frappe-ui islands (frappe `version-16`, System Settings "Use Classic Charts" = 0). The value of an island is
    in a shadow root, which the capture cannot read, and every Arabic page with a chart was white. The CI site now
    uses the classic charts, as a site updated from an earlier version does (`ci_bootstrap.py`). The link between
    the islands and the white images is not proven without a run. `capture.mjs` now fails a shot whose image is
    one flat colour, so a blank page is never written as an image.
  - `reports-overview-sidebar`: the CARD workspace has no "Reports" heading. The shot now opens a report of the
    Reports sidebar (Unbilled Card Work).
  - `invoicing-posting-preview`: the posting screen lists only the parties the user can read, and the demo
    manager could read no supplier and no customer. The demo manager now also has the role Accounts Manager
    (`ci_bootstrap.py`, CI site only).
  - `scrollBlock` (new) sets where `scrollSel` puts its target.
  `volume-billing-loads-card` in English failed for a different reason: the English workspace drew no number card
  (see "Fixed" above). Files: `capture.mjs`, `shots.json`, `ci_bootstrap.py`. Tooling for the docs site only, run by the manual
  workflow `docs-screenshots.yml`: no application, permission, accounting, data or API change. Pull request: #336.
- **Documentation screenshots: two reports were captured on their "Loading..." screen (issue 266).** Reason: in
  the capture run 45859674403 of 2026-11-26 the images of `asset-mapping-review` and
  `meter-readings-reconciliation` showed "Loading..." in both languages, so the docs kept their earlier images
  (#342). The capture was not too early. Both reports need a role that reads Asset (`card/report_access.py`,
  `_role_reads`), and ERPNext `version-16` gives that read to Accounts User and Quality Manager only. The demo
  manager of the CI site had System Manager, Card Manager and Accounts Manager, so the server refused the two
  runs. Desk continues only when the run succeeds (frappe `version-16`, `query_report.js`, `refresh`): after a
  refused run the page keeps its loading screen, and the capture closed the error dialog. The run log has no
  server answer, so the refusal is read from the source and from the images (the address of both pages kept its
  first form, which Desk rewrites after each run that returns); the next run proves it. Fixes, in
  `website/scripts/screenshots/`:
  - `ci_bootstrap.py`: the demo manager also has the role Accounts User (CI site only).
  - `capture.mjs`: every report shot (`/app/query-report/...`) records the answers of
    `frappe.desk.query_report.run`. The shot is taken only when the last run succeeded, the loading screen is gone
    and the page shows rows, a summary or the "nothing to show" message. A refused run fails the shot with the
    HTTP status and the server message; a report that does not finish in 30 seconds fails the shot. No image is
    written for a failed shot.
  - `shots.json`: the two shots also wait for a report row (`waitSel`).
  Tooling for the docs site only, run by the manual workflow `docs-screenshots.yml`: no application, permission,
  accounting, data or API change. No image changes in this pull request; the images come from the next approved
  run. Rollback: revert the commit. Pull request: #343.

## [4.14.0] — 2026-11-26

> **Published 2026-11-26** (tag `v4.14.0`, owner approval 2026-11-26). Published ≠ deployed (see DEPLOYMENTS.md).
> Minor release on top of v4.13.0. An Accounts Manager or a System Manager can link an existing customer Sales
> Invoice to the monthly cards it bills (FR-194; two new whitelisted methods, no Desk button). Project Invoice
> Profitability counts only purchase lines on Expense accounts that are neither stock nor fixed asset, and shows the
> other purchase lines in an information column (FR-193). The PDF button of the report print page of the two
> statements uses the server PDF (issue 324). No patch, no schema change, no role or DocPerm change; CARD posts no
> accounting entry.


### Added
- **FR-194 — Link an existing customer Sales Invoice to its monthly cards (owner task 2026-11-26; PR #338).**
  A Sales Invoice that an accountant booked by hand in ERPNext can already bill CARD monthly cards. CARD had
  an official link for supplier Purchase Invoices (`link_supplier_invoice`, FR-090) and none for customer
  Sales Invoices: the Equipment Customer Statement showed such cards as "Not invoiced through Card" and the
  invoice as "ERPNext invoices outside Card".
  - New method `card.gl.integrity.link_customer_invoice(invoice, cards, reason)` (POST). It records that a
    submitted Sales Invoice bills the listed customer monthly cards. It writes one GL Posting Log (origin
    `Linked`, party type Customer, status Submitted) with one GL Posting Source row per card (`amount` = the
    card's customer net), sets `sales_invoice`, `posted` and `gl_posting` on each card through
    `card.gl.events.link_sources_on_submit` (the function the submit of a CARD invoice uses), and adds one
    Info comment on the invoice and on each card (who, when, reason).
  - Refused: an invoice that is not submitted, a return (credit note), a debit note, an opening invoice, an
    invoice in another currency than the company currency, an invoice that has a submitted credit note, an
    invoice that is already a CARD posting or linked; a card that is not submitted, of an open month, not
    billed to a customer, of another company, customer or project, already invoiced, already held by an
    active customer posting, or listed twice (also under another spelling of its name); card names that cannot be read; a missing reason.
  - Amounts. The invoice net total (company currency, before VAT) must equal the sum of the cards' customer
    net amounts within Card Settings `reconciliation_tolerance`, in total and for each project: the net of
    the invoice lines of a project (a line without a project takes the header project of the invoice) equals
    the customer net of the listed cards of that project, and no project of the invoice (and no line without
    a project) is left without cards. There is no option to accept a difference on the customer side.
  - Concurrency. The method locks the Sales Invoice row and the card rows. It reads the document status of
    the invoice, its active posting log, and each card's status, workflow state, invoice link and active
    customer posting again with locking reads, so a link, a cancel or a reopen that another transaction
    committed in the meantime is seen. `link_supplier_invoice` is not changed (the same re-reads on the
    supplier side are a follow-up).
  - New method `card.gl.integrity.unlinked_customer_invoice_candidates(company, limit_start,
    limit_page_length)` (GET, read only): for every customer that has customer-billing cards, the submitted
    Sales Invoices that CARD did not build and that have no link, the customer's unlinked cards on the
    projects of each invoice (at most 100 per invoice; `more_cards` says that there are more), and whether a
    tested set of cards covers the invoice by the rule of the link (`match` = `exact` or `none`). Returns,
    debit notes, opening invoices and invoices with a submitted credit note are left out. It writes nothing.
  - Reports: two small changes in `card/reconciliation.py`, no change in a report file.
    `cards_invoiced` reads the Linked Sales Invoice logs without its year window, so a card linked to an
    invoice dated much later still counts as invoiced in its own month. `invoices_outside_card` does not
    show the residual of a linked invoice when it is inside `reconciliation_tolerance` (a link accepted
    with a difference of 0.01 no longer leaves 0.01 under "ERPNext invoices outside Card"; this applies
    to supplier links too, and an accepted open difference above the tolerance still shows). With these, the
    Equipment Customer Statement and the Equipment Customers Summary count the linked cards as invoiced
    through Card and no longer count the invoice outside Card; Unbilled Card Work no longer lists the cards;
    Posting Source Integrity reports them as consistent. The customer closing balance comes from the ledger
    and does not change.
  - Impact. **Permissions:** both methods need the role Accounts Manager or System Manager (Accounts User is
    not enough), the company within the user's CARD and accounting scope, read on the invoice, the customer
    and every card, and the submit right on Sales Invoice. No role, DocPerm or DocType change. The log is
    inserted with `ignore_permissions` after this gate, as on the supplier side (no role can create a GL
    Posting Log). **Accounting:** none. No GL Entry, Payment Ledger Entry or tax row is written; the Sales
    Invoice is not saved or changed (a Comment row is the only new record that names it), so no ZATCA step
    runs. **Data:** one GL Posting Log, its GL Posting Source rows, three columns on each card
    (`sales_invoice`, `posted`, `gl_posting`) and the Comment rows. No card amount, rate, day, adjustment or
    workflow state changes. No patch, no schema change. **API:** two new whitelisted methods; no Desk button
    in this change.
  - Rollback. Reverting the code removes the two methods and keeps the links already made (they are read
    like every posting log). CARD has no method that removes a link. Cancelling the linked Sales Invoice
    frees the cards, as for every posting (`card.gl.events.before_cancel`); a company under ZATCA cannot
    cancel a submitted Sales Invoice, so a wrong link there needs a reviewed data correction by an
    administrator (see the invoicing page of the documentation site, "Undo a wrong customer link").
  - Tests: `card/tests/test_link_customer_invoice.py`; rows of the two methods in
    `card/tests/test_bola_matrix.py`.

### Changed
- **FR-193 — Project Invoice Profitability counts expense-account lines only (issue 53, PR #335; owner decision
  2026-11-26).** The report counted every submitted Purchase Invoice line as a project expense, also a purchase of
  stock or of a fixed asset. Such a purchase is not a cost of the period, so the expenses were too high and the
  margin too low.
  - **Project expenses** now holds only the Purchase Invoice lines that are booked to an Expense account and are
    neither a stock item nor a fixed asset. A line is not an expense when any of these is true: `is_fixed_asset`
    is set on the line; its item is a stock item (`Item.is_stock_item`; a line without an item is not a stock
    item); its `expense_account` is empty or is not an account of the report company with `root_type` =
    "Expense" (this covers stock, asset, capital-work-in-progress and liability accounts).
  - New column **Purchases not in expenses** (`not_in_expenses`, Arabic «مشتريات خارج المصروفات»), after Project expenses: the net amount of the other purchase lines, per project, on the row
    **No project** and in the total row. It is information only. Project margin = revenue − expenses, as before;
    the new column is not part of the margin or of the margin %. Project expenses + the new column = the net total
    of the purchase invoice lines, so the report still reconciles to the invoices: the column is the rounded net
    total of the purchase lines minus the rounded expenses, so the two columns add up exactly. A fourth, grey
    summary tile shows its total; the tiles Project revenue, Project expenses and Project margin do not include it.
    The column also holds lines that are neither stock nor asset (no account, or an account that is not an Expense
    account), so its label names no kind of purchase.
  - **Consumed stock is not in the expenses.** A stock item stays out of Project expenses and of the margin, also
    when it is booked to an Expense account and also when the stock was consumed on the project (for example
    diesel or spare parts bought as stock items). The report reads no stock issue. The margin can therefore be
    higher than the real one; the column shows the amount that was left out. The on-screen message and the
    documentation say this.
  - The on-screen message states the new rule and names the column. Unchanged: revenue, the project of a line,
    opening invoices not read, the rounding (unrounded sums, rounded once at the company currency precision), the
    roles and the server checks.
  - Functions: `card.analytics.purchase_project_totals` (new), `card.analytics._expense_accounts` (new),
    `card.analytics._invoice_project_lines` (the invoice read of `invoice_project_totals`, moved without change),
    `execute` and `get_columns` of `card/card/report/project_invoice_profitability/project_invoice_profitability.py`.
    The root type of the accounts and the stock flag of the items are read with `frappe.get_all` for the accounts
    and items of the invoice lines the user already read; they are classification facts, not user data.
  - Impact: permissions none (same roles, `resolve_company`, `can_view_ledger`, read on both invoice types);
    accounting none (read-only, nothing posted); data none (no DocType, field or patch); API none (the report
    result has one more column and one more summary tile). Figures: Project expenses and Project margin change for
    a project with stock, fixed-asset or non-expense-account purchase lines. Rollback: revert the pull request; no
    data to restore.
  - Tests: `card/tests/test_project_invoice_profitability.py`. Not checked on a Desk.

### Fixed
- **Statements: the PDF button of the report print page uses the server PDF (issue 324, PR #337, follow-up of
  PR #328; FR-089, FR-187).** On frappe 16.60 the report toolbar opens a print page, and its **PDF** button calls
  `frappe.views.ReportPrintView.download_pdf`. For a tree report that function sends the browser's HTML to
  `frappe.utils.print_format.report_to_pdf` (wkhtmltopdf) and never calls `report.pdf_report`, which the two
  statements replace. So the button users see still produced the PDF with broken Arabic letter joins, for the
  Equipment Customer Statement and for the Equipment Supplier Statement. Found by a browser check on Production
  after v4.13.0. The two report scripts now also route that button to their server PDF routes
  (`statement_pdf.download_pdf`, Chrome generator); the button of every other report is not changed.
  - Functions: `equipment_customer_statement.js`, `equipment_supplier_statement.js`: new
    `card_statement_print_page_pdf` (one click listener in the capture phase wraps
    `ReportPrintView.prototype.download_pdf` once, because the class is loaded with the print page, after the
    report script; the wrapper looks the report up in `frappe.card_statement_pdf_routes`).
  - Tests: `test_customer_statement_pdf.py`, `test_supplier_statement_pdf.py` (the report scripts carry the route
    for the print page). The click path itself is a browser behaviour: it was tried on a live Desk session with
    the download call intercepted; it has no automated test.
  - Impact: no server change; no new method; no role, DocPerm, accounting or data change. The PDF of the two
    statements is the fixed A4 page of the server route: the letter head and the other choices of the print page
    do not apply to it (the Print button still uses them).
  - Rollback: restore the previous code; the button uses the standard route again.

## [4.13.0] — 2026-11-26

> **Published 2026-11-26** (tag `v4.13.0`, owner approval 2026-11-25). Published ≠ deployed (see DEPLOYMENTS.md).
> Minor release on top of v4.12.2. A Monthly Card is approved only after its month ends, and a card of an open
> month can be reopened on its own number (FR-191); the equipment records who pays the maintenance (FR-192); a new
> read-only report, Project Invoice Profitability (FR-193). One patch (a Workflow State and two transitions; the
> Workflow is not activated), one new column (`tabCard Equipment`.`maintenance_on`). No role or DocPerm change; CARD
> posts no accounting entry.

### Added
- **FR-192 — Who pays the maintenance, on the equipment (issue 48; owner decision 2026-11-25, option 1).**
  The equipment recorded who pays the fuel and the operator, but not who pays the maintenance.
  - New field `Card Equipment.maintenance_on` (Select: empty, «المؤجر», «الشركة»; label "Maintenance charged
    to", Arabic «الصيانة على»; permlevel 1), next to "Operator charged to" in Operation standards. It is the
    same kind of field as "Fuel charged to". It is empty on existing and on new equipment until a user sets it.
  - The field is a commercial term (`COMMERCIAL_FIELDS` in `card_equipment.py`): a change of a value already
    set, also back to empty, needs a new reason, as for the fuel field. The first value on a saved equipment
    needs no reason (`FIRST_FILL_WITHOUT_REASON`), because every existing equipment starts empty. CARD never
    fills the field automatically.
  - Master data only. No code reads the field for a card, an invoice, a posting or a report. Maintenance
    expenses stay manual.
  - Impact: permissions none (the existing level 1 rules apply; no new role or DocPerm); accounting none; API
    none; data: one new empty column `maintenance_on` on `tabCard Equipment`, added by `bench migrate`, no
    patch. Rollback: the earlier code ignores the column; stored values stay in the database.
  - Tests: `card/tests/test_equipment_maintenance_payer.py`. PR #326.
- **FR-193 — Project Invoice Profitability report (issue 53, PR #327; owner decision 2026-11-25, option 1).** The owner asked
  for the revenue and the expenses of each project, read from the ERPNext invoices. CARD had the margin per
  equipment (Equipment Partial Margin) but no figure per project from all invoices.
  - New Script Report **Project Invoice Profitability**, read-only, for one company and one period (posting date),
    with an optional project. Revenue is the net amount (`base_net_amount`, company currency) of the lines of
    submitted Sales Invoices; expenses are the net amount of the lines of submitted Purchase Invoices. Credit notes
    and debit notes are negative lines, so they reduce their side. A line without a project takes the project of
    its invoice (the rule of `card.analytics.revenue_lines`); a line with no project at all is on the row
    **No project**, so the totals equal the net totals of the invoices. Opening invoices (`is_opening` = Yes)
    are not read: they carry balances of earlier periods. The sums are not rounded line by line; each figure is
    rounded once, at the precision of the company currency (`card.report_currency.currency_precision`). Columns: Project, Project name, Project
    revenue, Project expenses, Project margin, Project margin %; the last row is the total of all projects.
  - The report reads no Journal Entry and no GL Entry and estimates nothing. The margin is revenue minus
    purchase-invoice expenses. It is not the full net profit: payroll, depreciation, overhead and journal-entry
    costs are not included. Every Purchase Invoice line counts, also a stock or fixed-asset purchase. The report
    message says so.
  - The name is not "Project Profitability" because ERPNext ships a standard report with that name (based on
    timesheets and salary slips); a second report record with the same name is not possible.
  - Functions: `card/card/report/project_invoice_profitability/` (new), `card/analytics.py`
    (`invoice_project_totals`, `project_names`, new), `card/report_currency.py` (`currency_precision`, new),
    `card/card/sidebar/card_reports/card_reports.json` (one link), `card/locale/ar.po`, `card/locale/main.pot`. Tests: `card/tests/test_project_invoice_profitability.py`.
  - Permissions: no new role and no DocPerm. Report roles System Manager and Accounts Manager, the roles of
    Equipment Partial Margin. The server refuses a company the user may not see (`resolve_company`) and a user
    without General Ledger read on that company (`can_view_ledger`). A user who cannot read Sales Invoice or
    Purchase Invoice is refused too: a margin built from one side only would mislead. Invoices are read with
    `frappe.get_list`, so the user's own permissions and User Permissions apply. The name of a project is shown
    only for a project of the report company (`project_names`); a project of another company shows its ID only.
  - Accounting: none. Read only; nothing is posted or changed. Data: none; no new DocType, field or patch. API: no
    new whitelisted method.
  - Rollback: revert the commit. A site that already migrated keeps the Report record and the sidebar link until
    they are deleted by hand; they hold no data.

### Changed
- **FR-191 — A monthly card is approved only after the end of its month; saving is separate from approval;
  open-month cards can be reopened on their original number (owner instruction 2026-11-25).** Users submitted
  cards early in the month to see them in the supplier statement (`include_draft_in_reports` is 0, so the statement
  counts submitted cards only). A submitted card could then not take more days or payments without Cancel + Amend.
  - Rule (`card/approval_period.py`): the first permitted approval day is the first day of the month after the
    card's `month`/`year` (December -> 1 January). "Today" is the current UTC time converted to Asia/Riyadh with
    `zoneinfo`; the System Settings time zone is not read; creation and modified dates are not read. Checked first
    in `before_submit` (every submit route: form, `frappe.client.submit`, REST, bulk submit, `apply_workflow`) and
    in the final approval of an open-month card. No role is exempt, Administrator included. The end of a month
    never approves a card by itself.
  - Open-month state (`card/open_month.py`): new Workflow State "Open – month not ended" (docstatus 1). Reopen
    (`reopen_card`, `reopen_open_month_cards`; System Manager; only while the month has not ended; refused for a
    posted card or a card referenced by a Journal Entry, Payment Entry, GL Posting Log, Card Period Run or Card
    Cash Disbursement) keeps the card's name, rows, attachments and comments, withdraws the approval fields and
    writes an Info comment with the reason. No card is created, cancelled or amended.
  - On an open card, the day rows, additions/deductions and site location can be changed with Update After Submit
    (`allow_on_submit` on these fields and the computed totals in the DocType JSON; the state, approval, tier and
    editor fields stay closed and are written only by the two CARD actions). Each such save runs the card's calculation again (hours, days, amounts, additions, deductions, nets,
    approval tier, the submit-time snapshot `*_used`), records the editor for the separation-of-duties check and
    refreshes the party registries. An open card that is posted, held by a posting log or referenced by a financial
    document is not edited. Rates, equipment, project, parties,
    company, direction and period stay frozen (Frappe refuses a change). On an approved card nothing of this can
    change: `card.open_month.before_update_after_submit` refuses the change on every route (form, REST PUT,
    `frappe.client.set_value`, bulk update); a `workflow_state` sent by a client is refused. A day or adjustment
    row of a submitted card saved on its own (REST `/api/resource/<child>`, `frappe.client.save` of a child) changes
    nothing (`card.open_month.refuse_direct_row_update`), so every edit goes through the card's checks.
  - Final approval (`approve_open_month_card`, submit permission): refused before the month ends; runs the same
    separation-of-duties and approval-tier checks as a submit (`governance.before_submit`) and logs a delegate's
    approval (FR-163).
  - Fiscal-year window: last month's card is judged in its own fiscal year, so a December card of a calendar
    fiscal year can still be approved on 1 January.
  - Posting: `gl/posting.py` (`_supplier_sources`, `_customer_cards`) and `gl/period_run.py` (`_selection`) skip
    open-month cards (filtered in Python, so a card without a state is kept on every read path), and
    `gl/journal_link.py` refuses to link a supplier accrual Journal Entry to an open card.
  - Statements: Equipment Supplier Statement and Equipment Customer Statement label an open-month card
    "(Provisional – month open, not approved)"; drafts keep "(Draft)". Draft visibility still follows the existing
    `include_draft_in_reports` setting.
  - Form: before the month ends the form shows the rule and the earliest approval date and keeps Save as its main
    action; an open card shows a "Provisional" indicator and, after the month ends, an Approve button; a System
    Manager sees "Reopen for open month" on an approved card of an unfinished month. The form reads the rule from
    `card.approval_period.get_approval_eligibility` (GET, read permission).
  - Patch `v4_13_0.open_month_workflow_state` (idempotent): creates the Workflow State when missing and adds it as a
    submitted state of the "CARD Monthly Card Approval" Workflow. No Workflow transition is added. It changes no
    card and never activates the Workflow. Limitation: with an active Workflow, Frappe refuses the two state
    changes; activating the Workflow needs a follow-up decision for the open-month path.
  - Impact: permissions — no new role or DocPerm; the reopen needs System Manager. Accounting — none; CARD posts no
    GL. Data — none until a System Manager reopens a card. API — four new whitelisted methods (one GET, three
    POST). Rollback — revert the code; a reopened card is returned to "Approved" with `approve_open_month_card`
    after its month ends (or kept open); the Workflow State row stays (harmless).

### Documentation
- **Diesel: the estimated split of a project tank is display only (issue 31, owner decision 2026-11-25).** The
  diesel page (English and Arabic) says that invoices and the margin reports keep the diesel of a project tank at
  the project level, and that totals with an estimate are labelled (FR-185). No code change; no impact on
  permissions, accounting, data or the API.

## [4.12.2] — 2026-11-25

> **Published 2026-11-25** (tag `v4.12.2`, owner approval 2026-11-25). Published ≠ deployed (see DEPLOYMENTS.md).
> Patch release on top of v4.12.1, backward compatible. One fix: the PDF of the Equipment Customer Statement shapes
> Arabic correctly (issue 324). One new whitelisted method, POST only. No patch; no database change; no role, DocPerm
> or accounting change.

### Fixed
- **Equipment Customer Statement: the PDF action shapes Arabic correctly (issue 324, PR #328; FR-187 follow-up).** The PDF
  action of the report used the standard report route (frappe `report_to_pdf`, wkhtmltopdf), which drew the letter
  alef apart from the letter before it in some words. The report now sends its PDF action to a server route of its
  own, as the Equipment Supplier Statement does since v4.4.3: the browser posts the filters only, the server runs
  the report with the user's permissions, builds the page itself and renders it with the Frappe Chrome PDF
  generator. The layout is the one of the print format "Equipment Customer Statement A4"; the CSS is read from the
  report's print template. The Print action and the print format are not changed.
  - Functions: new `card/card/report/equipment_customer_statement/statement_pdf.py` (`download_pdf`,
    `methods=["POST"]`; `build_html`; it reuses the page margins and the number, period and meta-row helpers of the
    supplier module); `equipment_customer_statement.js` (`onload` replaces `pdf_report` for this report only).
  - Tests: `card/tests/test_customer_statement_pdf.py` (new: POST only, server-built HTML given to Chrome, report
    permission, company outside the User Permission refused, Link filter values checked, plain filter values only,
    empty PDF is an error, columns as the print format, escaping); `card/tests/test_bola_matrix.py` (new row).
  - Impact: one new whitelisted method, POST only. Its gate is the one of the supplier route: the report's roles,
    print on Card Monthly Card, the standard report run with its filter-value checks, and `resolve_company`. It
    never accepts HTML. It writes one Access Log row per PDF, as the standard report PDF does. No role or DocPerm
    change; no accounting change; no patch; no database change. The site needs the Chrome PDF generator that the
    CARD print formats already use.
  - Rollback: restore the previous code; the PDF action uses the standard route again.

## [4.12.1] — 2026-11-25

> **Published 2026-11-25** (tag `v4.12.1`, owner approval 2026-11-25). Published ≠ deployed (see DEPLOYMENTS.md).
> Patch release on top of v4.12.0, backward compatible. One fix: the Company settings row editor of Card Settings
> opens again (issue 320). No patch; no database change; no role, DocPerm or accounting change; no new whitelisted
> method.

### Fixed
- **Card Settings: the Company settings row editor opens again (issue 320, PR #321; FR-159 follow-up).** The child DocType
  `Card Company Settings` held a Table field, `approval_tier_thresholds`. The Desk form supports a table one level
  deep only: a grid looks its field up on the DocType of the open form (frappe `grid.js` `setup_fields`), finds
  none for a table inside a row, and `frappe.perm.get_field_display_status` then fails on `permlevel`. The row
  editor did not open, so no company setting could be changed in the Desk form. The server saves child tables one
  level deep too (`Document.update_children`), and `card.governance._company_tier_rows` has always read the
  threshold rows of the parent `Card Settings` by their `company` column. The section **Monthly card approval
  tiers** and the table `approval_tier_thresholds` now sit on `Card Settings` (same field name, label, child
  DocType and permlevel 1), below **Company settings**; each row names its company.
  - Functions: `card/card/doctype/card_settings/card_settings.json`,
    `card/card/doctype/card_company_settings/card_company_settings.json` (field moved);
    `card/card/doctype/card_settings/card_settings.py` (`COMPANY_TABLES`, `SCOPED_TABLES`,
    `SCOPED_CHILD_DOCTYPES`) and `card/hooks.py` (`permission_query_conditions`): the table follows the FR-133
    company scope of the other per-company tables, so a company-restricted user reads and changes the threshold
    rows of his companies only. `CardApprovalTierThreshold.has_permission` applies the same scope to a row read
    or saved on its own, as the other per-company rows do. New `CardSettings._validate_approval_tier_thresholds`:
    a save refuses a second row of a company with the same threshold amount or the same tier name. The field has
    no description under it. `card.governance` is not changed.
  - Tests: `card/tests/test_child_doctype_tables.py` (new, needs no site: no child DocType of CARD has a table
    field); `card/tests/test_approval_tier.py` (the field is on Card Settings; a save of Card Settings keeps the
    stored rows and stores a new one; duplicates are refused); `card/tests/test_settings_company_scope.py` (a
    company-restricted user: rows of other companies hidden on read and kept on save; add, change and move for
    another company refused; a row on its own refused).
  - Impact: no patch and no database change (a Table field has no column; `tabCard Approval Tier Threshold` is
    unchanged). Stored threshold rows already have the parent `Card Settings` and the parent field
    `approval_tier_thresholds`, so they show in the new table without a data move. No role or DocPerm change; the
    table stays at permlevel 1. No accounting change. No whitelisted method added or changed. The duplicate rule
    runs only when Card Settings is saved. Stored rows are not checked or changed by the upgrade; if a site has
    stored rows that break the rule, the next save of Card Settings is refused until the duplicate row is
    corrected or removed in the form, and the tiers apply at submit as before until then. Whether a site has
    such rows was not checked.
  - Rollback: restore the previous code. Threshold rows saved from the new table stay in the database and still
    apply at submit, but the previous form cannot show or edit them.
  - Not verified: no Desk site was available for this change; the row editor was not opened in a browser.

## [4.12.0] — 2026-11-25

> **Published 2026-11-25** (tag `v4.12.0`, owner approval 2026-11-25). Published ≠ deployed (see DEPLOYMENTS.md).
> Minor release on top of v4.11.1, backward compatible. Three new settings in Card Settings > Company settings, all
> off by default, so nothing changes until a company turns one on: loads on daily logs (FR-188), a second person
> for transports entered from evidence (FR-189), partner-owned equipment in the suppliers summary (FR-190). Three
> design documents (issues 44, 52, 300). No patch; six new columns with default 0; no role, DocPerm or accounting
> change; no new whitelisted method.

### Added
- **FR-188 — Loads on the daily log, opt-in per company (issue 44; owner instruction 2026-11-25: implement the
  concrete part behind a setting that defaults to off).** A machine billed to its customer per m³ (FR-166) needs
  loads on each working day. The daily log had no load field, so a card made from daily logs had zero loads until
  a person typed them on the card.
  - New per-company switch `Card Company Settings.daily_log_loads` (Check, default 0, permlevel 1). Off, also with
    no settings row: a daily log row with new or changed loads is refused, and the generation copies no loads to a
    card. This is the behaviour before this change.
  - On: `Card Daily Log Row.day_loads` and `night_loads` (Int, non-negative, permlevel 0, counts and not money)
    are accepted only for equipment whose customer rate type is per m³, and never on a future day
    (`card.daily_log._check_loads`). A day with loads is checked against the assignments like a day with hours
    (`_check_assignment`).
  - On: `card.daily_log_generation.generate_monthly_cards` copies the day shift loads to `loads_count` of the day
    shift card's day and the night shift loads to the night shift card's day (`_day_values`). A shift with loads
    and no hours gets its card (`_shift_has_hours`). Every card is saved through its own validation, so the FR-166
    rules decide. A log row without loads keeps a hand-entered load count of a day; an amended log replaces the
    loads of the log it amends (`_keeps_card_loads`). A cancelled log clears the loads of its day on a draft card
    (`_clear_stale`). A submitted card is never changed. `overwritten_days` entries get `old_loads` / `new_loads`
    and `cleared_days` entries get `loads` only when the switch is on.
  - A client that does not send the two load fields cannot erase them (`card.daily_log.keep_unsent_loads`). CARD
    Mobile sends rows without them, and a REST update would store 0. Rule: a load field that is `None` on the row
    when `validate` runs was not sent (Frappe sets every column that is not in the data to `None`, and casts
    numbers after `validate`); a sent 0 is 0. An unsent field of a stored row, matched by its row name inside
    this log, keeps the stored value. On a new log that amends another one (the corrected draft of CARD Mobile)
    it takes the value of the amended log's row of the same equipment, and only when the amended log has the
    new log's company, project and date (`_load_baselines`): another `amended_from` gives no loads, so the
    switch and the per-m³ rule are checked as for any new loads. The Desk form always sends the two fields: its
    `validate` event (`card_daily_log.js`) sets an emptied load field to 0, so emptying a field on the form
    clears it.
  - After the switch is turned off, a log that holds loads is still saved while its loads are unchanged or
    cleared; only new or changed loads are refused (`_check_loads`). The form then shows the two fields read
    only on a log that holds loads.
  - A day cleared because its log is no longer Approved: with the switch on its loads are cleared. With the
    switch off (turned off after loads were copied) the load count is cleared only when it equals the loads of
    that log's row (`_clear_stale`, `_log_loads`): it came from the log. Another count is a hand entry and is
    kept. The same rule applies, with the switch off, to a day now set from another log (the corrected log):
    a load count equal to the loads of the earlier log named in the day's notes is set to 0 and reported in
    `overwritten_days` (`_apply_days`, `_loads_of_earlier_log`). A company that never used the switch has no
    loads on its logs, so nothing changes for it.
  - The form shows the two fields from an onload flag (`CardDailyLog.onload`); a new log shows them after its
    first save. CARD Mobile has no load fields yet and no `frontend/` file changed.
  - Permissions: no new role, DocPerm or whitelisted method. Accounting: none (draft cards only; no invoice or GL
    code changed). Data: three new columns that default to 0, no patch, existing logs and cards unchanged. API:
    the result of `generate_monthly_cards` gains the keys above only when the switch is on.
  - Tests: `card/tests/test_daily_log_loads.py`. Not yet run on a site (written without a bench).
  - Rollback: set the switch to 0 (loads already copied to draft cards stay and can be edited by hand), or revert
    the commits; the three columns then stay in the database unused. Design:
    `docs/design/issue-44-daily-input-and-cards.md`.
- **FR-189 — Optional second person for transports entered from evidence (issue 52; owner instruction
  2026-11-25: implement what is concrete behind a setting that defaults to off).** Reason: a transport typed from a
  paper sheet or a WhatsApp message had no check by a different person. Design:
  `docs/design/issue-52-intake-from-paper-and-whatsapp.md` section 4.
  - New field `Card Company Settings.require_intake_second_person` (Check, default 0, permlevel 1), label
    "Transport from evidence needs a second person". Off, and for a company without a settings row: nothing changes.
  - On for the transport's company: an Equipment Transport that carries intake provenance (FR-146: a source key, a
    received time, an evidence file or a channel other than Manual) is not submitted by a user who entered it. The
    submit is refused with a translated message; another user who may submit transports submits it. A transport
    without provenance is not affected. No user is exempt.
  - New field `Equipment Transport.intake_declared` (Check, default 0, hidden, read only, `no_copy`): the server's
    record that a transport was entered from evidence. `card.intake._set_intake_declared` writes it in `validate`:
    1 from the first save that carries intake provenance, kept from the stored row, taken from the transport a new
    amendment amends, never taken from the request and never back to 0. So an enterer who empties the intake
    fields in a draft save stays under the rule (security review finding). The flag is frozen after submit with
    the other intake fields (`freeze_submitted_intake`).
  - Functions: `card.intake.check_second_person` and `has_intake_provenance` (new), `IntakeSecondPersonError`
    (new, a `frappe.PermissionError`); `EquipmentTransport.before_submit` calls the check first, so form submit,
    REST with `docstatus` 1, `frappe.client.submit`, bulk submit and a workflow action all pass through it.
  - The enterers are the stored `owner` and the stored `edited_by` list (kept by the server on every save). The
    stored company and intake fields count with the ones sent, so a request that names another owner, editor or
    company, or removes the provenance, is refused too.
  - Impact: permissions — no role, DocPerm or endpoint added or widened; with the setting on, one user loses the
    submit of his own intake transport. Accounting — none. Data — one new column on `tabCard Company Settings`
    (default 0) and one new column on `tabEquipment Transport` (`intake_declared`, default 0); no patch, no
    backfill. The flag is written on the next save of a draft transport that carries intake provenance, also
    where the company setting is off (it has no effect there); submitted and cancelled transports do not change. API — no new endpoint; a refused submit
    returns a permission error (HTTP 403 on REST).
  - Tests: `card/tests/test_transport_intake.py` `TestTransportIntakeSecondPerson` (17). Not run on a bench in the
    build session; CI must pass before a merge.
  - Known limits: the rule covers transports that carried intake provenance on a save (a transport never marked
    as intake is a hand entry); a reviewer who changes values in the submit request itself may submit; an approval
    delegate (FR-163) of the enterer is a different user and may submit.
  - Rollback: revert the commits. The two columns and their values stay in the database and have no effect
    without the code. Turning the setting off restores the earlier behaviour at once.
- **FR-190 — Partner split in the Equipment Suppliers Summary, behind a company setting that is off (issue 300;
  owner instruction 2026-11-25: implement what is concrete behind a setting that defaults to off).** Reason: the
  owner wants to see which supplier machines belong to a partner and what their cards say the company owes.
  Design: `docs/design/issue-300-partner-owned-equipment.md` (section 4).
  - New field `Card Company Settings.partner_equipment_split` (Check, default 0, permlevel 1, section
    "Partner-owned equipment").
  - Off, or no row for the company: `equipment_suppliers_summary.execute` returns the same columns, rows, summary
    and order as before.
  - On for the report's company: each supplier row and the total row get `partner_equipment_count` and
    `partner_net`, and the summary gets the tile "Net cards (partner-owned)". A partner machine is a machine whose
    submitted card stores `ownership` = `طرف ثالث` (`card.constants.THIRD_PARTY`, fetched from
    `Card Equipment.ownership`).
  - Permissions: no role, DocPerm or report role changes. `partner_net` is card money: `strip_money` removes it
    from the columns, rows and summary for a user without read on permlevel 1 of Card Monthly Card
    (`role_reads_money`). The count stays, as the equipment count does.
  - Accounting: none. No ledger or salary read is added. Data: one new column in the company settings table,
    default 0, no patch. API: no new or changed whitelisted method. Company scope: `resolve_company`, unchanged.
  - Tests: `card/tests/test_partner_equipment_split.py`. Not run on a site before this commit.
  - Rollback: turn the setting off, or revert the commits. The column can stay. No data to restore.
  - Not included: the entitlement after deductions, the partner statement and a filter for partner machines
    only. They need the owner decisions listed in the design document.

### Documentation
- **Documentation screenshots: the demo seed dates its addition row (issue 266).** The capture run of 2026-11-25
  stopped in the seed: the demo addition had no `adjustment_date`, which is required since v4.10.0. Tooling only
  (`website/scripts/screenshots/seed_demo.py`).
- **Documentation screenshots: the duplicate captures are made distinct (issue 266; owner decision 2026-11-24: one
  capture run after the fix).** `website/scripts/screenshots/`: the workspace, monthly card, posting preview and
  diesel shots scroll to or open what each image is about (`scrollSel`, `clickTextAfter`, `waitSel`); a missing
  target fails the shot; the customer statement and the loads card must show real values; the demo seed submits
  the per-m³ card. Tooling for the docs site only, run by the manual workflow `docs-screenshots.yml`: no
  application, permission, accounting, data or API change.
- **Deployment record: the v4.11.1 upgrade of 2026-11-25 was rolled back in its window** (`docs/releases/DEPLOYMENTS.md`).
  The release itself passed every data check; a print check stopped the run because its baseline came from a stale
  cache. Production stays on v4.10.1. Documentation only.

### Migration
- No patch. `bench migrate` syncs the DocTypes: three Check fields on Card Company Settings (`daily_log_loads`,
  `require_intake_second_person`, `partner_equipment_split`), two Int fields on Card Daily Log Row (`day_loads`,
  `night_loads`) and one Check on Equipment Transport (`intake_declared`). Six new columns, all default 0 (an ALTER
  TABLE on three tables). No existing row changes. Then `clear-cache` and restart; no `bench build` (no `public/` or
  `frontend/` change).
- A site that goes from v4.10.1 straight to v4.12.0 also runs the migration of v4.11.1 (see that section): the Card
  Equipment accounting dimension stays off and nothing is created for it.
- Rollback target: the version the site ran before, code only. Older code ignores the new columns and settings;
  they keep their values. A transport that was marked `intake_declared` keeps the mark.

### Known limitations
- The three settings are off everywhere after the upgrade. Each one is a company decision.
- FR-188: CARD Mobile has no load fields yet; a new daily log shows the load fields on Desk after its first save.
- FR-189: a delegate of the enterer may still submit; a transport typed without any intake field is not covered.
- FR-190: the partner figures are a count and a card net only. The partner's entitlement after deductions and a
  partner statement are not built (owner decisions in `docs/design/issue-300-partner-owned-equipment.md`).
- Not yet seen on a real Desk: the three new settings and their screens (source and CI tests only).
- v4.11.1 was not deployed: its Production upgrade of 2026-11-25 was rolled back in its window (DEPLOYMENTS.md).
- Dependency scan at the release (Trivy 0.76.2): no HIGH or CRITICAL finding; 5 MEDIUM and 3 LOW in the build
  tooling of CARD Mobile (`frontend/yarn.lock`), not changed by this release.

## [4.11.1] — 2026-11-25

> **Published 2026-11-25** (tag `v4.11.1`, owner approval 2026-11-25). Published ≠ deployed (see DEPLOYMENTS.md).
> Patch release on top of v4.11.0, backward compatible. The Card Equipment accounting dimension is created only
> when Card Settings switches it on (FR-180, default off: an upgrade adds no dimension and no field). The card
> money level is checked in seven reports (FR-178, FR-179, FR-181). Plain additions and deductions save without an
> Adjustment type (FR-173). New A4 print of the customer statement (FR-187). The hour settings have no number in
> the code (FR-184). Loads show only on per-m³ cards (FR-186); diesel totals say when they include an estimate
> (FR-185); the Monthly Card print says "before VAT" (FR-174 follow-up); a period run notices a change of loads
> (FR-177); two party-portal hardening changes (FR-182, FR-183; the portal stays off). Three patches, none of
> which creates a document; no role, DocPerm or accounting change; one new read-only GET method.
### Added
### Added

### Changed
- **FR-184 — The hour settings have no number in the code (issue 50; owner decision 2026-11-24: a zero value means
  "must be configured").** `standard_month_hours`, `max_day_shift_hours` and `max_night_shift_hours` no longer fall
  back to 260 and 12 when Card Settings has no value or 0.
  - Standard month hours not configured: a per-month rate is refused with a message that names the setting, when
    an equipment's rate is set or changed (`approved_hourly_rate`; a save that does not touch the rate keeps the
    stored hourly rate), on either side of a Monthly Card (`_hourly_for`), and in the supplier statement's pricing
    of draft days (`card_value.exact_hourly_rate`). Never an amount of zero. The form shows 0 and the server
    refuses the save; `get_standard_month_hours` returns 0 then.
  - Shift limit not configured: the Monthly Card says so in a message (form saves only) and checks no limit; the
    daily log checks no limit. Every hour is still recorded and billed (the limit only ever warned).
  - So that no site changes behaviour, `after_install` and the test bootstrap store the DocType default (260, 12,
    12) of each hour setting that has no stored value (`card.settings.store_hour_settings_defaults`), and the
    one-time patch `v4_12_0.store_hour_settings_defaults` does the same and also replaces a stored 0 (the old code
    read 0 as the built-in number). From then on a 0 means "not configured".
  - Impact: permissions none; accounting none (a site with stored values prices as before; a site with none gets
    the same numbers stored); data: at most three Card Settings values; API: `get_standard_month_hours` can return
    0. Rollback: code only; the stored values stay and older code reads them.
- **FR-180 — The Card Equipment accounting dimension is created only when Card Settings switches it on** (Owner
  decision 2026-11-24; changes the automatic creation of FR-176 before any deployment of v4.11.0).
  - New Card Settings field `enable_card_equipment_dimension` ("Enable Card Equipment accounting dimension", Check,
    default 0, permlevel 2: System Manager writes). While it is off, `card.dimension.ensure_card_equipment_dimension`
    returns `"switched off"` and creates or enables nothing. This covers the patch
    `v4_11_0.ensure_card_equipment_dimension`, `after_install` and the manual bench command. An upgrade therefore adds
    no Accounting Dimension and no `card_equipment` field to the accounting doctypes.
  - To create the dimension later: back up, turn the switch on, then run
    `bench --site <site> execute card.dimension.ensure_card_equipment_dimension`. Turning the switch off afterwards
    removes nothing.
  - Patch `v4_11_1.record_card_equipment_dimension_switch` turns the switch on for a site that already has the
    dimension enabled, and writes nothing else.
  - Without the dimension, Equipment Supplier Statement with an Equipment filter shows its existing note (payments,
    VAT and other credits are not split by equipment); posting stays fail-closed (and off). The posting preflight
    message now names the switch. Saving Card Settings with the switch turned on while the dimension does not exist
    shows a message with the command (`CardSettings._explain_dimension_switch`).
  - A fresh install and a reinstall start with the switch off: a dimension that an uninstall disabled stays
    disabled until the switch is on and the command runs again.
  - Functions: `card/dimension.py` (`dimension_switched_on`, `ensure_card_equipment_dimension`, `_create_dimension`),
    `card/install.py` (`before_tests` turns the switch on for the test site), the two patches, `card_settings.json`.
  - Impact: permissions none; accounting none (no dimension, field or entry is created while off); data: one Card
    Settings value; API none. Rollback: code only; a dimension that was created is never deleted by CARD.

### Security
- **Party portal: explicit read check on the card reads (FR-182, issue 257, security review 2026-11-13 finding 7).**
  `card.portal.list_party_cards` and `get_party_card` read with `frappe.get_all` / `frappe.db.get_value`, which
  apply no DocPerm. They now return nothing unless the user's roles grant read on Card Monthly Card
  (`card.portal._reads_cards`: a role permission only; an owner-only read or a shared card does not count). The docstring of `get_party_card` said this already; it
  was wrong and is corrected. The portal stays off on every company (`enable_party_portal` = 0) and the portal
  roles have no read on the cards (owner decision O-16 is open), so nothing changes for any user today. Impact:
  permissions none (no role or DocPerm change; one more refusal); accounting none; data none; API none (the
  helpers are not whitelisted). Rollback: code only.
- **Party portal: an uncertain party resolves to no party (FR-183, issue 257, security review 2026-11-13 finding 8).**
  `card.portal.get_party_from_user` took the first Contact whose email is the user's. When several Contacts carry
  that email and point at different Suppliers / Customers, the database order decided whose cards the portal
  would show. It now reads every such Contact (`_contact_party`) and returns a party only when they all agree;
  otherwise `None`, so the portal shows nothing. Portal off on every company, so nothing changes today. Impact:
  permissions none; accounting none; data none; API none. Rollback: code only.
- **Equipment Customer Statement: field-level check of the Monthly Card money level (FR-178, #259, PR #296).** The report
  reads the cards with `frappe.get_all`, which applies no permlevel. When the user's roles do not read permlevel 1
  of Card Monthly Card (`card.report_access.role_reads_money`), the statement now leaves out the rate, hourly
  rate, customer amount, total volume (with the total loads it gives the level-1 load volume), additions,
  deductions and net, in columns, rows and the two summary tiles built on them (Total accrued (cards), Not
  invoiced through Card), with the existing `strip_money` helper. Days, hours and loads stay; the accounting tiles
  (GL, Sales Invoices made through CARD) keep their own gate (`can_view_ledger`). Equipment Customers Summary,
  Equipment Supplier Statement and Equipment Suppliers Summary: FR-179 below (#295). Impact:
  permissions none (no
  role or DocPerm changes; the four report roles read level 1, so their statement is unchanged); accounting none;
  data none; API none (same report, fewer keys for a user without level-1 read). Rollback: code only.
- **Card money level check for the summaries and the supplier statement (FR-179, #295; Owner decision 2026-11-24,
  option A).** When the user's roles do not read permlevel 1 of Card Monthly Card, no figure derived from card
  amounts reaches the browser:
  - Equipment Customers Summary: no accrued cards (`accrued`) and no part not invoiced through Card (`diff`),
    in columns, rows and the two tiles.
  - Equipment Suppliers Summary: no cards net (`net`) and no `diff`, in columns, rows and the two tiles.
  - Equipment Supplier Statement (`strip_card_money`): card, equipment, project and total rows lose rate, hourly
    rate, amount, additions, deductions and net. The summary items built on card amounts go: `net_cards`,
    `not_invoiced`, and in the date-range statement `period_net`, `previous_due` (balance carried from before
    the period) and `current_due`, which add card work to the ledger. Payment rows are accounting entries: their
    amount moves to a "Payment amount" column, and the Net column goes, so the A4 print and PDF use the hours
    layout and still list the payments with their note.
  - Both summaries sort by party code instead of the hidden card amount.
  Accounting items (GL balances, payments, VAT, other credits, invoices) keep their own gate (`can_view_ledger`).
  The A4 print skips the missing items. Impact: permissions none (no role or DocPerm change; every role of these
  reports reads level 1 today, so their reports are unchanged); accounting none; data none; API none (fewer keys
  for a user without level-1 read). Rollback: code only.
- **Card money level check for three more reports (FR-181, #301; Owner decision 2026-11-24).** When the user's roles
  do not read permlevel 1 of Card Monthly Card (`role_reads_money`), with `strip_money`:
  - Unbilled Card Work: no "Card amount not invoiced" (`amount`) and no tiles (both are sums of card nets). The list
    of cards, sides, parties and documents stays.
  - Card Settlement Status: no "Card net" (`net`) column and no "Cards net" tile.
  - Equipment Partial Margin: no `unbilled_revenue`, no `unbilled_rental` and no "Customer cards not invoiced yet"
    tile.
  Figures of accounting documents (the card's share of its invoice, paid, remaining, revenue, supplier rental
  recognised by a submitted document, margin) keep their own gate (`can_view_ledger`), as the Owner decided for the
  invoice-side figures on 2026-11-24. Impact: permissions none (no role or DocPerm change; the roles of these
  reports — System Manager, Accounts Manager, Card Manager — all read level 1, so their reports are unchanged);
  accounting none; data none; API none (fewer keys for a user without level-1 read). Rollback: code only.

### Added
- **FR-187 — A4 print of Equipment Customer Statement (issue 299; owner decision 2026-11-24: no hourly rate).** The
  customer copy of the supplier A4 statement: report Print Format `Equipment Customer Statement A4` and the report's
  HTML template (the same layout on both print paths), selected by default in the PDF dialog.
  - Columns: item, first and last operation, days, hours, the contract rate (customer rate type, then the rate),
    customer amount, additions and deductions (only when a row has one) and net. No hourly rate. Billable stopped
    hours only when a row has them. Loads and volume (m³) only when a row has them (cards billed per m³), so the
    amount can be checked.
  - Known limitation: the PDF button of this report uses the standard PDF generator. If Arabic letters come out
    unjoined in the PDF, use Print and "Save as PDF" in the browser (not verified on a real Desk yet).
  - Totals by stable summary keys only: the cards net and, when above zero, the work not yet invoiced through CARD.
    No ledger, reconciliation or server message is printed, and no system name.
  - The print follows the card money level (FR-178): a money column the report does not send is not printed.
  - Every summary item of the customer statement now has a stable `key`.
  - Functions: `equipment_customer_statement.html` / `.js` / `.py`, `card/card/print_format/equipment_customer_statement_a4/`,
    `card/locale/`. Tests: `card/tests/test_customer_statement_print.py`, `test_customer_reports.py`.
  - Impact: permissions none (the report's roles and gates are unchanged); accounting none (print only); data none
    (migrate imports the new standard Print Format); API: summary items carry `key`. Rollback: code only; the Print
    Format record stays until it is deleted by hand.

### Changed
- **FR-180 — The Card Equipment accounting dimension is created only when Card Settings switches it on** (Owner
  decision 2026-11-24; changes the automatic creation of FR-176 before any deployment of v4.11.0).
  - New Card Settings field `enable_card_equipment_dimension` ("Enable Card Equipment accounting dimension", Check,
    default 0, permlevel 2: System Manager writes). While it is off, `card.dimension.ensure_card_equipment_dimension`
    returns `"switched off"` and creates or enables nothing. This covers the patch
    `v4_11_0.ensure_card_equipment_dimension`, `after_install` and the manual bench command. An upgrade therefore adds
    no Accounting Dimension and no `card_equipment` field to the accounting doctypes.
  - To create the dimension later: back up, turn the switch on, then run
    `bench --site <site> execute card.dimension.ensure_card_equipment_dimension`. Turning the switch off afterwards
    removes nothing.
  - Patch `v4_11_1.record_card_equipment_dimension_switch` turns the switch on for a site that already has the
    dimension enabled, and writes nothing else.
  - Without the dimension, Equipment Supplier Statement with an Equipment filter shows its existing note (payments,
    VAT and other credits are not split by equipment); posting stays fail-closed (and off). The posting preflight
    message now names the switch. Saving Card Settings with the switch turned on while the dimension does not exist
    shows a message with the command (`CardSettings._explain_dimension_switch`).
  - A fresh install and a reinstall start with the switch off: a dimension that an uninstall disabled stays
    disabled until the switch is on and the command runs again.
  - Functions: `card/dimension.py` (`dimension_switched_on`, `ensure_card_equipment_dimension`, `_create_dimension`),
    `card/install.py` (`before_tests` turns the switch on for the test site), the two patches, `card_settings.json`.
  - Impact: permissions none; accounting none (no dimension, field or entry is created while off); data: one Card
    Settings value; API none. Rollback: code only; a dimension that was created is never deleted by CARD.
- **FR-186 — The loads figures show only on per-m³ cards (issue 264 part 2; owner decision 2026-11-24).** On the
  Monthly Card form, "Load volume used (m³)", "Total loads" and "Total volume (m³)" show only when the customer rate
  type is per m³ or the card already has loads (`depends_on` in `card_monthly_card.json`), and the Loads column of the
  days table follows the same rule (`card_toggle_loads_column` in `card_monthly_card.js`, also for a user who saved
  the column with "Configure columns"). A stored value is never hidden or cleared. The server rule is unchanged: loads
  are refused on a card that is not billed per m³. Impact: permissions none; accounting none; data none (no
  patch; migrate syncs the DocType); API none. Rollback: code only; the fields and the column show again.
- **FR-184 — The hour settings have no number in the code (issue 50; owner decision 2026-11-24: a zero value means
  "must be configured").** `standard_month_hours`, `max_day_shift_hours` and `max_night_shift_hours` no longer fall
  back to 260 and 12 when Card Settings has no value or 0.
  - Standard month hours not configured: a per-month rate is refused with a message that names the setting, when
    an equipment's rate is set or changed (`approved_hourly_rate`; a save that does not touch the rate keeps the
    stored hourly rate), on either side of a Monthly Card (`_hourly_for`), and in the supplier statement's pricing
    of draft days (`card_value.exact_hourly_rate`). Never an amount of zero. The form shows 0 and the server
    refuses the save; `get_standard_month_hours` returns 0 then.
  - Shift limit not configured: the Monthly Card says so in a message (form saves only) and checks no limit; the
    daily log checks no limit. Every hour is still recorded and billed (the limit only ever warned).
  - So that no site changes behaviour, `after_install` and the test bootstrap store the DocType default (260, 12,
    12) of each hour setting that has no stored value (`card.settings.store_hour_settings_defaults`), and the
    one-time patch `v4_12_0.store_hour_settings_defaults` does the same and also replaces a stored 0 (the old code
    read 0 as the built-in number). From then on a 0 means "not configured".
  - Impact: permissions none; accounting none (a site with stored values prices as before; a site with none gets
    the same numbers stored); data: at most three Card Settings values; API: `get_standard_month_hours` can return
    0. Rollback: code only; the stored values stay and older code reads them.
- **FR-185 — Diesel totals that include an estimate say so (issue 31; owner decision 2026-11-24: an estimated
  allocation is allowed, is always labelled, and a measured quantity always wins).** In Equipment Diesel
  Consumption, Equipment Diesel Analysis and the diesel box of the Monthly Card, the total that adds recorded and
  estimated litres is now labelled "Allocated litres (recorded + estimated)", and the cost built on it "Diesel cost
  (incl. estimated)". The separate columns "Recorded litres (direct fills)" and "Estimated litres (hours split)" are
  unchanged. No figure changes: a direct fill stays a recorded quantity and only a project-tank fill is split by
  hours. Posting and Equipment Partial Margin still keep tank diesel at project level. Impact: permissions none;
  accounting none; data none; API: two report column labels and one summary label changed (field names unchanged).
  Rollback: code only.
- **FR-174 follow-up — Monthly Card print: "before VAT" headers and the Card totals amounts** (owner decisions
  2026-11-22; PR #292).
  - The settlement table headers now say the figures are before VAT: «تسوية المورد (قبل الضريبة)» and «تسوية العميل
    (قبل الضريبة)» (English: "Supplier settlement (before VAT)", "Customer settlement (before VAT)"). The four rows
    and their amounts are unchanged.
  - The money cells of the Card totals box («الإجماليات»: rate, total amount, customer rate, customer amount) print
    with the company currency. The amounts print with two decimals (`3,600.00 SAR`), as the settlement rows. The
    rates keep the site's currency precision, so a rate such as 1,500.125 is never rounded (code review of #292).
    Hours, days, loads and volume are unchanged.
  - Functions: `card/card/print_format/card_monthly_card_print/card_monthly_card_print.json` (html);
    `card/locale/main.pot`, `card/locale/ar.po` (the two headers replaced; the old ones have no other use). Tests:
    `card/tests/test_print_formats.py`.
  - Impact: permissions none (the money gate FR-162 is unchanged); accounting none (prints only); data none (no
    patch; `bench migrate` reloads the standard print format); API none. The legacy format «كارت تشغيل شهري» is
    unchanged.
  - Rollback: code only; the previous headers and amounts print again after the rollback's migrate.
- **The billed-day helpers need an explicit loads rule (#264 part 1, FR-166 review y / z5, PR #297).** `is_billed_day`
  defaulted to counting loads and `billed_day_rows` to ignoring them. Both now take `include_loads` as a required
  keyword-only argument, and every caller states the rule it already used: the assignment guards
  (`card/transfer.py`, `Card Monthly Card`) and the customer reports pass True; the supplier statement, the suppliers
  summary, the supplier date-range statement and the posting pass False. No behaviour changes. Impact: permissions,
  accounting, data and API (whitelisted methods) none; a custom caller outside CARD that relied on the defaults
  now gets a `TypeError`. Rollback: code only. Part 2 of #264 (loads column on per-m³ cards only) is a Desk UI
  change and waits for the owner's approval.
### Documentation
- **Architecture pack: owner decisions of 2026-11-24, issue 54 merged into epic 40** (`docs/architecture/08-roadmap.md`
  sections 4 and 5, `docs/architecture/README.md`). Documentation only: no code, data, permission or accounting
  change.
- **One expense for several machines is split by hand (issue 48, owner decision 2026-11-24).** The maintenance page
  of the documentation site (English and Arabic) says how: one Purchase Invoice line per machine with the Card
  Equipment dimension. No code: standard ERPNext already does it.
- **Registry sync:** FR-137, FR-143, FR-152, FR-155, FR-157, FR-159 and FR-163 were still listed as not merged; their
  code is in v4.8.0. Statuses corrected to Implemented. The approval workflows stay inactive until the owner
  activates them per site (issue 35).

### Fixed
- **FR-173 — The optional Adjustment type no longer blocks a plain addition or deduction** (PR #285; owner report
  2026-11-21, reproduced on Production after the v4.10.1 deployment: «نوع الإضافة/الخصم … غير معرّف (أو معطّل) في
  إعدادات كارت»).
  - Root cause: the optional classification `Card Monthly Card Adjustment.adjustment_type_ref` (free text, label
    "Adjustment type" / «نوع الإضافة/الخصم») sat in the user's saved grid columns right next to the required operation
    selector `adjustment_type` ("Type" / «النوع»: إضافة / خصم). The site has no type configured in Card Settings, so
    any value typed there is refused on save (three refused saves on 2026-11-21; no value was stored).
  - Fix: `CardMonthlyCard.onload` sends the names of the enabled types of the card's company (read-only, names only;
    `configured_adjustment_types`). The form hides `adjustment_type_ref` (also from a saved column list) when that list
    is empty and no row has a value, and rebuilds the grid. Existing values are never hidden or cleared. The server
    validation is unchanged: an unconfigured value that is sent is still refused, with the v4.10.1 guidance.
  - Functions: `card_monthly_card.py` (`onload`, `configured_adjustment_types`, `get_adjustment_type_names`), `card_monthly_card.js`
    (`card_toggle_adjustment_classification`). Tests: `card/tests/test_adjustments_grid.py`
    (`TestOptionalClassification`).
  - Impact: permissions none; accounting none (formulas, lifecycle and stored amounts unchanged); data none (no
    patch); API: the form's `__onload` carries `adjustment_types` (type names of the card's company), and a new
    read-only `get_adjustment_type_names(company)` (`methods=["GET"]`; create or write on Monthly Cards and a permitted
    company) serves a new, unsaved card.
  - Code review of #285: the form keeps the type names per company (`adjustment_types_company` in the onload).
    It asks again on any company change, also on a saved draft. The state lives on the document, not on the
    reused form object, so a second new card asks too. A late answer for an earlier company is ignored. A failed
    call is not remembered, so the next refresh asks again. `get_adjustment_type_names` returns an empty list
    without a company.
  - Rollback: code only; the field shows again.
- **Period run: a change of loads makes the run stale (FR-177, #263, PR #294).** The period-run fingerprint version 1 did
  not cover the Monthly Card load fields, so moving or changing loads on a per-m³ card with the same amount left
  an approved run current. New runs use fingerprint version 2 (`card/gl/period_run.py`: version 1 plus
  `loads_count`, `total_loads`, `total_volume_m3`, `load_volume_used`). Version 1 is unchanged; a run built with it,
  or with no stored version, is still checked with version 1 (`check_current`, `period_gate._source_mismatches`).
  A source without load values has the same fingerprint in both versions. A draft or returned run is rebuilt on
  every save, so it moves to version 2 on its next save; submitted runs keep their version. A run with a version
  this code does not know is reported as changed (empty fingerprint) and refused by the posting gate, never an
  error. Impact: permissions none; accounting none (no document is created or changed; only the stale check of
  new runs is stricter); data none (no patch); API none. Rollback: code only; code older than this change has no
  version 2 and fails with an error on a version 2 run, so cancel and amend (rebuild) such runs after a rollback.

### Documentation
- **Architecture pack: owner decisions of 2026-11-24, issue 54 merged into epic 40** (`docs/architecture/08-roadmap.md`
  sections 4 and 5, `docs/architecture/README.md`). Documentation only: no code, data, permission or accounting
  change.
- **One expense for several machines is split by hand (issue 48, owner decision 2026-11-24).** The maintenance page
  of the documentation site (English and Arabic) says how: one Purchase Invoice line per machine with the Card
  Equipment dimension. No code: standard ERPNext already does it.
- **Registry sync:** FR-137, FR-143, FR-152, FR-155, FR-157, FR-159 and FR-163 were still listed as not merged; their
  code is in v4.8.0. Statuses corrected to Implemented. The approval workflows stay inactive until the owner
  activates them per site (issue 35).

### CI
- **GitHub Actions versions (Dependabot #243, #244, #245, #279 in one change).** `docs.yml`: `actions/checkout`
  v4 → v7, `actions/upload-pages-artifact` v3 → v5 and `actions/deploy-pages` v4 → v5 (one Pages deploy, so the
  pair moves together). `docs-screenshots.yml`: `actions/upload-artifact` v4 → v7 (as `upgrade-rehearsal.yml`
  already uses). Workflow permissions unchanged. No application, permission, accounting, data or API change.
  Rollback: revert the workflow lines.

### Tests
- **Child-row integrity test follows frappe 16.61.0 (#293).** Since frappe version-16 16.61.0 (commit `e874c9d8d`,
  "submit, cancel and rename check permission on the stored document"), frappe refuses an operator's
  `frappe.client.bulk_update` of a submitted child row with `PermissionError` before CARD's foreign-row guard runs.
  `test_operator_child_bulk_update_cannot_take_an_approved_row` accepts either refusal and still checks that the row
  and both documents are unchanged; the guard on that route stays proven for the supervisor. The `bulk_update` test
  helpers keep the traceback of an unexpected failure. Only a PermissionError raised by frappe's
  `check_docstatus_transition` counts as the other refusal. Test code only: no application, permission,
  accounting, data or API change. Rollback: revert the test change; with frappe 16.61.0 or later the test then
  fails again.

### Migration
- Patches on `bench migrate`:
  - `card.patches.v4_11_0.ensure_card_equipment_dimension` runs on a site that comes from v4.10.x. With the Card
    Settings switch off (the default) it creates nothing: no Accounting Dimension, no `card_equipment` custom
    field, no ALTER TABLE.
  - `card.patches.v4_11_1.record_card_equipment_dimension_switch` writes one Card Settings value
    (`enable_card_equipment_dimension` = 1) only on a site that already has the dimension enabled. On any other
    site it writes nothing.
  - `card.patches.v4_12_0.store_hour_settings_defaults` stores the DocType default of `standard_month_hours` (260),
    `max_day_shift_hours` (12) and `max_night_shift_hours` (12) in Card Settings where the value is missing or 0.
    It replaces no value above 0. (The patch folder is named after the version it was first planned for.)
- DocType sync: one new Card Settings field (a Single: no table column); `depends_on` on three Card Monthly Card
  fields; the new standard Print Format `Equipment Customer Statement A4`; the standard print formats that changed
  are reloaded. Then `clear-cache` and restart; no `bench build` (no `public/` or `frontend/` change).
- To create the dimension later (a separate, backed-up step): turn on "Enable Card Equipment accounting dimension"
  in Card Settings, then run `bench --site <site> execute card.dimension.ensure_card_equipment_dimension`.
- Rollback target: the version the site ran before (v4.10.1 `d58f6b7`), code only. Older code ignores the new Card
  Settings value and reads the stored hour settings as before. A period run built with fingerprint version 2 fails
  on older code: cancel and amend (rebuild) such runs after a rollback. The print formats keep the v4.11.1
  template until they are reloaded from the older JSON; the new Print Format record stays until deleted by hand.

### Known limitations
- While the dimension is off, Equipment Supplier Statement with an Equipment filter does not split payments, VAT
  and other credits by equipment (it says so in a note), and posting stays refused by its preflight.
- Figures of accounting documents (invoices made through CARD, the card's share of its invoice, paid, remaining,
  revenue, recognised supplier rental) stay visible to ledger readers without the card money level (owner decision
  2026-11-24). For an invoiced card they can equal the card amount.
- Not yet seen on a real Desk (source and CI tests only): FR-173 (hiding the optional Adjustment type from saved
  grid columns), FR-186 (loads column and fields), FR-187 (the A4 customer statement print, also its Arabic PDF).
- Dependency scan at the release (Trivy): no HIGH or CRITICAL finding; MEDIUM and LOW findings only in the build
  tooling of CARD Mobile (`frontend/yarn.lock`), not changed by this release.

## [4.11.0] — 2026-11-22

> **Published 2026-11-22** (tag `v4.11.0`, owner approval 2026-11-22). Published ≠ deployed (see DEPLOYMENTS.md).
> Minor release, backward compatible: the supplier statement for a date range (FR-175), payments linked to an
> equipment through the Card Equipment accounting dimension (FR-176), the Monthly Card form shows the server's
> amount (FR-175) and clearer Monthly Card print totals (FR-174). One patch (the accounting dimension: empty
> columns on the ERPNext accounting tables); no permission or accounting change; one new read-only GET method.

### Added
- **FR-176 — Supplier payments linked to an equipment** (owner request and decisions D1–D3, 2026-11-22).
  - The app creates the official ERPNext Accounting Dimension **Card Equipment** itself: patch
    `v4_11_0.ensure_card_equipment_dimension` on migrate and `after_install` on a fresh install (idempotent, never
    mandatory). ERPNext adds the `card_equipment` field to its accounting doctypes (Journal Entry Account, Payment
    Entry, Purchase Invoice and its items, GL Entry and the others), so a payment can carry the equipment.
    Supersedes the earlier "manual step only" rule.
  - On uninstall the dimension is only disabled (its fields become read-only); it and the values in the ledger are
    never deleted. A reinstall enables it again.
  - Equipment Supplier Statement (date range): with an **Equipment** filter, payments, other credits and the balance
    count only the supplier entries that carry that equipment; the VAT of a CARD purchase invoice is allocated by the
    share of its line net that carries the equipment. Untagged supplier payments are never deducted: they show as
    «Payments not allocated to an equipment (not deducted)» (up to the end date); untagged other credits show as
    information only. A **Project** filter works the same with the entry's project. Without these filters every
    supplier entry counts, as before. The printed A4 statement prints the information lines as notes.
  - With both filters an entry counts only when it carries both the equipment and the project (a project-only
    payment is never deducted from one equipment, so never from several). The VAT of CARD invoice lines without the
    equipment/project shows as information. A site without the dimension says so and does not split by equipment.
  - Disabled (uninstall), the dimension's fields become read-only and keep their values; enabled again by a
    reinstall or the manual command. Known limitation: they stay Link fields (frappe refuses to change a custom field
    from Link to Data), so after an uninstall they point at the deleted Card Equipment DocType; check the effect on
    documents that carry a value before any uninstall (accepted by the owner 2026-11-22; uninstalling CARD is not
    planned).
  - The month statement (no from/to dates) applies the same rules to its ledger lines (owner decision 2026-11-22,
    follow-up PR): with an Equipment/Project filter, Opening balance, Accrual entries, Paid and the closing balance
    count only the supplier entries that carry the selected equipment/project; the credit of a CARD posting counts
    by what it bills (a purchase invoice by its line share, a linked accrual Journal Entry by its cards); untagged
    payments show as «not deducted» and untagged credits (also the untagged part of a CARD posting) as information.
    Without these filters the month statement is unchanged. Functions: `statement_period.scoped_month_ledger`,
    `_card_voucher_shares`; tests in `card/tests/test_supplier_statement_range.py`. Impact: read-only report lines;
    no permission, accounting, data or API change beyond the summary keys above. Rollback: code only.
    Pull request: #290.
  - Pull request: #289.
  - Functions: `card/dimension.py` (`set_card_equipment_dimension_disabled`, docstring), new patch
    `card/patches/v4_11_0/ensure_card_equipment_dimension.py`, `card/install.py` (`after_install`,
    `before_uninstall`), `card/hooks.py` (`before_uninstall`), `statement_period.py` (`supplier_ledger`,
    `_scope_match`, `_scoped_item_share`), `equipment_supplier_statement.py`, `.html`, `statement_pdf.py`, the A4
    print format JSON; `main.pot`, `ar.po`. Tests: `card/tests/test_card_equipment_dimension.py` (new),
    `card/tests/test_supplier_statement_range.py`.
  - Impact: permissions none; accounting none (no document, amount or GL entry is written; the dimension is a field
    the accountant fills); data/schema: one Accounting Dimension and ERPNext's standard empty `card_equipment` column
    on each accounting table (`bench migrate` alters those tables); API: new summary keys `unallocated_paid`,
    `unallocated_other`.
  - Rollback: the code rollback leaves the dimension and its empty or filled columns in place (harmless, ERPNext
    standard); it can be disabled from the Accounting Dimension form. Removing it would drop the columns and their
    values, so it is never removed automatically.
- **FR-175 — Equipment Supplier Statement for a date range (interim settlement)** (owner request 2026-11-22).
  - New optional filters `from_date` / `to_date`. When both are set they override the month filters; without them
    the report works exactly as before (same rows, same summary keys).
  - Work of the range: only the card day rows dated inside it (drafts when «Include drafts» is on; cancelled cards
    never). A partial range prices its billed hours with the card's exact hourly rate (rate ÷ daily hours, e.g.
    425 ÷ 8 = 53.125, never the 2-decimal rate); a per-day «Full day» card bills its days; a range that holds the
    whole card uses the card's stored amount. Additions and deductions count by their own date (supplier side;
    Cash paid rows skipped; a row without a date counts on its card's last day).
  - Payments: the submitted supplier debit entries of the range (date, voucher, remark, amount), shown as a
    «Payments in the period» group on screen and as a table on the printed statement. Draft journal entries are
    never counted (GL Entry exists only for submitted documents; cancelled entries are skipped); the statement says so.
  - Balance (owner-approved rule 2026-11-22), summary keys `previous_due`, `period_net`, `period_vat`,
    `period_other`, `period_paid`, `current_due`: previous due = card work before the range + VAT of CARD purchase
    invoices posted before it + supplier credits CARD did not post − supplier debits before it; current due =
    previous due + period work + period VAT + other credits − period payments. Double-count guard: the credit of a
    submitted CARD posting (GL Posting Log) is never counted, as the card work already counts it; only its VAT is
    added (card work is before VAT). Card work follows the project/equipment filters; the ledger side is the whole
    supplier's (the statement notes it when a filter is set). Users without ledger access see the period net only.
  - Printed A4 statement (browser print and Chrome PDF): the period prints its own dates; the totals table under the
    amount columns shows the balance lines (VAT and other credits only when not zero); the payments table is hidden
    when empty; same approved print style, no new colours.
  - Functions: `card/card/report/equipment_supplier_statement/equipment_supplier_statement.py` (`execute`,
    `range_balance`), new `statement_period.py` (`date_range`, `range_work`, `supplier_ledger`, `previous_work`,
    `card_vouchers`), `equipment_supplier_statement.js` (two filters), `equipment_supplier_statement.html`,
    `statement_pdf.py`; `card/card/print_format/equipment_supplier_statement_a4/equipment_supplier_statement_a4.json`
    (same template); `card/card_value.py` (`exact_hourly_rate`); `card/locale/main.pot`, `card/locale/ar.po`.
    Tests: `card/tests/test_supplier_statement_range.py`.
  - Impact: permissions none (same report roles and ledger gate `can_view_ledger`); accounting none (read-only;
    reads GL Entry, Purchase Invoice and GL Posting Log, writes nothing); data none (no patch; the standard print
    format is reloaded by `bench migrate`); API: the report's filters and summary keys (additive).
  - Rollback: code only; the month statement is unchanged, so rolling back removes only the date-range statement.
  - Pull request: #287.

### Fixed
- **FR-175 — Monthly Card form shows the server's amount** (owner report 2026-11-22: a draft card showed net
  6,271.77 while the server stored 6,271.13).
  - The form priced hours with the equipment's 2-decimal `approved_hourly_rate` (53.13); the server prices with the
    exact rate (425 ÷ 8 = 53.125). The form now uses the exact rate the server uses (per day: rate ÷ daily hours;
    per hour: rate; per month: rate ÷ standard month hours, read through the new read-only GET
    `card.card.doctype.card_monthly_card.card_monthly_card.get_standard_month_hours`), so a saved card opens with
    the same values and is not marked unsaved.
  - Functions: `card/card/doctype/card_monthly_card/card_monthly_card.js` (`card_load_hourly`, `card_exact_hourly`),
    `card_monthly_card.py` (`get_standard_month_hours`, `methods=["GET"]`, Card Monthly Card read required).
  - Impact: permissions none (the endpoint returns one Card Settings number to users who can read monthly cards);
    accounting none (server pricing unchanged); data none; API: one new read-only GET method.
  - Rollback: code only.
  - Pull request: #287.
- **FR-174 — Monthly Card print: four clear settlement totals per side** (owner request 2026-11-21).
  - The default print format `Card Monthly Card Print` shows, for each billed side (Supplier settlement, Customer
    settlement), four rows in this order: «الإجمالي قبل الإضافات والخصومات» (`amount` / `customer_amount`), «إجمالي
    الإضافات», «إجمالي الخصومات» and «الصافي بعد الإضافات والخصومات» (the stored `net_amount` /
    `customer_net_amount`, printed directly, so the adjustments are applied once). Amounts print with two decimals
    and the company currency (`2,430.00 SAR`, `0.00 SAR`); the net row is larger, bold and on the header grey.
  - The printed additions and deductions now leave out Cash paid rows, as the server's totals do (FR-170: a cash row
    is recorded, not counted). Before, a card with a Cash paid deduction printed that deduction in the side total,
    so gross + additions − deductions did not match the printed net.
  - Functions: `card/card/print_format/card_monthly_card_print/card_monthly_card_print.json` (html, css);
    `card/locale/main.pot`, `card/locale/ar.po` (two new labels; the eight old side labels removed, no other use).
    Tests: `card/tests/test_print_formats.py`.
  - Impact: permissions none (the money gate FR-162 is unchanged); accounting none (prints only; stored amounts,
    formulas and invoice builders unchanged); data none (no patch; the standard print format is reloaded by
    `bench migrate`); API none.
  - Rollback: code only; the previous labels print again after the rollback's migrate.

### Migration
- One patch, `card.patches.v4_11_0.ensure_card_equipment_dimension` (post_model_sync): creates the Accounting
  Dimension Card Equipment (not mandatory) and ERPNext's standard empty `card_equipment` column on each accounting
  table (an ALTER TABLE per table). A site that already has it is left as it is; a second migrate changes nothing.
- `bench migrate` also reloads the two standard print formats (`Card Monthly Card Print`, `Equipment Supplier
  Statement A4`). Then `clear-cache` and restart; no `bench build` (no `public/` or `frontend/` change).
- Rollback target: v4.10.1 (tag commit `d58f6b7`), code only: v4.10.1 runs on the migrated data; the dimension and
  its columns stay (harmless; they can be disabled). A database restore removes them with every later change.

### Known limitations
- The date-range balance is computed from card work (before VAT) plus ledger figures; supplier invoices booked
  outside CARD are counted as other credits and flagged for reconciliation, never matched automatically.
- Payments recorded before the dimension carry no equipment: with an Equipment filter they show as not allocated
  (never deducted) until the accountant re-issues them with the equipment.
- After an uninstall of CARD the dimension's Link fields point at the deleted Card Equipment DocType (accepted by
  the owner 2026-11-22; uninstalling is not planned).
- A partial range of a card rounds its own amount to the halala; the parts of one card can differ from the card
  amount by 0.01.
- Not yet verified on Production: the owner's acceptance figures (R7, R8), the migrate time of the dimension patch
  and the Monthly Card form on a real Desk; post-deployment checks, read-only.

## [4.10.1] — 2026-11-21

> **Published 2026-11-21** (tag `v4.10.1`, commit `d58f6b7`). Published ≠ deployed (see DEPLOYMENTS.md). Patch
> release on top of v4.10.0: backward compatible, no API, permission, DocType, schema or accounting change.

### Fixed
- **FR-172 — Additions and deductions table: the date column and the live totals** (owner report 2026-11-21; PR #282).
  - The required `adjustment_date` column was missing for users who had saved their own grid columns for the table
    before v4.10.0: Frappe shows only a user's saved `GridView` columns, so a new column never appears for them.
    Patch `v4_10_1.show_adjustment_date_in_saved_grid_columns` (post_model_sync) puts `adjustment_date` first (after any pinned columns) in
    every saved column list of `Card Monthly Card Adjustment` that lacks it; the other columns, their order and
    widths are kept; the user-settings cache is synced first and cleared after (as frappe's own user-settings
    patches do). A second run changes nothing.
  - The form now recalculates `customer_net_amount` live (customer amount + customer-side additions − customer-side
    deductions), as it already did for `net_amount`, and recalculates when a row's `side` or `is_cash_disbursement`
    changes. Before, a card rented to a customer showed no change in its balance until it was saved. A sub-rental
    row counts in its side's net once its side is chosen (it still counts in the two totals), a row with no amount yet is
    not counted, and a new card shows the customer net after its first save (the customer amount is the server's).
  - A refused save of a Draft card with additions/deductions (Production, 2026-11-20 21:39 UTC, HTTP 417; the
    response body is not logged, so the exact message is not known). A dry run of that card's validation with every
    write blocked showed that dated additions and deductions inside the period pass, and that the reachable refusals
    are a free-text **Adjustment type** (`adjustment_type_ref`) that is not configured in Card Settings (the site has
    none, and that column was first in the user's saved columns) and a date outside the card period. The first
    message now also says how to proceed: clear the Adjustment type and choose Addition or Deduction in Type
    (`ar.po` updated). No validation rule changed.
  - Functions: `card_monthly_card.js` (`card_calc`, child events), `card_monthly_card.py` (message only), the new patch. Tests:
    `card/tests/test_adjustments_grid.py`.
  - Impact: permissions none; accounting none (the server's totals, the invoice builders and every stored card
    amount are unchanged; no GL, JE or PLE is created); data: only users' display settings (`__UserSettings`) of
    `Card Monthly Card`; API none.
  - Rollback: the code rollback restores v4.10.0 behaviour; the added column stays in the saved user settings
    (harmless; a user can remove it with "Configure columns").

### Migration
- One new patch, `card.patches.v4_10_1.show_adjustment_date_in_saved_grid_columns` (post_model_sync). It writes only
  `__UserSettings` rows of `Card Monthly Card` whose saved `GridView` columns of `Card Monthly Card Adjustment` lack
  `adjustment_date`, and clears that user-settings cache. It writes no document, amount, GL entry, invoice or
  permission. A second migrate changes nothing.
- Deploy: `bench migrate` + `clear-cache`; no `bench build` (no public/ or frontend/ change). Users reload open forms.

### Known limitations
- The exact message of the refused save of 2026-11-20 is not known (the response body is not logged); see Fixed.
- The customer net on a Draft form adds the live rows to the last saved customer amount; the customer amount itself
  updates on save.
- Not verified on a real Desk browser; this is a post-deployment acceptance check.
- A user who keeps a card form open during the upgrade and then resizes a grid column can save the old column list
  again; a reload before editing avoids it.

## [4.10.0] — 2026-11-20

> **Published 2026-11-20** (tag `v4.10.0`, commit `d0614ea`). Published ≠ deployed (see DEPLOYMENTS.md).
> v4.10.0 is a **minor version with documented breaking changes** (owner decision 2026-11-19, the same practice as
> v4.3.0); it is **not backward-compatible** for the API clients listed below. 5.0.0 stays reserved for CARD Mobile.

### Breaking changes — act on them before or right after migrate

1. **FR-169 — `adjustment_date` is required on every addition/deduction row** (`Card Monthly Card Adjustment`).
   There is no server default and no fallback. Any write of a `Card Monthly Card` that carries adjustment rows
   without a date, or with a date outside the card's `from_date`..`to_date`, is refused:
   - REST: `POST /api/resource/Card Monthly Card`, `PUT /api/resource/Card Monthly Card/<name>`,
     `POST /api/v2/document/Card Monthly Card`, `PATCH /api/v2/document/Card Monthly Card/<name>`;
   - methods: `frappe.client.insert`, `frappe.client.save`, `frappe.client.set_value` on a row;
   - **Data Import** (insert or update) of monthly cards with adjustment rows: the template now has the column
     "Adjustment date" (`adjustment_date`), and a row without it fails.
   Error returned: `frappe.exceptions.MandatoryError` (missing date) or a validation error (date outside the
   period); HTTP 417. Required client change: send `"adjustment_date": "YYYY-MM-DD"` inside the card period on
   each row, for example `{"adjustments": [{"adjustment_date": "2026-09-14", "adjustment_type_ref": "...",
   "description": "...", "amount": 150}]}`. Reads are unchanged (the field is added to the response). The Desk form
   sets today's date (clamped to the period) on a new row. In this repository no server path and no CARD Mobile
   screen writes rows without a date; **external integrations are not verified**.
2. **FR-171 — a card keeps its supplier (beneficiary).** The supplier is set once from the equipment's owner and is
   not refreshed. A save that changes the `supplier` of a saved Draft card without `supplier_correction_reason` is
   refused, and an arbitrary supplier is refused; a submitted card's supplier never changes. Clients that correct a
   supplier must send the reason (it is written to the card's comments).
3. **FR-168 — the workspace money methods return no figure** (`customer_value_last_month`,
   `supplier_cost_last_month`, `internal_value_last_month`, `chart_data`) to a user without money read (FR-162)
   instead of zeros: the number card shows "N/A" and the chart has no series. A client that summed those zeros gets
   no value now.
4. **FR-170 — cash rows.** A row marked Cash paid is excluded from the card totals and the invoice (owner decision
   2026-11-16). A row with a live cash payment (any status but Cancelled) cannot be removed, unticked or changed in
   amount, Cash account, kind, type or side; a card with a live cash payment cannot be cancelled; a save that
   tries is refused (HTTP 417).

### Migration

- New patch `card.patches.v4_10_0.backfill_adjustment_date` (`[post_model_sync]`; it reloads the doctype first):
  every existing row without a date takes its card's `from_date` (or the first day of the card's year and month).
  No amount, side, total or modified time changes; submitted cards are updated in this new column only; a second
  migrate changes nothing. Rehearsed: CI upgrade rehearsal v1.0.1 -> candidate (legacy rows dated, second migrate
  unchanged, a legacy Draft card saves) and a historical-schema rehearsal on an isolated QA site (51 rows, 37 cards).
- DocType sync: new DocType `Card Cash Disbursement`; new fields on `Card Monthly Card Adjustment`
  (`adjustment_date`, `is_cash_disbursement`, `cash_account`, `cash_status`, `cash_payment`, `cash_journal_entry`)
  and `Card Monthly Card` (`supplier_correction_reason`; the Financial summary section). Fixtures: the Card workspace and its sidebar (FR-168).
- New `doc_events` on **Journal Entry** (`before_cancel`, `on_cancel`): they act only on an entry linked to a cash
  payment; every other Journal Entry passes through unchanged.
- **No cash payment is posted by deploying.** Posting needs the role `Card Cash Posting Service` (not shipped), a
  dedicated service user with explicit Company User Permissions and a runner calling
  `card.cash_disbursement.run_posting_queue`; none exists after migrate, so the executor fails closed.

### Changed
- **Cash-payment concurrency runner is portable (FR-170 readiness).** Reason: `card/tests/concurrency_cash_locking.py` (an optional developer runner, not in CI) defaulted to a developer-specific state path. Affected: the state file is `CARD_CONCURRENCY_STATE` or the site's private folder; the four users can be set with `CARD_CONCURRENCY_USERS` (JSON); `seed` and `run_all` refuse a site without `allow_tests`. No runtime, permission, accounting or data impact. Rollback: revert the commit. PR: #277.
- **Monthly Card: the Additions and deductions table uses the full form width (owner request 2026-11-19).** Reason: the table shared its section with the five totals in a second column, so it was about half the content width (420 px of 900 px on a desktop, 175 px on a tablet) and its headers were cut. Affected: `Card Monthly Card` layout only: the existing column break `adjustments_col` moves out of the table section into a new section `financial_summary_section` ("Financial summary", under the table, three columns: additions and deductions, net due, customer amounts); new layout field `summary_col_2`. `Card Monthly Card Adjustment`: list columns ordered Date, Type, Description, Side, Amount, Cash paid, Cash payment status, Journal Entry, with fixed grid widths (`width`, Desk grid only; print widths use `print_width` and are unchanged) so every header shows on a desktop and only the Journal Entry column scrolls; the check column label is shortened to "Cash paid" (Arabic "دفع نقدي"), and the Arabic column header "Adjustment date" becomes "التاريخ". No fieldname, fieldtype, formula, validation, permission or stored value changes; totals were checked equal before and after save and submit on the FR170 QA site. Print: the CARD print formats are unchanged (`test_print_formats`); the Frappe Standard print follows the field order, so it shows the new column order and the totals under a "Financial summary" heading. A user who had resized the grid keeps their own saved column settings until they reset them (Frappe per-user grid settings). Rollback: revert the commit and migrate. PR: pending.
- **Cash payment: created only by a request or a replacement (FR-170 final security review).** Reason: release-blocking review finding, reproduced on the isolated QA site: a Card Manager (who has create on the DocType for the replacement action) could insert a payment through the API (`frappe.client.insert`) already in Posting with any approver, so the posting service would post it with no approval and no requester-versus-approver check. Affected: `Card Cash Disbursement.validate` refuses a new record unless the request or the replacement action created it (a server flag a client cannot send), as Pending, with no approval, posting or cancellation data; the replacement link and reason can no longer change after creation; `execute_posting` also requires an approval time and an approver who is not the requester; `request_replacement` runs the same source checks as a first request (cash row, amount above zero, posting-enabled beneficiary), refuses a cancelled card and refuses a second replacement of the same payment. Permissions: none widened or removed. Accounting: none (no posting rule changed). Data: no migration; existing records are not re-validated. Second round (code and security reviews of the fix): a plain save (`frappe.client.save`, PUT `/api/resource`, `bulk_update`) could rewrite `owner` of a Pending payment to self-approve, or re-point it to an already paid card row; now `owner`, company, supplier, card, row, amount, Cash account and the replacement fields are fixed from creation, every server-owned field is refused on a Pending save, a replacement takes the card's current beneficiary (the one the posting check used), and the executor reports an approval by the requester with its own message. Third round: `request_replacement` checks that the caller may read the card (company and User Permissions, as a first request does) and that the card is still in the original payment's company before it answers anything about the card (common refusal otherwise); the replacement takes equipment and project from the card; `equipment` and `project` are also fixed from creation (the Journal Entry's project dimension comes from the payment record). Website Reference pages regenerated (Card Cash Disbursement, cash endpoints, Monthly Card layout). Tests: seven new tests in `test_cash_disbursement_post.py`; two fixtures that wrote final-state records now write them to the database directly. Translations: 4 new message ids in `main.pot` and `ar.po`. Rollback: revert the commit. PR: pending.
- **Cash payments in the Additions & Deductions table (FR-170 step 4).** Reason: the owner asked for one operational place: the Monthly Card table. Affected: `Card Monthly Card Adjustment` gets three read-only columns: `cash_status` (the payment's status, with the reconciliation state for a posted payment), `cash_payment` (link) and `cash_journal_entry` (link to the Journal Entry). `Card Monthly Card.before_validate` refreshes these from the payment records on save; the form refreshes them on load through the new GET endpoint `card.cash_disbursement.get_cash_row_status`. No amount, total or account is changed by the display. Actions on the card (Cash payments menu): request approval, approve (not the requester), queue, retry, request cancellation, request replacement; each one calls the existing server method, which checks role, company and state again. The rental invoice still excludes cash rows (no duplicate deduction). Tests: `test_cash_row_columns_follow_the_payment_record`, `test_bola_matrix` row for `get_cash_row_status`. Translations: 14 new message ids in `main.pot` and `ar.po`. Rollback: revert the commit; the three columns are empty on existing records. PR: pending.
- **Cash payment: Desk replacement action, Desk read fix, and the QA evidence (FR-170 step 3).** Reason: the controlled replacement was server-side only, and every Monthly Card form showed "Not permitted" to a Card User. Affected: `card.cash_disbursement.request_replacement` is now a whitelisted POST (`name`, `reason`, `payment_date`, `evidence`); the Card Manager role is required, the caller must have write on the cancelled payment (company checked before any state is revealed), a reason and evidence are mandatory, the payment date is validated, and one live replacement per cancelled payment is refused. It creates one Pending payment linked to the original (`replaces`) with the reason in the new read-only field `replacement_reason`. It needs its own approval by a different Card Manager and posts nothing when clicked. The payment form shows "Request replacement" for a Cancelled payment. Cause of "Not permitted": the Monthly Card form and the payment form called the GET-only `get_cash_disbursements` with a default POST; the server refused the method (not a permission). Both calls now declare `type: "GET"`, and a regression test covers them. Tests: `test_cash_disbursement_post.py` (reason, stored reason, second live replacement refused, Desk GET), `test_bola_matrix.py` (new row, company B refused, Card User refused; the `ignore_permissions` allowlist lists the new insert). Translations: six new msgids in `main.pot` and `ar.po`; other locales still follow the bench i18n flow. Rollback: revert the commit; the new field stays empty on existing records and the server path falls back to no button. PR: pending.
- **Cash-disbursement approval and Journal Entry for verified Suppliers (FR-170 step 2).** Reason: owner decisions 2026-11-17. Affected: new DocType `Card Cash Disbursement` (naming CCD-.#####; unique `transaction_key` and unique `journal_entry`, enforced by the database); `card.cash_disbursement`: `request_cash_disbursement` (Pending, from a flagged row of a Draft card, verified Supplier only), `approve_cash_disbursement` (Card Manager, not the requester), `queue_posting` (Card Manager; claims an Approved record Approved -> Posting under a row lock; creates no entry) and `execute_posting` (the accounting executor under a dedicated service identity `Card Cash Posting Service`: one submitted Journal Entry, Dr the Supplier payable, Cr the validated Cash account; an interrupted run is recovered by its remark, so no second entry); `Card Cash Disbursement` controller freezes the economic fields once approved. A pending cash row does not block the card's submission (monthly-card independence; see the later entry). Other beneficiary types are not posted. Permissions: Card Manager create/read/write; Accounts Manager read; System Manager all. No code switches the session user: the executor's identity is the one it runs as, verified in the tests (the Card Manager is refused; the service identity has only the needed rights). Enqueueing is not used: enqueue records the requesting session as the job user (frappe/utils/background_jobs.py, version-16). The functions are not whitelisted (server-side services until their access-matrix rows exist, outstanding). A company hook (`has_cash_disbursement_permission`) guards the record. Known limits: a Journal Entry cancellation is not yet linked back, and the closed-period refusal relies on ERPNext's submit check (not yet tested). Rollback: revert the DocType and the service; posted entries remain as ERPNext documents. PR: pending.
- **Cash payment: security findings 1 and 2 fixed (FR-170 step 2).** Reason: security review of 2026-11-18 (release blockers). Affected: the dispatch accepts only the identity's explicit Company User Permission grants (none means no company); the executor is refused for any other company before any write; the existing Journal Entry is identified only by the durable, unique link written in the posting transaction, and is validated (company, creator, Supplier party, amount, Cash account) before it is accepted; remarks are audit text only. Tests in test_cash_disbursement_post.py. Rollback: revert the executor functions; no data migration (the link field already exists). PR: pending.
- **Cash payment: request from the Monthly Card, dispatch of the posting queue, Desk statuses (FR-170 step 2).** Fixes on the same change: invoice lines skip cash rows (the pending cash deduction made the submit-time reconciliation fail); the executor does not need a DocType right (a Custom DocPerm would have replaced the payment DocType's rights for every role). Reason: owner decisions 2026-11-17 (an ordinary CARD user requests the cash approval from the card; the accounting service identity posts the approved queue; the posting and reconciliation statuses are shown separately). Affected: `card.cash_disbursement.request_cash_disbursement` is a whitelisted POST: the caller needs write on the card (its company checked), the row must be a cash row with an amount above zero, the evidence is required, one payment per row. The payment record is inserted under that explicit card check, so the payment DocType's rights are not widened. `run_posting_queue` is a whitelisted POST for the service identity only: it selects the queue and checks each row against the caller's permitted companies (Company User Permission), posts each payment in a savepoint, and records a failure as Posting Failed with its error; a failed payment can be queued again. `get_cash_disbursements` is a whitelisted GET (card read, company checked): posting status, reconciliation status (from the active allocations in the Payment Ledger Entry), replacement pending. Desk: the Monthly Card has a Request cash approval action (Draft cards) and a status indicator per payment; the payment form shows its posting status, its reconciliation status, Retry posting and Request cancellation. New fields: Posting Error and Posted By (read only); status Posting Failed. The executor identity needs read on the payment DocType (test grants). Rollback: revert the endpoints and the form scripts; posted entries remain as ERPNext documents. PR: pending.
- **Cash payment: Desk actions, approval, posting and cancellation endpoints (FR-170 step 2).** Reason: owner decisions 2026-11-17 (secure Desk workflow: request, separate approval, execution under the accounting service identity, audit, controlled cancellation). Affected: `card.cash_disbursement.approve_cash_disbursement` and `queue_posting` are whitelisted POST endpoints (type-hinted; the queue checks the payment's company on the server, because the claim is a row update with no permission check). Desk form buttons (`card_cash_disbursement.js`): Approve (Pending), Queue for posting (Approved), Request cancellation with a reason (Posted). Matrix rows for approve and queue (`test_bola_matrix.py` CASES and `ROLE-ACTION-MATRIX.md`). Late approval is refused in a closed accounting period (ERPNext's own check, reused). Translations of the cash-disbursement messages in all 43 locales (insertions only). Not yet: the Desk request action (needs a company-scoped card fixture in the matrix) and the Desk translations of the new button labels. Permissions: none widened; the executor is not whitelisted. Rollback: revert the endpoints and the form script. PR: pending.
- **Cash payment: role refusals are permission errors; ERPNext reconciliation tests (FR-170 step 2).** Reason: CI on 706d855 (BOLA matrix expects a permission error for a refused role; the pending-row submit test was superseded). Affected: `card.cash_disbursement._check_role` raises `PermissionError`; `request_replacement` requires a Card Manager and locks the cancelled payment row before its live-replacement check (one active replacement per cancelled payment). New tests `card/tests/test_cash_reconciliation_erpnext.py` run real ERPNext Payment Reconciliation and Unreconcile Payment against a CARD rental Purchase Invoice (unreconciled, partially, fully, and unreconciled-then-cancelled). Rollback: revert the tests and the lock. PR: pending.
- **Cash payment: controlled cancellation, replacement, immutability and monthly-card independence (FR-170 step 2).** Reason: owner decisions 2026-11-17 (ERPNext is the accounting authority; a cancelled payment is never reposted automatically; a correction needs its own approval). Affected: `card.cash_disbursement.request_cancellation` (whitelisted POST; Card Manager; a Posted payment; a reason; refused while the entry has active allocations) and `before_journal_entry_cancel` / `on_journal_entry_cancel` (hooks on the standard Journal Entry: a cash-payment entry is cancelled only after the request; the payment becomes Cancelled with actor and time; the entry stays linked; a Cancelled payment is never queued, executed or reposted). Reconciliation: ERPNext Payment Ledger Entry semantics (verified in erpnext version-16): an original row has voucher equal to against; an allocation has the other document on one side with `delinked = 0`; a reversal or unreconciled row has `delinked = 1`. Only active allocations block. `request_replacement` (server-side, not whitelisted): a new Pending payment for the same row, linked by `replaces`, with its own revision in the transaction key; approved by a different Card Manager. `Card Cash Disbursement` validate: after approval, the economic fields, `status`, `evidence`, the journal link and the approval/posting stamps cannot change, except the cancellation request; delete is refused unless Pending. `cash_transaction_key` takes an optional `revision` (unchanged without one). Card submission: the pending-row gate is removed; a card with its own pending cash row submits, the row stays linked and visible, it is in no total and no ledger entry until approved and posted. Permissions: none widened; the new whitelisted method is a POST with a company-scoped save and an access-matrix row. Known limits: closed-period refusal by ERPNext on cancel and the reconciliation behaviour on a real Payment Reconciliation are unverified; the Desk buttons are not built. Rollback: revert the hooks and the fields; posted and cancelled entries remain as ERPNext documents. PR: pending.
- **Supplier correction needs a reason; restricted-user tests (FR-171).** Reason: the owner's security requirement: a Card Manager may correct the supplier of an unposted Draft only with a recorded reason, written to the card's comments on save; no user changes the beneficiary of a submitted card. Affected: new field `Card Monthly Card.supplier_correction_reason`; `settlement.correction_reason_missing`; `before_validate` refuses a saved card's supplier change without the reason. Tests: `card/tests/test_supplier_permissions_db.py` (real users: Card User and Card Manager; arbitrary supplier refused; historical supplier kept; correction with reason and a comment; correction without reason refused; submitted card locked). Migration: none (the new field is empty for existing cards). Rollback: remove the field and the check. PR: pending.
- **Card supplier is guarded on the server (FR-171 security review).** Reason: without the fetch refresh, the API could set a card's beneficiary (its supplier) to any Supplier, because the field is read only on the Desk form only. Affected: `card.settlement.supplier_change_refused` (new) and `card_monthly_card.before_validate`: a new card may take the equipment's owner; any other supplier, and any change of a stored supplier, needs Card Manager or System Manager. Permissions: no role is widened. Rollback: remove the check. PR: pending.
- **Card beneficiary is kept, not refreshed (FR-171 review).** Reason: the owner's review of 299efff: an equipment's owner can change after an operating period, so the card's beneficiary must keep its historical identity. Affected: `Card Monthly Card.supplier` is no longer `fetch_from` the equipment (it was refreshed on every Draft save and so overwrote the beneficiary); it is set once, from the equipment's current owner, only when the card has none; `card.settlement.resolve_beneficiary(direction, supplier)` uses the card's stored supplier and no longer compares it with the equipment. Migration: none. A Draft keeps the supplier it holds now; a submitted card is unchanged (its supplier was never refreshed on submit). Rollback: restore the `fetch_from` line. Regression tests: `test_settlement.py` and `test_cash_disbursement_db.py` (owner change, Draft save). PR: pending.
- **Settlement shared components (FR-170 step 2, stage 1).** Reason: owner decisions 2026-11-17: reuse components that do not depend on unresolved accounting classifications. Affected: new `card.settlement` (pure, no database write): `resolve_beneficiary` (a Supplier is verified only for a supplier-billed card whose supplier is the equipment's current Lessor / Owner), `posting_block_reason` (every beneficiary type other than Supplier is blocked, assumptions A1 to A5), `cash_transaction_key` (SHA-256 identity of one cash transaction, for exactly-once posting), `validate_payment_date` (not in the future, not in a closed period). No DocType, no posting, no migration. Rollback: revert the module. PR: pending.
- **Owner-paid cash expenses: step 1 (FR-170).** Reason: owner decisions 2026-11-16 (cash expenses paid on behalf of an equipment owner are posted by a standard Journal Entry at the approved payment, not by the monthly invoice). Affected: `Card Monthly Card Adjustment` new fields `is_cash_disbursement` and `cash_account` (guarded fields); `card.adjustments.validate_cash_account` (the account must be an enabled leaf of the company with Account Type Cash); `card.adjustments.validate_cash_row` (save: the account and the owner's supplier are checked, a Draft saves) (the submit gate `refuse_cash_rows_on_submit` was removed later: a pending cash row no longer blocks the card). Pending cash rows are excluded from the card's totals and invoice lines. No GL effect yet; no migration of existing rows (none is flagged). Permissions: none widened. Rollback: revert the fields and the gate. PR: pending.
- **Additions and deductions carry a date (FR-169).** Reason: owner, 2026-11-16: every movement must have a date so the card is computed and reviewed by date. Affected: `Card Monthly Card Adjustment` (new required field `adjustment_date`, first column; list view and review show it); `card.adjustments.check_adjustment_date` (the date is required and must fall inside the card's from_date..to_date) called from `card.card.doctype.card_monthly_card.card_monthly_card` validation; `card_monthly_card_adjustment.py` `GUARDED_FIELDS` (a changed date goes through the card's own save); `card_monthly_card.js` (new row defaults to today, clamped to the card period). Patch `card.patches.v4_10_0.backfill_adjustment_date` (post-sync, idempotent): existing rows take the card's first day; no amount, side or total changes, no modified time written. Permissions: none widened. Accounting: totals and GL-related documents unchanged (statements remain per card month). API: breaking for clients that write rows: an insert or save of `Card Monthly Card` through REST (`/api/resource`, `/api/v2/document`, `frappe.client.insert`/`save`) must send `adjustment_date` on every adjustment row, inside the card's period, or it is refused (MandatoryError / validation error); there is no server default. Reads are unchanged. In this repository no server path creates rows without a date (Desk sets today's date; CARD Mobile does not create cards); external integrations are not verified. Upgrade: the patch is under `[post_model_sync]` and reloads the doctype first; rehearsal with legacy rows in `.github/helper/upgrade_rehearsal.py`. Rollback: revert the code and the field; the patch's dates are harmless. PR: pending.
- **CARD workspace re-layout and money gate (FR-168).** Reason: the approved operations dashboard (owner, 2026-11-15). The Card workspace is re-laid out with native blocks only: header, financial and review Number Cards (existing; the supplier card label is the workspace label), the existing monthly values chart with five counted shortcuts underneath, three Card Break link groups and a Quick List. The supplier statement A4 links to the report. Affected functions: `card.card_value.customer_value_last_month`, `supplier_cost_last_month`, `internal_value_last_month` and `chart_data` now return no figure to a user without money read (`_money_visible`, FR-162): the Number Card shows "N/A" and the chart shows no series, with no error dialog; before, such a user got zeros. Fixtures: `workspace.json`, `workspace_sidebar.json` (every workspace link is in the sidebar). Labels are English source with translations in all 43 locales. Permissions: no permission is widened; the money methods refuse where they used to return zeros. Accounting: none. Data: none. API: none new. Rollback: revert the fixtures and the four functions; the old layout is restored by the workspace fixture import. PR: pending.

### Security

- **A cash payment's card row is locked; a cancelled card's payment is not posted (FR-170 final audit).** Reason: the final pre-merge audit of PR #277 found that, on a Draft card, the row of a pending, approved or posted cash payment could be unticked, removed or changed by a save; an unticked row comes back into the card totals and the supplier invoice while its Journal Entry stands (double deduction). It also found that a payment of a cancelled card could still be approved, queued and posted, and that the cancellation reason and actors of a non-Pending payment could be rewritten by a save. Affected: `Card Monthly Card.before_validate` (`_protect_paid_cash_rows`: a row with a payment in any status but Cancelled stays on the card and keeps `is_cash_disbursement`, `amount`, `cash_account`, `adjustment_type`, `adjustment_type_ref` and `side`; description and date stay editable; every save path, including `frappe.client.save` and `frappe.client.set_value` on the row); `card.gl.posting._card_lines` (a row with a live payment that is not marked Cash paid refuses the card instead of being invoiced); `card.cash_disbursement` (`live_payments`; `approve_cash_disbursement`, `queue_posting` and the executor's source check refuse a cancelled card; a queued payment becomes Posting Failed with the reason and no entry); `Card Cash Disbursement.validate` (all server-owned fields, the cancellation fields included, are fixed once a payment leaves Pending; the cancellation request writes only its own fields). The way to change a locked row: delete the Pending payment, or cancel the posted one (controlled cancellation), first. `Card Monthly Card.before_cancel`: a card is not cancelled while any of its payments is not Cancelled (its amendment would copy the cash row under a new name, out of reach of the row lock). `request_cancellation`: an Approved or Posting Failed payment that has no Journal Entry is cancelled directly with its reason (status Cancelled, the requester recorded as canceller); a Posting payment is refused; the card and payment forms offer it. `Card Cash Disbursement.validate` compares datetimes and numbers as stored, so an unchanged client save is not refused. Patch `v4_10_0.backfill_adjustment_date` now reloads the doctype before filling (hardening; it is already a post-model-sync patch). Permissions: none widened. Accounting: no amount or total changes; posted entries are never changed. API: a save that changes a locked row is refused with a validation error. Tests: 12 new tests in `test_cash_disbursement_post.py`; upgrade rehearsal seeds legacy adjustment rows and a Draft card. Rollback: revert the commits; no data is written by these checks. PR: #277.

## [4.9.0] — 2026-11-15

### Added
- **FR-167 — Review copy print for unapproved Card Monthly Cards.** Reason: owner request 2026-11-15: an unapproved card must be recognisable on paper. Affected: Print Format `Card Monthly Card Print` (template and CSS only: a banner, a meta line and a watermark on draft cards; the `(Draft)` title label is replaced); six strings in `card/locale/*.po` and `main.pot` (`Review Copy — Not Approved`, `REVIEW COPY`, and four under `msgctxt "Card Review Copy"`). Permissions, accounting, data and API: no change; money gating unchanged (`card_print_can_view_money`). Print Settings unchanged. PR: pending. Rollback: revert the template only; the print returns to the previous draft label, no data change.
- **Docs — CI-generated screenshots (manual workflow `docs-screenshots.yml`).** Reason: the documentation screenshots must be reproducible and show only fictitious data. A manually triggered CI job builds a throwaway bench, seeds the demo data and captures the pages in Arabic and English at 1440px with Playwright (pinned 1.64.1). It is not a pull request check and cannot block a merge; it deploys nothing. Affected: docs only; no app code, data or permissions. Rollback: delete the workflow and the two scripts; the captured images are plain files. Verified only by the CI run of the job itself.
- **FR-166 — Volume billing per m³ and per load (customer side).** Reason: owner rule of 2026-11-13: a machine
  carrying material is billed per load and per cubic metre, before VAT: loads × load volume (m³) × rate per m³.
  Hours are still recorded but not billed on this basis; billable stops add nothing. Affected code: DocTypes
  `Card Equipment` (new `load_volume_m3`, option «بالمتر المكعب» on `customer_rate_type`, `COMMERCIAL_FIELDS`,
  per-m³ check in `validate_rental_direction`), `Card Monthly Card` (new `total_loads`, `total_volume_m3`,
  `load_volume_used`; per-m³ branch of the customer amount; snapshot in `_snapshot_settings_used`),
  `Card Monthly Card Day` (new `loads_count`, working-day and future-date rules), `card/card_value.py`
  (`loads_last_month`, whitelisted POST), `equipment_customer_statement` (per-m³ rows without an
  hourly rate; two new columns), both monthly card print formats (loads and volume rows; the standard print removes
  every money column from users without money read, owner decision 2026-11-13), dashboard number card "Loads last
  month" in the CARD workspace (no volume card; owner decision 2026-11-14), a non-blocking warning when a per-m³ card has
  operating hours and no loads (customer amount zero; owner decision 2026-11-14), a day with loads and zero hours counts as a billed day for the assignment and unit-component rules, for shortening or deleting an assignment and cancelling a transfer, and for the customer statement and summary (reviews of 2709979, 2dc1c08 and ca63356; `is_billed_day`, `billed_day_rows(include_loads=True)`, `_refuse_dropped_card_days`, `_card_day_after`); supplier reports keep the hours rule, a non-blocking message listing the non-working days whose loads were cleared on save (`_interactive_form_save`; owner decision 2026-11-14), both messages shown only on an interactive form save and not on imports, patches, migrations, muted runs or background jobs (owner decision 2026-11-14), on a per-m³ card a billable stop-only day is a stop day, not a billed day, on the customer statement and summary (`customer_billed_day_rows`; owner decision z1, 2026-11-14), a BOLA matrix row for the number-card endpoint,
  translations of the new labels (machine translations, pending native review; `bn`, `en` and `ur` kept), and the
  docs. PR #258. Target release: v4.9.0 (not yet tagged; the v4.8.0 tag is a separate decision).
  Permissions: no permission is widened; the rate and the amount keep their existing permlevel and print rules; the total volume is permlevel 1 (like the amount; owner decision 2026-11-14), loads stay permlevel 0; the new
  number card reads submitted cards through `get_list` (company-scoped, Card Operator refused). Accounting: none; CARD
  still creates no GL entry, and the customer amount is the same amount the existing invoice path reads. Data: new
  fields only, empty by default; no submitted card is changed. No patch: the volume Number Card never
  reached Production (4.7.0); a dev or QA site that imported it keeps an orphan Number Card until it is removed by hand. API: one
  whitelisted read endpoint (`loads_last_month`, POST). Rollback: revert the code; the new fields stay in the database and are ignored by
  the older code, and existing cards are untouched. A card priced per m³ after the change shows its totals only while
  the new code runs.

### Changed
- **Docs — two screenshots removed (`equipment-needs-portal`, `card-mobile-home`, EN and AR).** Reason: Google Safe Browsing lists sde-er.github.io/card/ as having pages that may deceive visitors into giving personal information (Transparency Report, 2026-11-15, owner decision to remove both images). The two images look like sign-in or request forms; no page in the built site has an HTML form or password field. Affected: docs images, the two docs pages (equipment needs, CARD Mobile EN/AR), their entries in `shots.json` and `place.py`; no app code, data, permissions or API. Rollback: restore the four webp files from git history and the entries from this commit. PR: pending.
- **Docs site — Google Search Console verification tag (`website/astro.config.mjs`).** Reason: the docs site at `sde-er.github.io/card` was shown as "Dangerous site" by Google Safe Browsing on 2026-11-15; the owner needs Search Console ownership to request a review. The head gets one `google-site-verification` meta tag once the token is set; while the token is the placeholder, no tag is emitted. Affected: the docs site head only; no app code, data, permissions or API. Rollback: revert the config file. PR: pending (not merged).
- **Docs screenshots — volume billing images and image gate (`website/scripts/screenshots/`).** Reason: the docs showed no volume-billing images. Placed: the monthly card print (EN, AR) and two sections cropped from it, the days grid and the card totals (EN, AR), from the CI run 43687907431 artifact (commits 423635a and 691dfd9; PR pending) (synthetic data, reviewed image by image). Not placed: the equipment commercial form (per-m³ fields are below the fold), the customer statement (empty: the seeded card is a draft), the loads card (shows 0 for the same reason). The gate (`check_images.py`) fails on an undeclared duplicate and lists it with its route; `allowDuplicateOf` in `shots.json` is available for intentional same-page shots; none is declared yet, because the duplicates of run 43687907431 (workspace, posting, diesel, AR) are capture defects tracked in issue #266. A miss in a click, scroll or section step now fails the shot. Affected: docs assets, docs pages (volume billing EN/AR), capture tooling only; no app code, data, permissions or API. Rollback: remove the placed images and their image lines (`place.py`).
- **CI — release Latest by SemVer (`.github/workflows/release.yml`).** Reason: release v4.6.0 was published 12 seconds after v4.7.0 (2026-11-10) with `make_latest` not set, so GitHub showed v4.6.0 as Latest until v4.7.0 was marked Latest on 2026-11-14. The workflow now fetches all tags and sets `make_latest` to `true` only for the highest plain X.Y.Z tag, and `false` otherwise; it does not fail when no plain tag exists yet. Affected: the release workflow only; no app code, data, permissions or API. Rollback: revert the workflow file. Verified by a local dry run of the decision with simulated tag names (v4.7.0 true; v4.6.0 and v5.0.0-rc1 false); it runs for real on the next tag.

### Migration

- No new patch in 4.9.0. `bench migrate` syncs the DocTypes (new fields and the new per-m³ option of the rate type), the fixtures (Number Card "Loads last month", the workspace, the print formats) and the translations.
- A site on v4.7.0 runs the v4.8.0 patches once on its first migrate (see the v4.8.0 page, sections 9 and 12). Patch Log rows are not reversed by a rollback.
- Rollback is code only and does not restore the database. See the v4.9.0 page, section 12, for what the older code does with the new data.

### Known limitations

- A draft card or equipment with the per-m³ rate type cannot be saved by the v4.7.0 code (the option is missing there).
- The Arabic print format "كارت تشغيل شهري" (legacy) still prints drafts without the review-copy banner; only the standard format does.
- "Printed by" shows the session user; a print made by a background job shows the system user.
- **FR-164 — accounting risk (Known Limitation).** A draft Material Issue Stock Entry is created with `allow_zero_valuation_rate = 1`, so a dispense submitted before the accountant sets `basic_rate` can carry zero valuation into the GL. Owner decision 2026-11-13: `enable_diesel_tanks` must not be turned on for any company until this is resolved and the owner approves. No code change in v4.9.0.
- Runtime checks on Production are not done by this release; see the v4.9.0 page, section 14.

## [4.8.0] — 2026-11-14

Big minor release: 43 first-parent merges from v4.7.0 (PRs #208–#256). Governance and privacy: separation of duties on the monthly card submit (FR-143), versioned Card Period Run with accountant approval (FR-147), native approval workflows created inactive (FR-152), child-row cross-document guard (FR-153), posting requires an approved period run (FR-154), workflow state guards + bypass suite (FR-155), approval tiers + authorization rule (FR-159), money privacy on Card Monthly Card (FR-162, owner O-20), approval delegation without role grants (FR-163, owner O-12). Diesel: per-hour rate takes precedence over daily (FR-144), variance and anomaly report (FR-151), fill allocation rows (FR-157), operating group + diesel group analysis (FR-160), **Diesel Dispense → draft Stock Entry with tanks as Warehouses, off by default** (FR-164, owner O-11 D1). Billing and credit: credit note for non-taxable deductions (FR-156). Transport and intake: keep intake evidence of submitted transports (FR-146), effective-dated consumption rates with type default and equipment override (FR-145), enforce parent permlevel on child-table reads (FR-148), card day provenance (FR-158). Reports and mobile: Equipment Customer Statement A4 (FR-149), Crusher Owner Statement (FR-150), daily log screens for operators (FR-150 mobile). Portal scaffold (FR-161 off by default, owner O-16 deferred). Packaging (FR-165, Frappe 16.55.2–16.x declared). FR-100 preserved: no CARD GL write anywhere. Owner-approved decisions O-09/11/12/16/20 held throughout. All new cross-cutting behaviour is opt-in per company or warn-only — current behaviour is the default. Full page: [docs/releases/v4.8.0.md](docs/releases/v4.8.0.md).

### Added
- **FR-164 — Diesel Dispense → draft Stock Entry; tanks as Warehouses, off by default (#31, #47; closure
  plan WP-I1, owner decision O-11 D1).** Reason: #31 D1 (approved 2026-11-10) models tanks as Warehouses
  (not a new table) and asks CARD to build on ERPNext's Stock Entry standard for the "tank → project"
  movement, so a tank's running balance comes from the Stock Ledger instead of a CARD-only counter.
  Scaffold wave of I; I2 (Tank Dip Reading → draft Stock Reconciliation) and I3 (Tank Stock Reconciliation
  report) follow. New submittable DocType `Diesel Dispense` (`autoname DDS-.#####`, `track_changes=1`,
  `is_submittable=1`) with user-facing fields `company` (Link Company, required, `set_only_once`), `date`
  (Date, required), `tank_warehouse` (Link Warehouse, required — must be a Warehouse of warehouse type
  "Fuel Tank" of the same company), `project` (Link Project, required), `card_equipment` (Link Card
  Equipment, optional), `dispensed_litres` (Float, `non_negative`, precision 3, required and strictly
  positive), `evidence_attachment` (Attach), `notes` (Small Text); server-written fields `stock_entry`
  (Link Stock Entry, `read_only`, `no_copy`, `print_hide`) and `posting_key` (Data, `unique`, `read_only`,
  `no_copy`, `print_hide`). On submit the server builds and INSERTS (never submits — FR-004) one draft
  Stock Entry of purpose `Material Issue` that consumes `dispensed_litres` of the company's diesel item
  (`Card Company Settings.diesel_item`, never hardcoded) from the tank Warehouse to the project; the
  detail row carries `allow_zero_valuation_rate = 1` so a fresh tank with no valuation history inserts
  cleanly, and the accountant sets the real `basic_rate` (or a receipt first seeds the valuation) before
  submitting. FR-100 is preserved: one project-level line, never per equipment at GL (the optional
  `card_equipment` passes through to the detail row's `card_equipment` column only when that custom field
  exists on Stock Entry Detail on the site; CARD does not create the Custom Field). Idempotency (FR-090):
  the derived `posting_key = company|date|tank_warehouse|project|card_equipment|-` has a DB unique index;
  a second active (Draft/Submitted) dispense for the same tuple is refused as `UniqueValidationError`
  (`DuplicateEntryError` on a raw `db_insert`); cancelling a dispense clears the key (NULL), so a
  corrected dispense for the same tuple can be entered. Cancel (Lesson 2): on `before_cancel` the generic
  FR-123 `card.cancel_reason._refuse_changes(..., neutral=True)` refuses a cancel that changes any other
  stored field; `on_cancel` clears the Dispense's `stock_entry` back-reference FIRST (else Frappe's
  `LinkExistsError` refuses the delete) and then deletes the draft Stock Entry (docstatus 0); a Stock
  Entry already submitted (docstatus 1) refuses the Dispense cancel with a clear message. Server-written
  field defence (Lesson 1): `_restore_server_fields_on_save` runs in `validate` on every save route (form
  save, REST insert / PUT with docstatus = 0 or 1, savedocs, `frappe.client.set_value`, bulk update) and
  either forces the fields empty on insert or restores them from the stored row on every save; a forged
  Link to a nonexistent Stock Entry is additionally refused by Frappe's own `_validate_links`. Opt-in per
  company: new field `enable_diesel_tanks` (Check, permlevel 1, default 0) appended at the tail of
  `Card Company Settings` under a new collapsible `diesel_tanks_section`; `card.card.doctype.diesel_dispense
  .diesel_dispense.cint_flag(company)` reads it with the default 0 for a company with no row. With the
  flag off, insert and submit are refused (`DieselTanksDisabledError`, subclass of `ValidationError`);
  the direct-fill flow (`Project Diesel Fill`) is not touched. New module `card/diesel_stock.py` with
  `is_fuel_tank_warehouse(warehouse)` (checks `Warehouse.warehouse_type == "Fuel Tank"`),
  `check_warehouse_company(warehouse, company)` (defence-in-depth same-company check with a clearer
  message than the generic hook), `build_stock_entry_for_dispense(dispense)` (constructs the draft SE
  without inserting), `post_dispense(dispense)` (invoked from `on_submit`; inserts the draft with
  `ignore_permissions=True` because the submitting user may hold Diesel Dispense submit but not Stock
  Entry create — the draft then shows up in Stock Entry queues under ERPNext's own permissions),
  `drop_stock_entry_by_name(name)` (invoked from `on_cancel` after the back-reference is cleared, refuses
  to delete a submitted SE). Scoping: `card/hooks.py` `_COMPANY_SCOPED` and `card/company_scope.py`
  `SCOPED_DOCTYPES` already pre-register "Diesel Dispense" (planned in waves 5–6 for this WP), so the
  generic FR-131 `has_company_permission` / `company_query_conditions` cover the new DocType without
  new hooks lines. `card/company_scope.py` `COMPANY_SOURCES` gains one entry mapping `Stock Entry` to
  `company`: the Dispense's `stock_entry` Link is now treated by the generic scope exactly as any other
  source link (and the dispense always builds the SE with `company = dispense.company`). New patch
  `card/patches/v4_8_0/i1_seed_enable_diesel_tanks.py` sets `enable_diesel_tanks = 0` on every Card
  Company Settings row whose value is NULL / empty; the column has a NOT NULL default 0 on the schema
  so the patch is a no-op in practice (defence-in-depth, idempotent). Tests:
  `card/tests/test_diesel_dispense.py` (31 integration tests: default flag off refuses insert; flag on
  creates and submits a draft Stock Entry with the right shape, UOM, company, project, source warehouse
  and no target warehouse; posting-key set and matched; duplicate tuple refused; different equipment ->
  different key; cancel clears the key and the stock_entry link, and the next corrected dispense is
  accepted; zero / negative litres refused; warehouse without "Fuel Tank" type refused; warehouse of
  another company refused; cross-company list isolation; cross-company REST insert refused by a
  Company-B-restricted Card User; Lesson 1 forgery on insert (posting_key dropped; `stock_entry` Link
  to a nonexistent SE refused by `_validate_links`, to an existing wrong SE silently dropped on insert);
  Lesson 1 draft save route drops client server fields; Lesson 2 cancel deletes the draft Stock Entry,
  refuses an other-field change (`CancelChangesDocumentError`), and refuses when the SE has been
  submitted (skipped on a CI site that lacks accounting masters); Lesson 4 concurrency: the DB unique
  index refuses the second raw `db_insert` of the same posting_key; Lesson 5: server-written fields are
  `read_only`, the company-settings flag is permlevel 1; Lesson 10 modified-stamp move-forward; Lesson 12
  mutation proofs: removing the enable gate lets a flag-off company insert, removing the posting-key
  derivation lets a duplicate insert, removing the fuel-tank check accepts a plain Warehouse; Lesson 13
  docstring guard: no per-equipment GL claim, no auto-submit claim — the module docstrings reference
  FR-100 and FR-004 explicitly). Role / DocPerm: unchanged (permissions mirror the sibling wave-7
  submittable DocTypes: read/report to Card User and Accounts Manager, create/write to Card Manager /
  Card User, submit/cancel/amend to Card Manager / System Manager, delete to System Manager; no
  `ignore_permissions` added beyond the two documented sites in `card/diesel_stock.py` listed in
  `test_bola_matrix.py`'s `IGNORE_PERMISSIONS_ALLOWED`; no role grant; no new whitelist). Files touched:
  `card/card/doctype/diesel_dispense/*` (new), `card/diesel_stock.py` (new),
  `card/card/doctype/card_company_settings/card_company_settings.json` (append `diesel_tanks_section` +
  `enable_diesel_tanks` at the tail), `card/hooks.py` (already pre-registers "Diesel Dispense"),
  `card/company_scope.py` (already pre-registers "Diesel Dispense" in `SCOPED_DOCTYPES`; append
  `"Stock Entry": "company"` to `COMPANY_SOURCES`), `card/patches/v4_8_0/i1_seed_enable_diesel_tanks.py`
  (new), `card/patches.txt`, `card/tests/test_bola_matrix.py` (two new `IGNORE_PERMISSIONS_ALLOWED`
  entries for `post_dispense` and `drop_stock_entry_by_name`), `card/tests/test_diesel_dispense.py`
  (new), `card/locale/ar.po`, `card/locale/main.pot`, `CHANGELOG.md`,
  `docs/governance/FEATURE-REGISTRY.md`, `docs/governance/ROLE-ACTION-MATRIX.md`,
  `website/src/content/docs/releases/whats-new.md`, `website/src/content/docs/ar/releases/whats-new.md`.
  Impact on permissions: none (no DocPerm added or widened on an existing DocType; no new role; no
  `ignore_permissions` beyond the two documented sites in `card/diesel_stock.py`). Impact on accounting:
  none at CARD's own write level (CARD still writes no GL). The draft Stock Entry is a standard ERPNext
  document; when the accountant submits it, ERPNext's Stock Ledger and GL postings write themselves
  under ERPNext's own rules. FR-100 is preserved by construction: the Stock Entry is one project-level
  line, never per-equipment at GL. Impact on data: the new `enable_diesel_tanks` column materialises as
  0 on `bench migrate` for every existing Card Company Settings row; no existing row or diesel fill is
  changed. Impact on the API: `card.card.doctype.diesel_dispense.diesel_dispense` exposes
  `DieselDispense`, `DieselTanksDisabledError`, `NotAFuelTankWarehouseError`, `build_posting_key`,
  `cint_flag`, `ENABLE_FLAG`, `FUEL_TANK_WAREHOUSE_TYPE`, `SERVER_FIELDS`; `card.diesel_stock` exposes
  `is_fuel_tank_warehouse`, `check_warehouse_company`, `build_stock_entry_for_dispense`, `post_dispense`,
  `drop_stock_entry_by_name` and the backward-compat `drop_linked_stock_entry`; no existing function
  signature changes. Rollback limits: a submitted Diesel Dispense that leaves a submitted Stock Entry
  behind requires that Stock Entry to be cancelled through ERPNext first; a draft Stock Entry is deleted
  by the Dispense cancel. Scaffold only for the tank module: I2 (Tank Dip Reading) and I3 (Tank Stock
  Reconciliation report) are not merged yet, so an owner who flips the flag to 1 can insert dispenses
  but has no in-CARD reconciliation view until I3 — ERPNext's standard Stock Ledger and Stock Balance
  reports cover the tank balance in the meantime.

- **FR-162 — Money privacy on Card Monthly Card (#51; closure plan WP-F, section C row F, conflict C-20,
  Owner decision O-20 approved 2026-11-10).** Reason: #51 asks for "docstatus, workflow, permlevels, user
  permissions, audit" on money amounts; the owner wants amounts hidden from Card Operator and from the
  CARD Mobile portal only, with every current reader keeping visibility. The ten Currency fields of
  `Card Monthly Card` (`rate`, `amount`, `total_additions`, `total_deductions`, `net_amount`,
  `hourly_rate_used`, `customer_rate`, `customer_amount`, `customer_rate_used`, `customer_net_amount`)
  move from permlevel 0 to permlevel 1 (`card_monthly_card.json`); the `Card Monthly Card Adjustment.amount`
  child field moves to permlevel 1 as well (`card_monthly_card_adjustment.json`). Four new matching
  permlevel-1 DocPerm rows grant level-1 read to the four current level-0 readers only: System Manager
  (read+write), Card Manager (read+write), Card User (read), Accounts Manager (read). No DocPerm row is
  added for Card Operator or for any CARD Mobile portal role, so a future change that grants them a
  level-0 read would still never give them the money fields (defense in depth). `card/field_privacy.py`
  gains `CARD_MONEY_FIELDS`, `MONEY_DOCTYPE`, `MONEY_LEVEL`, `can_view_money(doctype, user, level)`,
  `card_print_can_view_money()` (Jinja, registered in `hooks.jinja.methods`) and
  `strip_money(columns, rows, keys, summary, tile_labels)`. `card/report_access.py` adds
  `role_reads_money(doctype)` and `strip_money(columns, rows, keys, summary, tile_labels)` as the
  report-code API (mirror of `strip_ledger`). The Card Monthly Card print format
  (`card/fixtures/print_format.json`) wraps the four rate/total rows (`customer_rate`, `customer_amount`,
  `rate`, `amount`) inside `{% if card_print_can_view_money() %}`, so a Card Operator or CARD Mobile
  session that has print permission through some future route still does not see the money block. New
  idempotent patch `card.patches.v4_8_0.f_set_amount_permlevel` clears the cache and asserts (a) every
  money field is at permlevel 1, (b) the adjustment child's `amount` is at permlevel 1, (c) the four
  permlevel-1 reader rows exist; it raises `frappe.ValidationError` with a clear message if `bench
  migrate` did not apply the JSON. Tests: `card/tests/test_card_money_privacy.py` (13 tests): JSON shape,
  level-1 readers see amount through REST, Card Operator / Card Supervisor are blocked by
  `can_view_money`, REST `set_value` by a Card Operator refused (Lesson 1), child `amount` follows parent
  permlevel (Lesson 5), savedocs Cancel probe keeps stored amount (Lesson 7), print format hides money
  rows for Card Operator and keeps them for Card Manager (direct Jinja render), `strip_money` drops money
  columns and row values, Lesson-12 mutation proofs (code-deletion probe for the permlevel and the Jinja
  guard), Lesson-13 docstring matches O-20 wording. Permissions impact: Card Operator (no DocPerm today)
  and the CARD Mobile portal roles (no DocPerm today) are locked out of every money field by permlevel,
  so if a future change grants them level-0 read they still see nothing. Accounting impact: none (no GL
  change; no posting change; no invoice change). Data impact: none (stored values unchanged; permlevel
  controls visibility only). API impact: REST read of a money field as a role without level-1 read
  returns `None` for that field; REST write is refused (Frappe `get_valid_dict` drops the field);
  `has_permission(doctype, "write")` for level-0 roles unchanged. Rollback: revert the commit — the money
  fields drop back to permlevel 0 and every current level-0 reader sees amounts again; nothing is
  deleted. PR TBD.

- **FR-163 — Card Approval Delegation without role grants (#35 G4; closure plan WP-D5, conflict C-12, owner
  decision O-12 approved 2026-11-10).** Reason: #35 Q5 (G4) defers delegation to this phase; conflict C-12 vs
  AGENTS.md "Do not widen roles" is resolved by a delegation that grants no role. The delegate must already
  hold the CARD approver role of the delegator (enforced on insert). New submittable DocType
  `Card Approval Delegation` (`CAD-.#####`, `card/card/doctype/card_approval_delegation/`): fields
  `delegator_user` (Link User, required), `delegate_user` (Link User, required), `company` (Link Company,
  required), `approval_scope` (Select `All CARD approvals` / `Monthly Cards` / `Transports` / `Diesel Fills`,
  default `All CARD approvals`), `from_date` and `to_date` (Date, required, from <= to), `reason` (Small Text,
  required), `status` (Select `Active` / `Expired` / `Cancelled`, server-written, read-only, no_copy).
  Permissions: System Manager and Card Manager read/write/create/submit/cancel; no role widened. Server rules
  (`card/card/doctype/card_approval_delegation/card_approval_delegation.py`): `validate` resolves status from
  the window and docstatus (a client value is dropped on every route — Lesson 1); refuses when the delegator
  holds no CARD approver role (Card Manager / Card Reviewer / Accounts Manager); refuses when the delegate's
  role set is not a superset of the delegator's CARD approver role set ("delegate must already hold" message);
  refuses when delegator equals delegate; refuses when `from_date > to_date`; refuses overlap with any active
  delegation for the same (delegator, company) whose scope intersects (SCOPE_ALL covers every specific scope),
  under `frappe.qb ... .for_update()` (Lesson 4); `before_submit` re-runs the overlap check with the locking
  read; `before_update_after_submit` restores status from the stored row; `before_cancel` calls the FR-123
  helper `_refuse_changes(doc, doc.get_latest(), neutral=True)` so a cancel request that changes any stored
  field is refused (Lesson 2, cancel path); `on_cancel` sets `status = Cancelled` and logs the action.
  Governance integration (`card/governance.py`): new `user_acting_on_behalf(user, doctype, company, date=None)`
  resolves the active delegation for `(user, doctype, company)` through a locking read and returns the
  delegator (or None); it is called from (a) `before_submit` of Card Monthly Card so the SoD creator check
  (FR-143) also counts the delegator as a preparer when the delegate submits — a delegate submitting the
  delegator's own draft is still a self-approval under Refuse; (b) `_check_approval_tier_role` so the tier
  gate (FR-159) passes if EITHER the user or the delegator holds the tier's `role_required` (no DocPerm
  widened; the delegate's own role set is unchanged). `user_holds_approval_tier_role` (FR-159) consults
  `user_acting_on_behalf` too. New `on_submit` hook `card.governance.log_delegation_use` on Card Monthly Card
  writes an Info Comment "Approved on behalf of {delegator} by {delegate} per delegation {name}" after a
  submit through an active delegation; no-op otherwise ("every use logged" per O-12). New scheduler daily
  event `card.card.doctype.card_approval_delegation.card_approval_delegation.expire_delegations_past_to_date`
  sets `status = Expired` for every submitted delegation whose `to_date` is strictly before today
  (idempotent, safe on a second run, no-op when the DocType is not yet installed on a second-migrate
  rehearsal). FR-121 precedent kept: Administrator is NOT exempt from the "delegate must already hold role"
  check (if Administrator is named as delegate, their roles still have to be a superset). Defaults
  (behaviour-neutral): empty `Card Approval Delegation` table → every CARD approval guard behaves exactly as
  before FR-163; FR-143, FR-155, FR-159 checks stay unchanged. FR-100 preserved (no GL, no posting change, no
  `ignore_permissions`). Tests: new `card/tests/test_delegation.py` with 35 tests covering: schema wiring
  (DocType installed, scheduler event registered, `on_submit` hook on Card Monthly Card); happy path (insert +
  submit → `Active`); delegate-role check (plain Card User refused, delegator without approver role refused,
  delegator == delegate refused); overlap check (same scope refused, SCOPE_ALL covers specific, specific
  covered by SCOPE_ALL, disjoint scopes allowed, disjoint dates allowed, cancelled delegation frees the slot,
  `from > to` refused); acting-on-behalf (delegate submits on behalf of delegator → Info Comment names the
  delegation; delegate submitting delegator's own draft → self-approval refused under Refuse rule;
  non-delegate but role-holder submits without delegation comment; delegation outside window does not apply;
  cross-company isolation; from/to boundary dates; scope scoping — Monthly Cards does NOT cover Project Diesel
  Fill); Lesson 1 forgery (`status` on insert dropped, `status` via `frappe.client.set_value` server-restored,
  `status` via save on a submitted doc restored); Lesson 2 cancel path (forged values refused by
  `_refuse_changes`, clean cancel sets `status = Cancelled`); expiry (scheduler expires past delegations,
  idempotent on second run, leaves active rows alone, expired delegation does not grant acting-on-behalf);
  Lesson 4 concurrency (two parallel transactions overlap a committed blocker, both refused by the
  `for_update` lock); Lesson 12 mutation proofs (delegate-role check removed lets a Card User through,
  overlap check removed lets two active delegations through, `_resolve_status` removed lets forged status
  through on insert, positive control proves the guard blocks the forge); Lesson 13 (DocType description and
  module docstring do NOT claim role grants). Rollback impact: dropping the code leaves the `Card Approval
  Delegation` DocType and its rows as data (standard Frappe behaviour); every CARD approval guard falls back
  to the pre-FR-163 single-identity check (equivalent to an empty delegation table). No new role, DocPerm, user
  permission, patch or API endpoint; no `ignore_permissions` in production code. [feat/fr-163-d5-approval-delegation]

- **FR-159 — Monthly card approval tiers per company and Authorization Rule note (#35, #49; closure plan
  WP-E, section C row E).** Reason: #35 G3 asks for approval thresholds "configurable per company", and #49
  wants the submit of a draft invoice gated at high values; both are addressed by one server guard on
  `Card Monthly Card.submit` plus a complementary ERPNext-native Authorization Rule on the generated draft
  Purchase/Sales Invoice. New child DocType `Card Approval Tier Threshold` (`company` Link to Company,
  `tier_name` Data, `amount_threshold` Currency non_negative, `role_required` Link to Role; every field
  permlevel 1). New child table `approval_tier_thresholds` on `Card Company Settings` (permlevel 1,
  `card_company_settings.json`). New read-only server-written field `approval_tier` (Int, non_negative,
  `no_copy`, `print_hide`, permlevel 0, default 0) and companion label `approval_tier_name` (Data,
  read-only, `no_copy`) on `Card Monthly Card`. New governance helpers in `card/governance.py`:
  `resolve_approval_tier(doc)` reads the company's rows with a locking read (`for update`, Lesson 4) and
  returns the highest matching tier for `max(abs(net_amount), abs(customer_net_amount))`;
  `user_holds_approval_tier_role(doc, user=None)` returns True for tier 0 or when `user` holds the tier's
  `role_required`; `_apply_resolved_tier(doc)` is called from `on_validate` after the FR-143 fields so a
  client-supplied `approval_tier` / `approval_tier_name` is dropped on every route (Lesson 1);
  `_check_approval_tier_role(doc)` is called from `before_submit` and raises
  `ApprovalTierMissingRoleError` (subclass of `frappe.PermissionError`) when the running user does not
  hold the tier's role. `SERVER_FIELDS` extends with the two tier fields so update-after-submit and cancel
  restore them. Administrator is NOT exempt (FR-121 / FR-155 precedent). The tier role check is NOT
  inlined in the Workflow Transition condition because Frappe's workflow `safe_eval` whitelist
  (`frappe.model.workflow.get_workflow_safe_globals`) exposes only `frappe.db.get_value / get_list`,
  `frappe.session` and a few `frappe.utils` helpers — not `frappe.get_attr` or any CARD module (verified
  at `frappe/model/workflow.py:81`); the running user's role list is also not exposed. Instead the
  server guard in `before_submit` carries the check on every submit route, `apply_workflow(doc,
  "Approve")` included (it calls `doc.submit()` which runs `before_submit`); a user without the tier's
  `role_required` then raises `ApprovalTierMissingRoleError` and the workflow transition fails. So
  `card/governance_workflows.py` adds no CARD-specific condition on Approve beyond FR-152's existing
  `REVIEW_OFF_CONDITION`; the transport and the diesel fill keep their native approve transitions
  unchanged. `user_holds_approval_tier_role(doc, user=None)` is still exported from
  `card.governance` for future hosts and for tests. New doc `docs/governance/AUTHORIZATION-RULE-NOTE.md` explains how the owner
  sets an ERPNext Authorization Rule on `Purchase Invoice` / `Sales Invoice` grand total per company to
  complement the CARD source gate at the invoice side; this is guidance only, no code. Defaults
  (behaviour-neutral): a company with an empty `approval_tier_thresholds` table is tier 0 everywhere —
  no role gate, exactly today's behaviour; SDCE starts on empty and the owner populates per company when
  ready (setup step W-17). Tests: new `card/tests/test_approval_tier.py` with the resolution tests
  (no rows, under threshold, at threshold, highest wins, customer-side amount, negative net, two
  companies BOLA), the submit-guard tests (no thresholds, under threshold, above without role,
  above with role, nested tiers highest wins, Administrator not exempt, two-company isolation), the
  server-written field tests (client value dropped on insert/save/set_value/REST PUT, savedocs Cancel
  with forged tier), the Workflow condition parity tests (Approve refused without role, Approve allowed
  with role — the Workflow is activated inside the test and deactivated in tearDown), the Lesson 4
  concurrency test (`for_update` in the resolver, parallel submit sees a newly inserted threshold), and
  the Lesson 12 mutation proofs (removing `_apply_resolved_tier` from `on_validate` keeps tier 0;
  removing `_check_approval_tier_role` lets the submit through; removing the role check makes the
  refusal assertion itself fail). Role / DocPerm: unchanged (`role_required` names an existing Role the
  owner already has, managed through Role Permission Manager; the threshold row grants nothing on its
  own; no `ignore_permissions` added). Files touched: `card/card/doctype/card_approval_tier_threshold/*`
  (new), `card/card/doctype/card_company_settings/card_company_settings.json`,
  `card/card/doctype/card_monthly_card/card_monthly_card.json`, `card/governance.py`,
  `card/governance_workflows.py`, `docs/governance/AUTHORIZATION-RULE-NOTE.md` (new),
  `card/tests/test_approval_tier.py` (new), `card/locale/ar.po`, `card/locale/main.pot`,
  `CHANGELOG.md`, `docs/governance/FEATURE-REGISTRY.md`,
  `website/src/content/docs/releases/whats-new.md`,
  `website/src/content/docs/ar/releases/whats-new.md`. Impact on permissions: none (no DocPerm added or
  widened, no new role, no `ignore_permissions` beyond test fixtures that only reach the new tier
  helper). Impact on accounting: none (CARD still writes no GL entries; totals unchanged). Impact on
  data: on the monthly card, the two new tier fields are empty until the next save; the migrate only
  adds columns. Impact on the API: `card.governance` gains the public names `resolve_approval_tier`,
  `user_holds_approval_tier_role`, `ApprovalTierMissingRoleError`, `TIER_FIELDS`, `TIER_TABLE_FIELD`,
  `TIER_CHILD_DOCTYPE`; `card.governance_workflows` is unchanged in public surface (FR-159's
  enforcement is purely server-side; no CARD-specific Workflow Transition condition is added, because
  Frappe's workflow `safe_eval` whitelist does not expose `frappe.get_attr`); no existing function
  changes signature. Rollback limits: the governance guards can be rolled back; the two new
  columns on `tabCard Monthly Card` and the one new child table `tabCard Approval Tier Threshold`
  stay (standard Frappe DocType rollback behaviour), and the stored `approval_tier = 0` on cards saved
  while FR-159 is active stays visible (semantically equivalent to the pre-FR-159 empty state); a site
  that had owner-populated threshold rows keeps them in the database until the owner deletes them.
  Refs: #35 (G3 approval thresholds), #49 (billing approval gates), FR-143 / FR-152 / FR-155
  (precedents for the server-written field restore, workflow condition composition and bypass suite),
  closure plan sections C row E, E (W-17), F (O-07). Closure plan: WP-E.
- **FR-161 — Party portal scaffold, off by default (#51; closure plan WP-O1, conflict C-11, owner decision
  O-16).** Reason: #51 asks for supplier / customer portals that see only their own permitted data, and the
  owner (2026-11-10) kept the portal in scope but switches it on later. WP-O1 lands the scaffold only: the
  pages, the helper module and a preview flag. The routes stay unwired and the Supplier / Customer roles still
  have no DocPerm read on Card Monthly Card — both wire up in WP-O2 (wave 10) on the owner's explicit approval
  (O-16). New module `card/portal.py` with three helpers (plain Python, no `@frappe.whitelist`):
  `get_party_from_user(user)` resolves the logged-in user to `(party_type, party)` through the standard
  ERPNext Contact → Dynamic Link chain (`Contact.email_id` = user → `Contact.links` → the first Supplier /
  Customer link, ordered by `idx`); `list_party_cards(party_type, party, user)` returns submitted Card Monthly
  Card rows for that party inside the user's permitted companies (`docstatus = 1`, the party-link field
  (`supplier` or `customer`) equals `party`, `company` in `_restricted_companies(user, "Card Monthly Card")`
  when the user is restricted); `get_party_card(name, user)` loads one card by name after the same own-party +
  permitted-company filter. The party is always resolved from the server session; `list_party_cards` is a
  trusted downstream helper that assumes `(party_type, party)` came from `get_party_from_user` — the www
  handlers never read a party from the request (Lesson 1). New www pages under `card/www/card-portal/`: the
  landing page (`index.py` + `index.html`) and the single-card view (`view/index.py` + `view/index.html`). Each
  handler runs the enable-flag gate first: when no company has `enable_party_portal` = 1, it raises
  `frappe.PageDoesNotExistError` (HTTP 404, not 403, to hide enablement; O-16). Guests are sent to
  `/login?redirect-to=…` so the login round-trip lands back on the same view. The single-card view takes the
  card name from `?name=` in this scaffold wave; WP-O2 will add `website_route_rules` so
  `/card-portal/<card-name>` becomes a clean URL. New field on `Card Company Settings`
  (`card_company_settings.json`): `enable_party_portal` (Check, permlevel 1, default `"0"`), placed at the
  tail of its own collapsible "Party portal (preview)" section so it does not collide with other wave-6 fields
  on the same child table. `card/hooks.py` is NOT touched by this PR: `has_website_permission` for Card
  Monthly Card and the `/card-portal` route rules are WP-O2's scope (wave 10). No DocPerm or role grant.
  No `ignore_permissions`. No whitelisted endpoint (the helpers are called by the www handlers and by tests,
  never over REST). Defaults: `enable_party_portal` is 0 on every company on a fresh install and on upgrades
  (no backfill patch is needed — the Check field materialises as 0 for every existing row on
  `bench migrate`); every portal URL returns 404 for every viewer until the owner switches the flag on for a
  specific company AND WP-O2 is deployed. Tests: `card/tests/test_party_portal.py` (29 tests:
  `get_party_from_user` on a Supplier-linked and a Customer-linked portal user, Guest, Administrator, a
  Website User with no Contact and a Contact with no party link; `list_party_cards` returns three cards of
  Supplier-A out of five in the same company, two of Customer-A, excludes drafts and cancelled rows (cancel
  routed through FR-123), isolates a second company by `User Permission` on Company, refuses an unknown party
  doctype and an empty party; `get_party_card` returns own, refuses another party's card, refuses a draft,
  refuses an empty name; the landing handler returns 404 when the flag is off on every company, returns the
  list when the flag is on, redirects Guest to `/login`, shows an empty list for a Website User with no party
  link; the single-card handler returns 404 when off, returns the card when on, returns 404 for another
  party's name; Lesson 1 forgery: `?party=Supplier-B` on the request is ignored, the handler still resolves
  Supplier-A from the session and returns only A's cards; Lesson 5: the new `enable_party_portal` field sits
  at the table's permlevel 1, default `"0"`; Lesson 12 mutation proofs — monkey-patch
  `_portal_enabled` to always return True → `test_portal_landing_returns_404_when_disabled` no longer 404s,
  and a mutated `list_party_cards` that drops the party-link filter leaks Supplier-B into Supplier-A's list;
  scaffold-inertness guards — no `has_website_permission` on Card Monthly Card in `hooks.py`, no
  `/card-portal` route rule, no `@frappe.whitelist` on any helper).
  Files touched: `card/portal.py`, `card/www/card-portal/__init__.py`, `card/www/card-portal/index.py`,
  `card/www/card-portal/index.html`, `card/www/card-portal/view/__init__.py`,
  `card/www/card-portal/view/index.py`, `card/www/card-portal/view/index.html`,
  `card/card/doctype/card_company_settings/card_company_settings.json`,
  `card/locale/main.pot`, `card/locale/ar.po`, `card/tests/test_party_portal.py`.
  Impact: a new per-company preview flag (default off) and three unreachable www pages. No DocPerm or role
  change. No endpoint added. No accounting change. Rollback: revert the commit; a migrated site keeps the
  new Check column on `tabCard Company Settings` (default 0) with no effect — nothing reads it until WP-O2
  wires the route and hooks.
- **FR-160 — Equipment Operating Group + Diesel Group Analysis report (#31; closure plan WP-J, owner acceptance
  on #31 "Group analytics without double counting").** Reason: #31 criterion 4 (owner architecture considerations)
  asks for group-level diesel analytics (for example a crusher + a generator + an excavator that run together)
  while preserving individual equipment records and avoiding double counting. The closure plan's section A1 marks
  the acceptance criterion "Group analytics total equals the sum of member equipment plus explicit shared bucket —
  no litre counted twice (tested)" as NOT-STARTED until WP-J. New standard (non-submittable) DocType
  `Equipment Operating Group` (`card/card/doctype/equipment_operating_group/*`): fields `company` (Link Company,
  required, `set_only_once`, `search_index`), `group_name` (Data, required, `set_only_once`), `enabled` (Check,
  default 1), `description` (Small Text), and a child table `members` of a new `istable=1` child DocType
  `Equipment Operating Group Member` (`card/card/doctype/equipment_operating_group_member/*`) with fields
  `equipment` (Link Card Equipment, required, `search_index`), `equipment_name` (Data, `fetch_from`, `read_only`),
  `effective_from` (Date), `effective_to` (Date). Name is `<group_name> - <abbr>` (pattern of Card Stop Reason /
  ERPNext masters), so the same group name is allowed across companies and a second group with the same name in
  one company is refused by the DB (unique name). Controller rules (`validate`, run on every save route — form
  save, REST insert / PUT with `docstatus = 0`, `frappe.client.set_value`, savedocs, bulk update): `group_name`
  and `company` required; each member row's equipment belongs to the group's company (via
  `card.company_scope.check_child_companies`, FR-131); `effective_from` must not be after `effective_to` when both
  set; same equipment refused twice in one group on overlapping dates; same equipment refused in two ACTIVE
  (`enabled = 1`) groups of the same company on overlapping dates, under a `FOR UPDATE` locking read on
  `tabEquipment Operating Group Member` joined to `tabEquipment Operating Group` so two concurrent saves under
  REPEATABLE READ refuse the second (Lesson 4 concurrency). Disabled groups are inactive and never block another
  group. New Script Report `Diesel Group Analysis` (`card/card/report/diesel_group_analysis/*`): filters
  `company` (required, `resolve_company`), `from_date` and `to_date` (required, period length capped at
  `MAX_DAYS = 400`), optional `group`. Output rows per (group, date): **direct fill (measured)** rows for a
  submitted Project Diesel Fill whose `card_equipment` is a group member on the fill date, with litres = fill
  litres; **allocation (estimated)** rows for a submitted tank-style Project Diesel Fill (no `card_equipment`)
  whose FR-157 `diesel_fill_allocation` row names a group member, with litres = row's `allocated_litres` and the
  stored basis (FR-157 stores `estimated` today); **shared bucket (estimated)** aggregated row per tank fill whose
  allocation touched the group, summing the fill's other allocation rows (non-members or members of groups outside
  the report filter). The summary carries two tiles ("Group litres", "Shared bucket (outside the group)") so the
  reader never adds the two by hand — the shared-bucket row is a diagnostic and does NOT add to the group total.
  Basis labels are translated literals (`_("measured")`, `_("estimated")`) and the FR-033 + FR-157 convention lives
  in constants `BASIS_MEASURED` / `BASIS_ESTIMATED` — an allocation row stays "estimated" (Lesson 13: never
  relabel an estimated row as measured). A legacy tank fill submitted before FR-157 carries no allocation rows and
  so does NOT contribute to any group row (owner decision 2026-11-10 on #31, closure plan C-06: no backfill, the
  FR-033 read-time split lives in `card.diesel.allocate_project_diesel` and the Equipment Diesel Analysis report).
  Hooks: the generic company-scope hooks of FR-131 already register `Equipment Operating Group` in
  `card/hooks.py` `_COMPANY_SCOPED`, so no `hooks.py` edit is needed — the hooks become active now that the
  DocType exists and the `test_present_planned_doctypes_carry_a_company` guard passes with the new JSON. Sidebar:
  Diesel Group Analysis added to `card/card/sidebar/card_reports/card_reports.json` right after Diesel Variance &
  Anomaly. Defaults: no change to any posting, card, fill, allocation or report other than the new report; an
  empty catalog of groups (the default on every existing company) is equivalent to WP-J being disabled — no group,
  no row in Diesel Group Analysis, every other report unchanged. Role / DocPerm: no role or DocPerm widened beyond
  O-09/16/20 — the DocType grants read/report to Card User, Card Supervisor and Accounts Manager, write to Card
  Manager and System Manager (pattern of Card Stop Reason / Card Diesel Price); no `ignore_permissions` beyond the
  tests' own fixture `insert(ignore_permissions=True)`. FR-100 preserved: the report never writes a GL entry, never
  changes a card and never splits a legacy fill. Tests: `card/tests/test_operating_group.py` (29 tests across four
  classes — `TestEquipmentOperatingGroupRules` covers the create path, the duplicate-name refusal, the dates
  guard, the overlap guard within one group and across two groups, the disabled-group slot release, the Lesson 12
  mutation proofs (overlap guard and company check each removed in isolation and shown to let a bad row in), the
  Lesson 5 child permlevel guard against the DocType; `TestEquipmentOperatingGroupAccess` covers BOLA — a Company
  B user cannot read a Company A group through `has_permission` / `frappe.get_list` / `frappe.client.get`, cannot
  create a group in Company A and cannot add a Company A equipment to a Company B group;
  `TestEquipmentOperatingGroupDeleteProtection` covers the disabled-group fade-out in the report; the main
  `TestDieselGroupAnalysisReport` covers a direct fill for a member (measured), a direct fill for a non-member
  (not reported), a tank fill that splits across members and a shared bucket (sum equals the fill litres — no
  litre counted twice, allocation basis stays `estimated`), a tank fill with only members (no shared bucket), a
  tank fill with no members (no row), effective dates shape membership, the `group` filter narrows to one group,
  the date-range validation, cross-company filter refusal; `TestOperatingGroupConcurrency` covers the Lesson 4
  two-connection race through committed transactions). Patch: NONE — this is an add-only DocType, there is no
  existing data to migrate and the new sidebar entry is a JSON edit picked up by the standard `bench migrate`.
  Files touched: `card/card/doctype/equipment_operating_group/equipment_operating_group.json`,
  `card/card/doctype/equipment_operating_group/equipment_operating_group.py`,
  `card/card/doctype/equipment_operating_group/__init__.py`,
  `card/card/doctype/equipment_operating_group_member/equipment_operating_group_member.json`,
  `card/card/doctype/equipment_operating_group_member/equipment_operating_group_member.py`,
  `card/card/doctype/equipment_operating_group_member/__init__.py`,
  `card/card/report/diesel_group_analysis/diesel_group_analysis.json`,
  `card/card/report/diesel_group_analysis/diesel_group_analysis.js`,
  `card/card/report/diesel_group_analysis/diesel_group_analysis.py`,
  `card/card/report/diesel_group_analysis/__init__.py`,
  `card/card/sidebar/card_reports/card_reports.json`, `card/locale/ar.po`, `card/locale/main.pot`,
  `card/tests/test_operating_group.py`, `website/src/content/docs/releases/whats-new.md`,
  `website/src/content/docs/ar/releases/whats-new.md`. Impact: new DocType and new report, no role / DocPerm / user
  permission widened, no `ignore_permissions` added, no whitelisted endpoint added, no GL entry, no change to any
  posting rule (FR-100 preserved), no change to any existing report, no patch. Rollback: revert the commit; a
  migrated site drops the empty `Equipment Operating Group` and child tables with the standard
  `bench uninstall-app` only; otherwise leaves them in place (they are inert when empty). The sidebar entry stays
  until a future JSON edit removes it.
- **FR-156 — Credit note for non-taxable customer-side deductions, per-company opt-in (#49, #126; closure plan
  WP-U, conflict C-10, owner decision O-15).** Reason: #49 asks for cancellations/returns to be posted correctly;
  the owner's 2026-10-15 ZATCA rule refused a non-taxable customer-side deduction on the monthly Sales Invoice
  (no negative SI lines and a Net Total discount would shift the VAT base). C-10 resolves it with a per-company
  option: Refuse (the default, and an empty value) keeps the historical refusal exactly; Credit note posts the
  deduction as a separate draft Sales Invoice with `is_return` = 1 so the main SI carries no negative line.
  New field on the `Card Company Settings` child table (`card_company_settings.json`):
  `non_taxable_customer_deduction` (Select, permlevel 1, default "Refuse (non-taxable customer deduction)";
  options "Refuse (non-taxable customer deduction)", "Credit note (non-taxable customer deduction)"). New reader
  `card/gl/preflight.py` `credit_notes_non_taxable_customer_deduction(company)`. `card/gl/posting.py`
  `_card_lines` returns a 4-tuple `(card, lines, discount, cn_deductions_total)`: when the caller passes an open
  `credit_note_items` list, a non-taxable customer-side deduction is appended to it (card name, project, cost
  center, equipment, item, account, amount, description) and excluded from `lines` and `discount` instead of
  refused. `_plan_monthly_posting` passes the open list only on the customer side and only when the company's
  mode is Credit note; the main SI's log source amount adds back the deferred deductions so the submit-time
  reconciliation check (lines total == sources total) stays honest across the main SI and the CN; the preview
  adds a warning naming the number and total of deductions that will be issued on the CN. `card/gl/events.py`
  `_build_non_taxable_credit_note` runs in `on_submit` of the main Sales Invoice: re-derives the deductions by
  walking the cards the log reserves (immutable on a submitted card), re-checks the current mode (Refuse now
  when build was Credit note is refused fail-closed with a translated message), locks the main log row
  `FOR UPDATE` (two-connection race, Lesson 4) and creates a standalone draft Sales Invoice with `is_return` = 1
  (no `return_against` on purpose: the deduction items are not on the main SI so ERPNext's
  `validate_returned_items` would noise-print; the link is kept on the CN log and on each CN line's description).
  Each CN item carries the `vat_zero_item_tax_template`, so the CN's taxes computation adds no VAT line. The CN's
  own `GL Posting Log` row is created with `origin = "Credit Note"` (new option) and `remarks` starting with the
  backlink tag `"FR-156 credit note for <main log name>"`; `GLPostingLog.validate` extends the posting-key logic
  (`card/card/doctype/gl_posting_log/gl_posting_log.py`) with a parallel CN digest clause so the DB unique index
  blocks a second CN for the same main log. Idempotent: a repeated submit finds the active CN via the backlink
  tag and returns it. Backlinks: the CN log carries the main log on `remarks`; each affected card carries an
  Info Comment naming the CN and the amount (no new field on `Card Monthly Card`). Cancel path (pattern of
  FR-110 `journal_link.py`): cancelling the main SI is refused while an active CN exists; the accountant
  cancels or deletes the CN first, so the pair cancels atomically; cancelling the CN alone leaves the main SI
  submitted. FR-004 kept (CARD never auto-submits): the CN is left as a Draft for the accountant's review.
  Role / DocPerm: unchanged (writer still restricted to System Manager / Card Manager as every other posting
  rule; no `ignore_permissions` beyond the `card_gl_build` flag already used for the generated invoice and log).
  Defaults: SDCE and every existing company start on Refuse (the current behaviour); the owner flips to Credit
  note per company only after the tax adviser answers (O-15). Tests: `card/tests/test_credit_note.py` (Refuse
  mode still refuses, mode reader, main SI carries no negative line, submit builds the CN draft standalone with
  the zero-rate template, main SI total matches sources at submit, backlink tag, card Comment names the CN,
  taxable and non-taxable deductions split cleanly, idempotency, cross-company isolation, mode flip between
  build and submit is refused, cancel path pair, two-connection race builds at most one CN, Lesson-12 mutation
  guards per branch);
  `card/tests/test_payment_entry_parity.py` (pair outstanding sums to zero after a native ERPNext Payment Entry,
  GL entries of the pair plus PE net to zero on the customer's party ledger, company currency label O-17).
  Files touched: `card/gl/posting.py`, `card/gl/events.py`, `card/card/doctype/card_company_settings/card_company_settings.json`,
  `card/card/doctype/gl_posting_log/gl_posting_log.json`, `card/card/doctype/gl_posting_log/gl_posting_log.py`,
  `card/gl/preflight.py`, `card/locale/ar.po`, `card/locale/main.pot`, `card/tests/test_credit_note.py`,
  `card/tests/test_payment_entry_parity.py`, `card/tests/test_print_formats.py` (4-tuple unpack), `card/tests/test_sided_totals.py` (4-tuple unpack).
  Impact: a new per-company option (default-neutral); no DocPerm or role change; no accounting change in Refuse
  mode; in Credit note mode CARD creates one extra draft Sales Invoice per month per customer with non-taxable
  customer-side deductions (the accountant submits both as today). No whitelisted endpoint added. Rollback:
  revert the commit; a migrated site keeps the new field and the new origin option, both inert while the mode
  stays Refuse (the default) and no "Credit Note" log exists.
- **FR-158 — Card Monthly Card day row intake provenance (#52, #44; closure plan WP-N2).** Reason: #52 and #44 call
  for every day row entered from paper, a WhatsApp photo, the mobile app or an external import to keep where it
  came from, so the office can prove why a card day exists and so the same source never creates two day rows. The
  closure plan's `INTAKE-PROVENANCE-DESIGN.md` names Card Monthly Card as the second target for this provenance
  after Equipment Transport (FR-146). Four new fields on `Card Monthly Card Day` (child table of Card Monthly
  Card), all optional and `no_copy`, inside a collapsible "Intake source" section: `intake_source` (Select,
  default `"manual"` — `"manual"` | `"paper"` | `"whatsapp"` | `"mobile"` | `"import"`), `intake_source_key`
  (Data, `search_index`), `intake_received_on` (Datetime) and `intake_evidence_hash` (Data, `read_only`, length
  64). Every new field stays at permlevel 0, matching the parent `days` table permlevel (FR-148 child permlevel
  guard runs clean). The controller is a new helper in `card/intake.py` (extends the FR-146 module instead of a
  new file): `apply_card_day_intake` runs in `validate` after `card.governance.on_validate`, and
  `freeze_submitted_card_day_intake` runs in `before_update_after_submit` after `card.governance`. Both are wired
  through the existing `_CARD_EVENTS` map in `card/hooks.py` — no new `doc_events` key on the parent and no change
  to the source-event chain (FR-123, FR-143 and the period lock keep their order). Dedupe guard
  (`_check_day_intake_dedupe`): when both `intake_source` (not `"manual"`) and `intake_source_key` are present,
  the pair uniquely identifies a day row — within one card draft and across every live card (docstatus 0 or 1) of
  the same company-month; a cancelled card frees its keys. The check takes a locking read on the sibling cards'
  day rows with `frappe.qb ... .for_update()` through a join to the parent `Card Monthly Card` (same pattern as
  FR-146's company lock on the transport), so under REPEATABLE READ the second of two concurrent saves sees the
  first one's committed rows and is refused. Hash (`_server_day_hash`): the server writes it, never the client —
  on a new row the value is empty unless an adapter sets the server flag through `set_card_day_evidence_hash`
  (documented entry point for WP-N3); on a resave the stored row's value is kept; on an amendment the hash of the
  source card's day with the same (source, key) pair is carried over. Submit freeze: every intake field of a
  submitted card day is refused on every route — form save, REST PUT (`frappe.api.v1.update_doc`), `frappe.client
  .set_value` on the child row, savedocs and bulk update — also when a Property Setter opens `allow_on_submit` on
  them. New patch `card.patches.v4_8_0.n2_default_intake_source` sets `intake_source` = `"manual"` on every
  existing day row that stored it empty (one `set_value` per row, `update_modified=False`, idempotent); the
  controller already reads empty as `"manual"`, so the patch is cosmetic for the Desk and for reports and never
  reprices or submits a card. Opt-in / warn-only compatibility: every new field is optional, the dedupe guard
  fires only when both source and key are present and source is not `"manual"`, a day row with no intake fields
  behaves exactly as today, and existing submitted cards keep their values. New tests
  `card/tests/test_card_day_intake.py` cover: baseline (a card without intake fields saves and submits unchanged;
  a row stored before FR-158 resaves unchanged); dedupe within one card; dedupe across cards within the same
  company-month; same pair in a different month or a different company is allowed; cancelled card frees its key;
  submitted card still holds its key; invalid source refused; future `intake_received_on` refused; server-written
  hash kept; a client hash on insert is dropped (every route — Desk save, REST PUT with child rows,
  `frappe.client.set_value`); intake fields frozen after submit over REST PUT; a Property Setter opening
  `allow_on_submit` cannot change them; a cancel that forges an intake field is refused by `card.cancel_reason.
  _refuse_changes` (FR-123, neutral=False — Card Monthly Card is an FR-123 doctype); amendment keeps the keys and
  the hash; the patch is idempotent on a second run; Lesson 12 mutation tests prove each guard's own failure
  (dedupe guard off → a dup inserts; freeze hook off and allow_on_submit on → a REST PUT changes the stored
  intake; normaliser off → a forged client hash reaches storage); two-connection race (`test_two_concurrent_saves
  _with_one_key_refuse_the_second`) proves the parent lock plus the locking read refuse the second request
  (committed test data, cleaned in tearDown). Impact on permissions: none (no role, DocPerm or `ignore_permissions`
  change; the hash field's `read_only` carries into Frappe's own child-row refusal). Impact on accounting: none
  (`card/gl/*` untouched; CARD still never writes GL, totals unchanged). Impact on data: on a new row the fields
  are empty; after a migrate the patch backfills `intake_source` = `"manual"` on every day row that had it empty.
  Impact on the API: `card/intake.py` gains four public names — `apply_card_day_intake`,
  `freeze_submitted_card_day_intake`, `set_card_day_evidence_hash`, `DAY_SOURCES` and `DAY_DEFAULT_SOURCE`; no
  existing function changes signature. Rollback limits: the code and the patch can be rolled back; the four columns
  added to `tabCard Monthly Card Day` stay (standard Frappe DocType rollback behaviour), and the backfilled
  `intake_source = "manual"` stays visible on every day row (semantically equivalent to the pre-FR-158 empty
  state). Owner questions: none for this WP on top of #52's answered one in `INTAKE-PROVENANCE-DESIGN.md`. Refs:
  #52, #44, FR-146 (precedent for the evidence-hash and submit-freeze pattern), FR-148 (child permlevel guard),
  FR-123 (cancel refuses changes), Frappe 16.55.2 REPEATABLE READ snapshot + locking read semantics. Closure plan:
  section C row N2.
- **FR-157 — Diesel Fill Allocation rows for tank-style diesel fills, frozen on submit (#31, #47, #124; closure
  plan WP-G1, C-03, C-06, owner decision O-04).** Reason: #31/#47 ask for an audited per-equipment split of a
  project-tank fill (Σ = litres, the remainder lands on one row, zero hours/rate goes to a review queue); C-03
  resolves that against the owner's 2026-11-02 decision (FR-100: tank diesel never reaches GL) by keeping the
  split a labelled estimate for reports and the card only. New child DocType `Diesel Fill Allocation` with fields
  `equipment`, `card_equipment_name` (fetched), `basis` (`estimated`/`measured`; G1 writes `estimated` only, G2
  will add manual overrides), `rule` (`hours` or `hours×rate`), `hours`, `rate_used`, `allocated_litres`,
  `remainder`, `review_flag` and `frozen_on` (every field read-only; parent `allow_on_submit` = 0 keeps the rows
  frozen after submit). New table field `diesel_fill_allocation` and `allocation_review` note on `Project Diesel
  Fill`. The controller clears client-supplied rows on draft save (`_guard_allocation`, with a mutation test) and
  writes the rows in `before_submit` only — a fill with `card_equipment` set (one measured equipment) writes no
  rows and keeps today's FR-033 recorded path. New module `card/diesel_fill_allocation.py` (`plan_allocation`,
  `write_rows`, `HOURS_WEIGHTING`, `HOURS_RATE_WEIGHTING`) uses `card.diesel.project_operating_hours` and
  `card.diesel.split_by_weights` (so the remainder lands on the SAME equipment as the existing largest-remainder
  display rule), and `card.consumption.consumption_rate` on the fill date for Hours × Rate. Per-company
  `tank_estimate_weighting` on Card Company Settings (Select: `Hours (tank estimate)` default, `Hours × Rate
  (tank estimate)`; permlevel 1), seeded to `Hours` by the new idempotent patch
  `card.patches.v4_8_0.seed_tank_estimate_weighting` (writes only rows without a value, no `modified` bump; a
  second migrate finds nothing to do). No posting change: `card/gl/posting.py` is untouched; the allocation module
  imports nothing from `card.gl.*` and writes no GL entries. No backfill (C-06): the rows are generated at the
  moment of a NEW or AMENDED submit only; legacy submitted fills keep the FR-033 read-time estimate from
  `card.diesel.allocate_project_diesel`. Reports and the card read these rows only when G2 wires the fallback —
  G1 introduces the rows and the setting; the existing readers are not changed. Cancel: the FR-123 guard in
  `card.cancel_reason._refuse_changes` already compares every row and standard column, so a cancel that mutates
  the rows is refused with the FR-123 message. New tests: `card/tests/test_fill_allocation.py` (16 tests: Hours
  default, zero-hours review + remainder, Hours × Rate, Hours × Rate zero-rate review, all-zero no rows + parent
  note, rounding remainder on one row, direct-charge fill writes no rows, draft guard clears client rows,
  mutation proof when the guard is patched out, frozen on REST save, frozen on `frappe.client.set_value`, cancel
  refused on row change (FR-123) then clean cancel, posting module imports no GL, no GL Entry after submit,
  cross-company refused by `has_diesel_fill_permission`, amendment starts without rows and rewrites on submit).
  `card/tests/test_diesel_allocation.py` adds one legacy fallback test (a pre-FR-157 fill with the rows wiped
  still shows the FR-033 estimate). Impact — permissions: none; roles unchanged. Accounting: none; GL unchanged,
  posting path unchanged. Data: a new DocType + a new child table on `Project Diesel Fill` + a new parent note +
  one Select on Card Company Settings; the patch writes the default value only where empty. API: no new
  whitelisted method. Rollback limits: the patch's writes are idempotent (safe to re-run); removing the DocType
  after a submit drops the stored allocation rows for that company — the FR-033 reader continues to serve
  reports and the card (C-06 legacy behaviour).
- **FR-155 — Native-workflow state guards + bypass suite (#35, #51, #123; closure plan WP-D2b, C-14, owner
  decision O-10).** Reason: FR-152 (WP-D2a) shipped the three CARD Workflows inactive, with submit, cancel and
  return-reason routes guarded through `card/cancel_reason.py` → `card/governance_workflows.py`. FR-152 left two
  pieces for WP-D2b: the per-state edit lock Frappe enforces in the form only, and a comprehensive bypass test
  suite that proves no route can forge `workflow_state`, `return_reason` or the approver fields, skip a
  transition, or reach another company's queue. New function `card.governance.check_workflow_state_edit` runs at
  the end of the `validate` doc_events chain on Card Monthly Card, Equipment Transport and Project Diesel Fill
  (added to `_SOURCE_EVENTS["validate"]` in `card/hooks.py` so all three doctypes pick it up with no new hook
  entry per doctype). When an active Workflow is attached, the guard reads the stored `workflow_state` with a
  locking read (`for_update=True`, Lesson 4) and refuses the save unless the saving user holds a role listed in
  the stored state's `allow_edit` rows of the Workflow (`WorkflowStateEditError`, inherits
  `frappe.PermissionError`); a legitimate state transition (`doc` state ≠ stored state) returns early and is
  left to Frappe's `validate_workflow` and FR-152's `_check_submit`. Administrator is NOT exempt (FR-121
  precedent: Administrator holds every role, so Frappe allows them unless the role set carves them out — that is
  Frappe-native and intentional for the state-edit lock). Inactive Workflow (the default, O-10 — activation is
  owner setup action W-16): the guard returns at the `_active_workflow(doc.doctype)` check, behaviour unchanged.
  New file `card/tests/test_workflow_bypass.py` (19 integration tests): per-state edit lock on every doctype
  (direct call, wiring order, Card-User-refused and Card-Manager-allowed in Pending Review, legitimate
  transition kept through, mutation proof by patching the guard out); direct-submit refusal on every bypass
  route (`frappe.client.set_value` on `docstatus` / `workflow_state` / `return_reason`, `frappe.client.insert`
  with `docstatus = 1`, REST PUT with a forged state by a non-transition user, savedocs Submit on transport and
  fill, `bulk_workflow_approval`, Administrator); return-for-correction flow confined to the endpoint on every
  doctype; cancel path routed through `cancel_with_reason` even under bulk update at `docstatus = 2`;
  second-company approval queue isolation across `frappe.get_list` of the doctype, the same filtered by
  `workflow_state`, `apply_workflow` on a foreign doc, and the Workflow Action list; mutation proofs (Lesson 12)
  for FR-152's direct-submit guard (`governance_workflows._check_submit`) and cancel-route guard
  (`governance_workflows.check_cancel_route`), each patched out to show the test fails. Impact: permissions — no
  role, DocPerm, user permission or whitelist decorator added or widened; the new hook only denies. Accounting —
  none (no GL; nothing posts). Data — no DocType JSON changes, no new field, no patch; `card/hooks.py` gets one
  additional entry in `_SOURCE_EVENTS["validate"]` so all three transaction doctypes run the guard. API —
  unchanged while every Workflow is inactive (the default); once an owner activates a Workflow for a doctype,
  the state-edit guard refuses a save by a user who does not hold an `allow_edit` role for the stored state
  (behaviour change tied to activation, O-10 / W-16). Known limitation: `check_workflow_state_edit` fires on
  `validate` only (save and submit); it does not fire on `update_after_submit` (Frappe runs
  `before_update_after_submit` without validate), so updates to `allow_on_submit` fields on a submitted
  Equipment Transport keep going through FR-152's state field protections (`workflow_state`'s
  `allow_on_submit = 0`) and DocPerm, but not through this guard — the per-state role check targets draft and
  transition flows, which is where the owner-approved lock matters. Rollback limits: a code rollback leaves no
  schema or data change; the three CARD Workflows remain, inactive by default. PR: TBD.
- **FR-152 — Native approval Workflows for the monthly card, transport and diesel fill, created INACTIVE (#35 G1,
  #51, #123; closure plan WP-D2a, C-14, owner decision O-10).** Reason: #35 G1 asks for native Frappe Workflows
  (Draft → Pending Review → Approved, Return for Correction with a reason, review skippable per company) without
  changing today's submit flow; C-14 resolves it by shipping the Workflows inactive, so activating them is an owner
  setup action (W-16) after P4 acceptance (O-10). New module `card/governance_workflows.py` (`ensure_workflows`,
  `backfill_states`, `remove_duplicate_state_custom_fields`, `review_required`, `on_validate`,
  `check_cancel_route`, `set_cancelled_state`, `return_for_correction` (`methods=["POST"]`),
  `workflow_action_query_conditions`, `has_workflow_action_permission`). Standard records only: Workflow States
  (Draft, Pending Review, Approved, "Approved – before governance", Cancelled), Workflow Action Masters (Send for
  Review, Approve, Return for Correction) and three Workflows ("CARD Monthly Card Approval", "CARD Equipment
  Transport Approval", "CARD Project Diesel Fill Approval"), each created **only when missing and with
  `is_active` = 0** by `after_install` and by the new patch `card.patches.v4_8_0.native_workflows_inactive`; an
  existing record (an owner's edit or activation included) is never changed. Docstatus mapping: Draft and Pending
  Review = 0, Approved and "Approved – before governance" = 1, Cancelled = 2; no transition leads to the cancelled
  or the "before governance" state. Per-state edit uses existing roles only (Draft: Card User, Card Manager,
  System Manager; Pending Review: Card Manager, System Manager; submitted and cancelled states: Card Manager);
  transitions: Send for Review (Card User, Card Manager), Approve (Card Manager; from Draft only while the company
  does not require the review), Return for Correction (Card Manager). The monthly card's Approve leaves
  self-approval to FR-143 (`allow_self_approval` = 1, the per-company Warn/Refuse rule decides); the transport and
  the fill keep Frappe's native rule (the creator cannot approve). New fields on the three DocTypes (collapsible
  section "Approval workflow"): `workflow_state` (Link Workflow State, hidden, read only, no copy, not allow on
  submit) and `return_reason` (read only, no copy, server-written). Server guards, called from the FR-123 entry
  points in `card/cancel_reason.py` (no new doc_events): **inactive** — behaviour unchanged; the server only keeps
  `workflow_state` in line with the docstatus (a client value is never kept); **active** — a submit is accepted
  only as a workflow transition the user holds from the stored state (form Submit, REST insert with docstatus 1,
  REST PUT docstatus 1, `frappe.client.submit`, savedocs Submit and bulk submit are refused), an approval from
  Draft is refused when the company requires the review, a return to Draft needs the reason of
  `return_for_correction` (an Info Comment records actor and reason), and a cancel is accepted only from
  `card.cancel_reason.cancel_with_reason`, so a Workflow cancel action (also one whose state `update_field` fills
  `cancel_reason`), a REST cancel and `frappe.client.cancel` are refused. `card/cancel_reason.py` (additions only):
  `cancel_with_reason` marks its own cancel; the cancel comparison skips a Workflow's state field only when it is
  the dedicated `workflow_state` (a Workflow whose state field is a business field, for example a Card Daily Log
  `approval_status`, can no longer change it by a cancel; FR-142 kept). Review toggle: per-company Card Company
  Settings `card_review_required` (default 0), read with a safe default of 0 while the field does not exist; the
  field itself is added after WP-S2 merges or by WP-D2b (Card Company Settings is WP-S2's file in this wave).
  Approval queues: `card/hooks.py` adds a Workflow Action `permission_query_conditions` and `has_permission`, so a
  Workflow Action of these DocTypes follows its document's company (Frappe's own rule is role-only). Connections:
  new `card_monthly_card_dashboard.py`, `equipment_transport_dashboard.py`, `project_diesel_fill_dashboard.py` list
  the GL Posting Log, Purchase/Sales Invoice, created Card Equipment Assignment and amended copies (read only,
  Frappe's standard dashboard data). Form: the "Return for Correction" action asks for the reason
  (`card/public/js/cancel_reason.js`). Patch: removes a Custom Field `workflow_state` an earlier Workflow created on
  these DocTypes (column and values kept), then sets `workflow_state` of existing records from their docstatus with
  a query (docstatus and `modified` unchanged): drafts → Draft, submitted → "Approved – before governance",
  cancelled → Cancelled; a record already in a state of its Workflow with the same docstatus keeps it, so a second
  migrate changes nothing. Impact: permissions — no role, DocPerm or user permission added or widened; the new
  Workflow Action hooks only deny. Accounting — none (no GL; the posting flow reads submitted records as before).
  Data — two new columns on each of the three tables, three Workflows, Workflow States and Action Masters; the
  state column is filled for existing records. API — none while inactive; once the owner activates a Workflow, a
  direct submit or a cancel outside the form's Cancel is refused for that DocType. Tests:
  `card/tests/test_native_workflows.py`; `return_for_correction` added to `card/tests/test_bola_matrix.py` and to the
  endpoint table of `docs/governance/ROLE-ACTION-MATRIX.md` (cross-company and role refusals). Rollback limits: a code rollback leaves the columns, their values and the
  Workflow records (inactive, harmless); an activated Workflow must be deactivated by the owner before a rollback,
  or Frappe keeps applying it without the CARD guards. PR: #236.
- **FR-149 — README badges trimmed (owner request 2026-11-12).** Keeps CI, CodeQL, coverage, release, license and one
  Frappe/ERPNext v16 badge; drops the docs-site, separate ERPNext, Python and Conventional Commits badges (the
  documentation buttons, the installation page and CONTRIBUTING cover them). The Arabic tagline is marked right to
  left so it displays in order. README only; rollback: revert the commit.
- **FR-149 — "What's new" in English and Arabic; short README (owner request 2026-11-12).** Reason: the owner
  asked that every update appear on the documentation site with an explanation in Arabic and English, and that the
  README become a short professional entry point that links to the site. Adds `website/.../releases/whats-new.md`
  (EN and AR: merged-but-unreleased changes in plain language and every released version) and a Development and
  contributing page (EN and AR) that takes over the README's development, checks, contributing and release
  sections. The README keeps logo, badges, a short description, highlights, quick start, documentation links,
  contributing, security and license. AGENTS.md, the pull request template and `website/WRITING-GUIDE.md` require a
  What's new entry with every change; the docs workflow warns on a pull request that changes `card/` or
  `CHANGELOG.md` without one, and also rebuilds the site when `CHANGELOG.md` changes. Affected functions: none; no
  app code, permission, accounting, data or API change. Rollback: revert the commit.
- **FR-150 — CARD Mobile daily log screens for operators (#44, #123, FR-022; closure plan WP-K3).** Reason: #44
  asks for daily entry and #123 for daily entry with operator/supervisor approval; FR-142 added the Card Daily Log
  on the server but an operator could only reach it in CARD Desk, which operators cannot open. New CARD Mobile
  (`frontend/`) screens: **My daily logs** (`/cdms/daily-logs`: the user's own drafts and submitted logs, newest
  first, with their state), **New daily log** and **Edit daily log** (date, project, one row per machine of the
  operator on that project with day, night and stopped hours and notes; machines added or removed; a draft only),
  **Daily log** (state as stored: Draft, Pending, Verified by supervisor, Approved, Returned for correction with
  the return reason) with **Send to supervisor** (submit) on a draft and **Correct this daily log** on a returned
  log. The correction is two requests: 1. cancel the returned log (only `docstatus` and `modified` are sent);
  2. ask the server whether any log already amends it (`amended_from` filter, the user's own permissions) and, if
  none, create the corrected draft that amends it with the same header and rows. When step 2 fails (network,
  validation, period lock, session), the log stays cancelled and "Returned for correction": **My daily logs** keeps
  listing it with the badge "Corrected draft missing" and the log offers **Create corrected draft**, which repeats
  step 2 only. A log that some log amends offers nothing; if a correction was created meanwhile, the page opens it.
  Server backstop: a second amendment of the same log gets the same name (Frappe `<log>-1`) and the daily log
  duplicate guard refuses the same equipment, project and date, so a retry never creates a second correction. A
  save or submit over a newer version (`TimestampMismatchError`) shows a short translated message with a
  **Reload** button that reads the stored log again (not Frappe's raw text). A stored stop reason is shown by its
  readable name: the reason's `reason_name` for users who may read the reasons, otherwise the part of the record
  name before " - <company abbreviation>" (CARD's stop reason naming, `reason_docname`); no permission is widened.
  Stop reasons that fail to load for any reason other than a refusal are said on the form (the hours can still be
  saved). A bottom-navigation tab and a Home link open the list. Affected code: `frontend/src/router.ts` (four routes), `frontend/src/data/api.ts`
  (`listResource`, `getResource`, `insertResource`, `updateResource`: Frappe's standard `/api/resource` routes),
  new `frontend/src/data/dailyLog.ts`, `frontend/src/pages/DailyLogList.vue`, `DailyLogForm.vue`,
  `DailyLogView.vue`, `frontend/src/components/DailyLogBadge.vue`, `DailyLogDetail.vue`, `DailyLogRowFields.vue`,
  `BottomNav.vue` (fifth operator tab), `Home.vue` (link), `frontend/src/i18n.ts` (`__()` returns the English
  source when there is no `window`, for unit tests), `frontend/src/data/api.ts` (`ApiError.excType`),
  `frontend/vite.config.ts` (two Vitest projects: `unit` as before, `pages` mounts the pages with the in-memory
  renderer `frontend/src/test/renderer.ts` in the environment `frontend/src/test/web-env.ts`; no new dependency). The server decides everything: no CARD endpoint was added; the
  screens use the standard REST routes under the user's own permissions (Card Operator `if_owner`, the FR-131 company
  scope, every FR-142 rule), the machines and projects come from the existing `card.materials.get_portal_context`,
  the company from the user's Active Employee (the server refuses a project of another company). The screens send
  only the fields an operator enters (`project`, `log_date`, `notes`, `company` on create; row `equipment`, hours,
  `notes`, and the stored stop reason and responsible party kept as they were) plus `modified` (a save over a newer
  version is refused); submit and cancel send only `docstatus` and `modified`. No approval, editor, preparer or
  status field is ever sent, and no approve, verify or return action is offered to any role on CARD Mobile:
  supervisors and managers get a link to the log in CARD Desk. The stop reason picker shows only to users who may
  read the company's stop reasons (an operator may not: the server refuses and the picker is hidden; the supervisor
  names the reason). A daily log has no money field; none is read or shown (O-20). New strings: CARD-specific
  msgids, generic words under the context "Card Mobile", Arabic in `card/locale/ar.po` and `main.pot`; logical
  (RTL-safe) sides, LTR numbers and dates. Tests: `frontend/src/data/dailyLog.spec.ts` (actions per state and role,
  no approval action for any role, payload allowlists without approval or money fields, list fields, submit and
  correction bodies, a failed second request recovered from the list, no second correction, stop reasons refused
  for operators and other failures not hidden, stale saves, stop reason labels, error display),
  `frontend/src/test/DailyLogPages.spec.ts` (the pages mounted: a correction never submits, recovery after a failed
  correction, nothing offered on a corrected or unknown log, existing correction opened, stale submit and save with
  Reload, a submitted log never shows the form, stop reason failure warning, readable stored reason, list badge),
  `frontend/src/pages/DailyLog.spec.ts`
  (rendered actions per state and role, return reason, stored state, no money, error box, RTL: logical sides only,
  LTR numbers and dates, translatable strings), `card/tests/test_mobile_daily_log.py` (the same REST bodies as a Card
  Operator on Frappe: create, own-only list and read, save with a stale stamp refused, submit by docstatus, forged
  approval fields ignored, stop reasons refused, correction of a returned log, a failed correction listed and
  recovered, a second correction refused by the server). Defaults, pending the owner's confirmation: the operator
  corrects a returned log on the phone; the log's company is the operator's Active Employee company; approvals stay
  in CARD Desk; the new strings are in Arabic only (bn, hi and ur show English). Impact: permissions none (no role,
  DocPerm or endpoint added); accounting none; data none (no schema or patch); API none (existing REST routes).
  Rollback: revert the frontend files and rebuild. Logs created or corrected from the phone stay as ordinary Card
  Daily Logs (drafts, submitted, cancelled and their amendments) and are not undone by the rollback; a returned log
  cancelled on the phone whose corrected draft was not created stays cancelled and is corrected in CARD Desk
  (Amend) after a rollback. PR #234.
- **FR-149 — Documentation site: screenshots, generated Reference, Arabic home and font (follow-up to PR #229).**
  Reason: the owner asked for professional screenshots of every screen, a better Arabic font, and a site that stays in
  sync with the repository. Adds 96 screenshots (48 screens, English and Arabic UI) captured from a disposable demo
  site with fictitious data (`website/scripts/screenshots/seed_demo.py`, `capture.mjs`, `shots.json`, `place.py`);
  a generated Reference section (every DocType with its fields and permissions, every report with its filters and
  roles, every whitelisted method) built from the code by `website/scripts/generate_reference.py` on every build;
  an Arabic home page; IBM Plex Sans Arabic (self-hosted, SIL OFL) for Arabic text; `sharp` 0.35.5. The docs
  workflow now also rebuilds and republishes when `card/**` changes on `main`, and warns (never blocks) when the
  committed Reference pages are stale. AGENTS.md asks agents to regenerate the Reference and update the pages with
  each change. Affected functions: none; no Python, DocType, permission, accounting, data or API change. Rollback:
  revert the commit; the previous site is republished from `main`.
- **FR-149 — CARD documentation site (`website/`, Astro Starlight, English + Arabic).** Reason: the owner asked for a
  full user and API documentation site in the style of the Whatomate docs. New static site under `website/`
  (sections Getting Started, Features, Reports, API Reference; English at the root and Arabic RTL under `/ar/`),
  written from the current code with fictitious example data only, and a GitHub Pages workflow
  `.github/workflows/docs.yml` (builds on pull requests that touch `website/`; deploys from `main` only after
  Pages is enabled in the repository settings). Affected functions: none; no Python, DocType, permission,
  accounting, data or API change. Note: a GitHub Pages site is public even for a private repository. Rollback:
  revert the commit and disable Pages; nothing on any site changes.
- **FR-144 — Effective-dated diesel consumption rates: type default and equipment override (#31, #42, #47; closure
  plan WP-H1).** Reason: #31 asks for expected consumption = operating hours × an effective-dated rate (litres per
  operating hour) per equipment or equipment type with a per-equipment override, scoped per company; #42 for a
  per-equipment hourly consumption baseline; #47 for each machine's own L/h. Until now only the static Card Equipment
  `expected_consumption` existed. Two new child DocTypes with `valid_from` (required), `litres_per_hour` (required,
  zero or more) and `reason`: **Card Consumption Rate** = Card Equipment `consumption_rates` (the equipment's own
  rates; the table and every row field at permlevel 1, the level of the static field, so Frappe applies the
  equipment's level-1 rights to the field values on every path: form, `frappe.client.get` / `get_list` / `get_value`,
  report view fields and filters, change history. Known limit (Frappe v16, tracked as FR-148): filters and
  `order_by` on `litres_per_hour` in `frappe.client.get_list` / `get_value` of the child DocType itself
  (`parent="Card Equipment"`) are not permission-checked by Frappe for a child DocType without its own permissions,
  so a level-0 reader can still infer a rate by filtering, without reading it (documented by
  `test_known_limit_child_list_filter_reveals_rate`); System Manager and Card Manager write, Card User and Accounts Manager read, Card
  Supervisor (level 0) and Card Operator / CARD Mobile (no read on the equipment) see no rate, O-20); **Card Type
  Consumption Rate** = Card Equipment Type `default_consumption_rates` (the type default; level-0 fields because the
  type has no level-1 DocPerms; optional `company`: a row for one company or, empty, for every company; the type now
  tracks changes). Who changes type rates: only Card Manager and System Manager (checked in
  `CardEquipmentType.validate` through `card.consumption.validate_type_rate_changes`; Card User keeps writing the
  other type fields; no DocPerm added); a company-restricted user only rows of a permitted company (a row with no
  company applies to every company, so only an unrestricted user adds, changes or removes it). The row's `company`
  Link has `ignore_user_permissions` = 1: without it, Frappe's User Permission check on child link values
  (`Document.check_permission`) would lock a company-A user out of reading or saving the whole type as soon as it
  has a company-B row; write access stays enforced by `validate_type_rate_changes`, and other companies' type rows
  stay readable to type readers (rates, not amounts; known limit).
  A row is valid from its date until the next row of the same table (and company) — no end date; two rows of one
  table (and company) on the same date are refused. A row dated before today is final: its date, rate, reason and
  company cannot change and it cannot be removed; a correction is a new row, and a new backdated row needs a reason
  (`validate_past_rows`; a new table, so no existing behaviour changes). New read-only helper
  `card.consumption.consumption_rate(equipment, on_date)` / `consumption_rate_details` (source and valid_from): the
  equipment's row valid on the date → the static per-hour `expected_consumption` when set (0 = not set) → "Daily
  standard" `daily_diesel_consumption / daily_hours` when both are set → the type row for the equipment's company →
  the type row with no company → None (order changed by the follow-up below; Equipment Diesel Analysis uses the same
  order, so the helper equals that report for every equipment with no dated row); not whitelisted, no REST endpoint. Known limit: the type step reads the equipment's current type, also for
  past dates. The static field stays (read-only on the form once dated rows exist; a change after that only shows a
  warning). The change history masks the equipment rate rows through the existing `card.field_privacy` rule (row
  fields above level 0), as for every other level-1 equipment value: Versions keep who and when, not the values;
  `card.field_privacy` is unchanged. Patch `card.patches.v4_8_0.seed_consumption_rates`: each equipment with a static
  value above 0 and no rate row (also one with daily figures, follow-up below) gets one row with that value valid from 2000-01-01
  (inserted on its own: no save, no new modified time); idempotent (an equipment with rows is skipped). Affected: new
  `card/consumption.py`, new `card/card/doctype/card_consumption_rate/*` and `card_type_consumption_rate/*`,
  `card_equipment.json/.py`, `card_equipment_type.json/.py`, `card/patches.txt`, locale,
  `docs/governance/ROLE-ACTION-MATRIX.md`. Tests: `card/tests/test_consumption_rate.py`. PR: #223. Impact:
  permissions none added (rows follow the parents' DocPerms and Company User Permissions; type rate writes narrowed
  to Card Manager / System Manager on a new table); accounting none (no GL, no posting reads the rate); data: one
  seeded row per equipment with a static rate, consumption_rate() returns the same value as before on every
  date; API: none (no new whitelisted method). No existing caller is switched: Equipment Diesel Analysis is
  unchanged. Rollback limits: a code rollback leaves the two new tables and the seeded rows in the database (unused
  by the older code); the static fields are unchanged, so the older behaviour returns as it was. The
  `ignore_user_permissions` property lives in the DocType JSON and is removed with the code; with an older FR-144
  build a company-restricted user would again be locked out of a type that has rows of another company.
  **Follow-up: per-hour rate takes precedence over the daily figure (PR #239).** Owner decision 2026-11-11:
  per-hour is the real rate when both exist (equipment with both a static `expected_consumption` and
  `daily_diesel_consumption` with `daily_hours`; 4 such equipment on Production). Affected functions:
  `card.consumption.consumption_rate_details` / `consumption_rate` (static per-hour now before the daily standard;
  the equipment dated row stays first), the seed patch `card.patches.v4_8_0.seed_consumption_rates` (edited in place:
  v4.8.0 is not released and docs/releases/DEPLOYMENTS.md records no Production run; equipment with a per-hour value
  is now seeded also when it has daily figures; equipment with only daily figures stays unseeded; still idempotent,
  never overwrites or adds beside an existing dated row), and Equipment Diesel Analysis (`execute`: expected litres =
  hours × per-hour when set, else hours × daily / daily_hours; message text updated, Arabic added). Report impact:
  for equipment with both figures, Expected litres, Variance and Variance % change from the daily basis to the
  per-hour basis; the Daily consumption column still shows the daily figure; equipment with only one figure is
  unchanged. Impact: permissions none; accounting none (display only, no GL, no posting reads the rate); data: the
  seed adds one more row for each both-figure equipment (its per-hour value from 2000-01-01); API none. Rollback
  limits: a code rollback restores the daily-first order in the helper and the report, but the rows already seeded
  for both-figure equipment stay and an older FR-144 build would then answer the per-hour value from them on every
  date (delete those seeded rows, reason "Seeded from the static expected consumption (FR-144)", to return to the
  daily basis). Tests: `card/tests/test_consumption_rate.py`, `card/tests/test_diesel_analysis.py`.
- **FR-147 — Card Period Run: versioned monthly period run with accountant approval (#49; closure plan WP-S1).**
  Reason: #49 asks for "source records → approved period run → draft billing documents → accountant approval",
  with the approval tied to the run version so that a source edited after the approval needs a new run and a new
  approval. New submittable DocType **Card Period Run** (one active run per company and month; header: company,
  month, year, version, `self_approval_rule`, approval fields, snapshot) with the child **Card Period Run Source**
  (source type and name, equipment, project, supplier, customer, side flags, supplier and customer amount,
  `supplier_posted` / `customer_posted`, last-modified time, fingerprint). The snapshot is built by the server on
  every draft save and on submit and covers the WHOLE month (posted and unposted): every source the monthly
  posting bills, selected with the filters of `card.gl.posting` without its "no invoice yet" filter — submitted
  Card Monthly Cards billing a supplier (`net_amount`) and/or a customer (`customer_net_amount`); submitted
  Project Diesel Fills of the month that are not imported WhatsApp sessions (supplier, the fill `amount`; with a
  VAT-inclusive diesel price the invoice books its net part); submitted Equipment Transports recorded before P1-2
  (supplier, `amount`) and, with the company's FR-139 setting Post, the transports with a responsibility that
  the transporter invoice carries (supplier, `amount` less a recovery deducted on that invoice) and the approved
  "Bill customer" monthly-invoice transports (customer, `billing_amount`). One row per document (both sides on one
  row; a transport the posting preview refuses today, e.g. a pre-P1-2 move with no cost project, still counts:
  the run total means "what the posting will bill once it can") with whether each side is already posted (an active CARD posting log holds it, or its invoice link is set;
  information only, so posting never makes a run stale and WP-S2 can compare the run with the unposted
  remainder); count and total per side; a snapshot fingerprint. The amounts and totals are GROSS source amounts (each
  document's own amount; a diesel fill at its fill amount), not invoice totals: with a VAT-inclusive diesel price
  and a VAT-registered supplier the posting books the net part. The run stores the company's configured
  `diesel_price_vat_basis` and, per fill, whether its supplier has a tax ID (the posting's rule; VAT is never
  inferred); both are in the snapshot fingerprint, so a change makes the run stale; WP-S2 must compare like with
  like. The filters copied from `card.gl.posting` carry a comment naming their source (WP-S2 should expose shared
  builders); a test proves the selection equals the posting's sources in Hold and in Post. Each document fingerprint is a SHA-256 of an
  explicit, versioned list of billing fields of the document and its rows (`FINGERPRINT_FIELDS`, version 1;
  amounts, quantities, parties, project, period, direction, posting eligibility), empty values left out, so a
  field added to a DocType later never makes an approved run stale. Client rows, totals, fingerprints and version
  are never kept. A new run takes the next version of its company-month (cancelled runs count), backed by a unique
  index on (company, month, year, version); a new version is cancel and amend (`build_run` amends the latest
  cancelled run). The version and the one-active-run guard lock the Company row and read the month's runs with a
  locking read (`frappe.qb ... .for_update()`). `check_current` compares the run with the live sources (added,
  removed, changed; posted since). Approval: an Accounts Manager (or System Manager) sets `approval_status` to
  Approved, or "Returned for correction" with a reason, on the submitted run (form buttons); a stale run is
  refused; the approval stores `approved_version` and `approved_hash`, and `approved_run()` returns the run only
  while it is approved for its current version and snapshot and the sources are unchanged. The approval fields
  are written by the server only on every route (REST insert with `docstatus` 1, `frappe.client.set_value`, REST
  PUT, savedocs, bulk update, bulk cancel): drafts and submit reset them, `before_update_after_submit` re-reads
  them under a lock, `before_cancel` restores the stored approval, preparers and rule under a lock, (corrected, not refused,
  as in FR-142; `owner` and `creation` are refused by the guard since PR #226, neutral wording), then refuses a
  cancel that changes any other field or row (the `card.cancel_reason` guard, `CancelChangesDocumentError`;
  Frappe skips validate on a cancel); a run approved and still current is cancelled by an approver only (a stale
  one by its preparers too). No self-approval (FR-142 pattern, reusing `card.daily_log._add_preparers` /
  `_has_any_role`): creator, submitter and every editor of the run and of every run of its amendment chain are
  preparers; the run's `self_approval_rule` "Warn only (period run)" (default: approve, message, `self_approved`)
  / "Refuse (period run)" (refuse; no role exempt) can be raised to Refuse at any time, never lowered, and an
  amendment keeps it; a new run, however it is created (build_run, Desk New, REST or frappe.client insert), is
  linked by the server to the month's highest-version cancelled run whatever the client sent, and its rule is
  Refuse when any run of the company-month has it; a saved run keeps its stored `amended_from` on every later save (Frappe checks it on insert
  only), so a client cannot drop the chain's preparers, rule or version. Nothing calls the run from posting yet (WP-S2 adds the opt-in requirement before
  `post_month`). Affected functions: new `card/gl/period_run.py` (`build_snapshot`, `document_fingerprint`,
  `check_current`, `prepare_run`, `record_submitter`, `check_transition`, `check_cancel`, `run_preparers`,
  `active_run`, `approved_run`, `run_state`; endpoints `build_run` (POST) and `period_run_status` (GET, read
  only; totals only with level-1 read)); new controllers (`on_doctype_update` adds the unique index) and
  `card_period_run.js` (current/stale banner, Approve / Return buttons); `card/company_scope.py`
  `COMPANY_SOURCES` + "Card Period Run" (its `amended_from`). Reads, without changing, `card.gl.posting`
  (`_customer_transports`, `_unheld_batch`, `_TRANSPORT_SOURCE_FIELDS`), `card.gl.preflight` and
  `card.transport_costs`. Tests: `card/tests/test_period_run.py` (47, including a mixed month whose gross totals per
  side equal the posting preview's sources (VAT-exclusive basis), and a two-connection concurrency test); two rows in
  `card/tests/test_bola_matrix.py`; `docs/governance/ROLE-ACTION-MATRIX.md` regenerated (two DocType rows, two
  endpoint rows). PR #222.
  Impact: permissions — new DocPerms on the new DocTypes only (Card Period Run: System Manager full; Card Manager
  read/create/write/submit/cancel/amend/print/export/report; Accounts Manager read/write/submit/cancel/print/
  export/report, needed by Frappe for the approval after submit; level 1 (the totals and row amounts) read by
  System Manager, Card Manager and Accounts Manager, roles that already read card amounts; nothing for Card
  Operator, Card User or CARD Mobile); no existing role or DocPerm changed; company isolation through the FR-131
  hooks already registered. Accounting: none (no GL, invoice or source write; the run is a review record). Data:
  two new tables and one unique index; nothing written to existing records; no patch. API: two new whitelisted
  methods and the DocTypes' REST resources. Known limits: the self-approval rule is per run only — WP-S2 (which
  owns Card Company Settings) must apply the stricter of a per-company rule and the run's rule; the preparers of
  the source documents are not counted as run preparers (owner question); `period_run_status` rebuilds the full
  live snapshot on every form refresh (backlog: cache or a lighter check if months grow large). Rollback limits:
  code rollback leaves the two tables and their rows (harmless, unused until WP-S2); delete the DocTypes to
  remove them.
- **FR-154 — An approved, current period run before the monthly posting, opt-in per company (#49; closure plan
  WP-S2).** Reason: #49 asks for "source records → approved period run → draft billing documents → accountant
  approval"; FR-147 built the run but nothing posted from it. New Card Company Settings fields (section "Period
  approval"): `require_period_approval` (Check, default 0) and `period_run_self_approval_rule` ("Warn only (period
  run)" default / "Refuse (period run)"; empty = Warn only). With `require_period_approval` = 1 the monthly posting
  of a company-month (`card.gl.posting._plan_monthly_posting`, both sides) is refused (`PeriodRunRequiredError`, a
  ValidationError, so the preview shows it as `blocked`) unless, in this order: the month has an active Card Period
  Run; it is submitted, approved, and the approval is for its current version and snapshot; it was not approved by
  one of its preparers while the company's self-approval rule is Refuse; every source the posting is about to bill
  is in the run on that side, for that party, with the run's fingerprint of the document as the posting read it
  (a fill also with the supplier VAT registration and the company diesel VAT basis the run holds); and the run is
  current (`check_current`). Amounts are never compared with invoice amounts: the run holds GROSS source amounts and
  the posting books the net part of a VAT-inclusive diesel price; the fingerprints cover the source amounts. VAT is
  never inferred. Routes covered (one gate in the builder): whitelisted `post_month` and `rebuild_month`, a direct
  or background-job call of `build_monthly_posting` / `rebuild_monthly_posting`, the preview (`preview_month`);
  `rebuild_monthly_posting` also checks the run state before it deletes the old draft. Concurrency: in a real build
  the gate reads the month's run rows with `frappe.qb … for_update()` and rebuilds the live snapshot with locking
  reads (the selection, every source document and its rows, the fill suppliers, the company's settings row:
  `period_run.build_snapshot(for_update=True)`, `check_current(for_update=True)`, `posting._rows`), so a run
  cancelled or approved, or a source changed or added, by another request is seen, and none can commit until the
  posting does; the preview does not lock. Self-approval: the stricter of the run's rule and the company's rule
  applies (`period_run.effective_self_approval_rule`): a run built while the company rule is Refuse takes Refuse, an
  approval checks the company rule again, and a self-approved run is refused for posting under the company's Refuse
  rule. The CARD Monthly Posting page shows the month's run (version, approval, current or changed) and, when the
  setting is on, why posting is refused (new GET `card.gl.posting.posting_period_run`, same role and company checks
  as the party list; run details only with Card Period Run read; no amounts). Affected functions:
  `card/gl/period_gate.py` (new), `card.gl.posting._plan_monthly_posting`, `rebuild_monthly_posting`,
  `_customer_transports` (optional locking read), `_rows` (new), `posting_period_run` (new);
  `card.gl.period_run._selection`, `build_snapshot`, `check_current`, `diesel_vat_basis`, `_vat_registered`
  (optional locking reads, default unchanged), `_strictest_rule`, `_approve`, `company_self_approval_rule`,
  `effective_self_approval_rule` (new); `card_company_settings.json`; `card_monthly_posting.js`. Tests:
  `card/tests/test_period_run_posting.py` (off by default and the run never read, the same invoice with and
  without the gate, every route refused, rebuild refused before the delete, each refusal reason, both sides post,
  FR-139 Hold and Post, stale run, VAT-inclusive diesel net against the gross run, basis and registration compared,
  side/party/fingerprint per document, another month, company and run self-approval rules, the screen read and its
  permission, locking in the build and none in the preview; two connections: a source changed, a source added, a
  supplier registered, the VAT basis changed, a switch to FR-139 Post and a run cancelled while the gate runs);
  `card/tests/test_bola_matrix.py` and `docs/governance/ROLE-ACTION-MATRIX.md` (one endpoint row). PR #235.
  Impact: permissions — none (no role, DocPerm or permission change; the new fields sit at permlevel 1 like the
  rest of the company row). Accounting: with the setting off, none (the posting is unchanged); with it on, postings
  are refused until the run is approved and current; the invoices built are unchanged. Data: two new columns on
  Card Company Settings (existing rows: 0 and Warn only = current behaviour); no patch. API: one new GET method;
  `post_month`, `rebuild_month`, `preview_month` and the builders refuse more when the setting is on. Known limits:
  the hand-booked invoice links (`link_supplier_invoice`, `link_accrual_journal`) and the submit of a CARD draft
  invoice are not gated yet (owner 2026-11-11: wanted, in a later wave, not in this change); a real build with the
  setting on locks every source document of the company-month until it commits (owner 2026-11-11: accepted). Rollback limits: a code rollback leaves the two columns (unused); drafts built
  under the gate stay valid ERPNext drafts.
- **FR-143 — Separation of duties on the monthly card (FR-006; #35, #51, #123; closure plan WP-D1, owner decision
  O-07).** Reason: owner 2026-10-19 "whoever created or entered a monthly card never approves it, enforced on the
  server" (R-13: the creator could submit his own card). A monthly card has no review step or Workflow yet (WP-D2),
  so its **approval is its submit**; D1 adds only the guard on that step. New module `card/governance.py`
  (`on_validate`, `before_submit`, `before_update_after_submit`, `before_cancel`, `card_preparers`,
  `approval_rule`), wired as additive `doc_events` of Card Monthly Card in `card/hooks.py` (after the existing
  FR-123, period-lock and posting events, which keep their order). New read-only, no-copy fields on **Card Monthly
  Card** (collapsible section "Monthly card approval", shown after submit): `submitted_by`, `approved_by`,
  `approved_on`, `self_approved`, and the hidden `edited_by` (every user who saved the draft; a submit request that
  also changes an editable field or row, and a REST insert with `docstatus` 1, records its user too; a plain submit
  does not). All are written by the server only on every route (form save/submit, REST v1/v2 insert and PUT,
  `frappe.client.insert/save/submit/set_value`, savedocs, bulk update/submit/cancel, Data Import): validate clears
  the approval fields and reads the creator (`owner`) and the editors from the database with a locking read (a sent
  `owner` or a changed `amended_from` is replaced by the stored one, as Frappe checks `amended_from` on insert only), an update after submit and a cancel restore the stored values. Preparers =
  the creator and every editor of the card and of every card of its `amended_from` chain; the approver of an
  earlier card of the chain is not a preparer of the correction; a draft saved before FR-143 counts its last saver
  (`modified_by`) as its editor. New per-company **Card Company Settings `card_approval_rule`** (permlevel 1, like
  the other company rules): "Warn only (card approval)" — the default, also with no company row or an empty value —
  submits with a warning and marks the card `self_approved`; "Refuse (card approval)" refuses the submit. No role
  is exempt (Administrator and System Manager included). The Card Daily Log keeps its own
  `Card Daily Log Settings.self_approval_rule` (FR-142): the two rules are deliberately not merged in this
  package (K1 backlog note; recorded in the registry). Impact: permissions — no role, DocPerm or permission hook
  added or widened; the rule row follows the FR-133 company scope of Card Settings (a company-restricted user
  changes only his companies' rule). Accounting — none (no GL, no posting change; amounts unchanged). Data — five
  new columns on `tabCard Monthly Card` and one on `tabCard Company Settings`; existing cards are not changed (the
  fields stay empty on cards submitted before FR-143; no patch). API — a submit by a preparer now returns a warning
  message (default) or a PermissionError (Refuse). Default behaviour unchanged: every submit that worked before
  still works. Tests: `card/tests/test_card_sod.py`. Rollback limits: a code rollback leaves the new columns and
  their values in the database (Frappe does not drop columns); they are inert without the code. PR: #224.
- **FR-145 — Draft monthly cards from approved daily logs (#44, #123, FR-022; closure plan WP-K2).** Reason: #44
  asks for automatic card generation from daily entry with no duplicate between the manual and the automatic route,
  and #123 for daily entry feeding the monthly cards; FR-142 records and approves the logs but generated nothing.
  New manual action `card.daily_log_generation.generate_monthly_cards(company, project, month, equipment=None)`
  (`methods=["POST"]`, type hints on every argument; `month` is YYYY-MM or a date of the month) and a **Generate
  monthly cards** button on an approved Card Daily Log (`card_daily_log.js`, for users who can create a Card Monthly
  Card; it shows created, updated, unchanged and submitted cards, days left out and cards not saved). It reads only
  Approved, submitted logs of the company, project and month (optionally one equipment) and creates or updates DRAFT
  Card Monthly Cards, one per equipment, project, month and shift (the card's own duplicate key): a log row's day
  shift hours and its stop data (stop reason, stopped hours, responsible party type, record and name) go to the day
  row of the day shift card, its night shift hours to the night shift card; a shift card is created only when a log
  row has hours for it; a draft card's day covered by an approved log is set from the log on every run (the day's
  notes name the log, the day name is set as the form sets it), every other day row is kept. **The approved log
  wins:** a draft day whose values differed from the log (a manual correction or an earlier log) is replaced and
  listed in `overwritten_days` (card, date, old and new hours, stopped hours and notes; also shown in the dialog). A
  day whose notes name a log that is no longer Approved (cancelled after generation) — counted only when that log is
  of the card's company and project, dated on the day and has a row for the card's equipment; any other text,
  a hand-typed log name included, is never touched or reported — is cleared on a draft card
  (hours, stop data and notes emptied; `cleared_days`) and only reported on a submitted card (`stale_days` of its
  `kept_submitted` entry). Each card is built and saved through the card's own `insert()` /
  `save()` with the user's permissions, so the card's validation runs unchanged (duplicate guard, assignment days,
  unit-component days, stop reasons and billable snapshot, rates, fiscal-year window). A submitted card is never
  changed (reported) and no card is ever submitted. Repeat-safe: a second run changes nothing (no duplicate day or
  card); a log approved later fills its day; the equipment row is locked during its cards (the card's duplicate guard
  reads without a lock), then its cards of the month are read with a locking read (`FOR UPDATE`, the latest
  committed rows) and compared with the request's snapshot: when another run changed them after this request
  started, the equipment is skipped and listed in `conflicts` ("run again"), so two concurrent runs never create a
  card twice. A missing project and another company's project get the same "not found" answer. Left out and reported, never written: a day the equipment is not on the project (yard,
  workshop, storage or another project; `card.transfer.validate_card_days`) and a day it is a component of a unit
  (`component_periods`; the day belongs on the unit's card, as `CardMonthlyCard._refuse_unit_component_days`
  requires). A machine moved during the month gets one card per project (each run names one project). A card that
  fails its own validation is rolled back alone (savepoint) and reported; a permission error stops the run.
  Authorization: the user must be allowed to create a Card Monthly Card of the company and project (probe card:
  DocPerm, Company User Permissions, `has_card_permission`) and to read Card Daily Logs (read through
  `frappe.get_list`, FR-131 company scope); project and equipment must belong to the company. Affected functions:
  new `card/daily_log_generation.py`; `card_daily_log.js` (button); `card/tests/test_bola_matrix.py` (FR-129 row for
  the new endpoint) and `docs/governance/ROLE-ACTION-MATRIX.md` (endpoint table regenerated, one row). Tests:
  `card/tests/test_daily_log_generation.py` (29) and `card/tests/test_daily_log_generation_concurrency.py` (3, two
  real connections; fails without the locking read). PR #221.
  Impact: permissions — none changed (no role, DocPerm or `ignore_permissions`); the action is limited to users who
  can already create monthly cards (Card Manager, Card User, System Manager). Accounting none (draft cards only; no
  GL, no invoice). Data: writes draft Card Monthly Cards only when a user runs the action; nothing runs by itself; no
  patch. API: one new POST endpoint. Rollback limits: code rollback removes the action and the button; the draft
  cards it created stay as ordinary draft cards (edit or delete them as usual).
- **FR-146 — Equipment Transport intake provenance (#52, #43; closure plan WP-N1).** Reason: #52 asks that a
  movement entered from paper, WhatsApp or email keeps its source, received time and original attachment, and that
  the same source never creates two records. New optional Equipment Transport fields (section "Intake source",
  collapsed, all `no_copy`, empty by default): `intake_channel` (Manual / Paper / WhatsApp / Email / Other; set to
  Manual only when another intake field is given), `intake_source_key` (external id, indexed), `intake_received_on`
  (Datetime, not in the future), `intake_evidence` (private Attach) and `intake_evidence_hash` (read only). New
  module `card/intake.py`: `apply_transport_intake` (called at the end of `EquipmentTransport.validate`),
  `check_source_key`, `warn_reused_evidence`, `claim_transport_evidence` (new `EquipmentTransport.on_update`),
  `file_sha256`. Rules: one live (draft or submitted) transport per company and source key, refused with
  `DuplicateIntakeError` after a lock on the company row and a locking read (`frappe.qb ... .for_update()`), so two
  concurrent saves cannot both pass under REPEATABLE READ; a cancelled transport frees its key (the amendment keeps
  it); two companies may share a key. The evidence must be a private JPEG/PNG/WebP/PDF of this transport (or the
  user's own upload, then claimed), checked by `card.attachment_validator`; its SHA-256 is computed on the server from
  the File bytes, and a hash sent by the client is never kept. The same evidence on another live transport of the
  company only warns (owner rule 2026-11-10: new rules warn-only or opt-in). PR #220.
  Impact: permissions none (no role, DocPerm or endpoint added; `card.intake.propose` is WP-N3); accounting none (no
  posting reads these fields); data: six new nullable columns and one index on `tabEquipment Transport`, no patch,
  existing transports keep empty values and are saved, submitted and cancelled exactly as before (no lock is taken
  without a source key); API: the new fields are readable and writable on drafts like any transport field, the hash
  is server-written. Rollback: reverting the code leaves the columns and their values in the database (unused);
  evidence files stay attached to their transports.
- **FR-142 — Card Daily Log: daily equipment hours with manager approval (#44, #123, FR-022; closure plan WP-K1).**
  Reason: #44 and #123 ask for daily entry from paper/WhatsApp and an operator/supervisor → manager approval with no
  self-approval; until now hours were entered only on the monthly card day rows. New submittable DocType **Card
  Daily Log** (header: company (required), project (required), date, site supervisor; rows **Card Daily Log Row**:
  equipment, day shift hours, night shift hours, stop reason, stopped hours, responsible party type, record and
  name (optional, the FR-118 card day-row rule through `CardMonthlyCard._normalise_responsible_party`: an empty
  type takes the stop reason's default, a Company party is the log's company and another company is refused,
  Other keeps a free-text name only), notes) and the per-company master **Card Daily Log
  Settings**: `self_approval_rule` "Warn only (daily log)" (default) / "Refuse (daily log)", and
  `require_supervisor_verification` (Check, default 0). Flow: a Card Operator (own logs only), Card Supervisor or
  Card Manager enters and submits; a Card Manager (or System Manager) then approves or returns it with a reason
  ("Returned for correction") by saving `approval_status` on the submitted log; an approved or returned log is
  final and is corrected by cancel and amend. Opt-in supervisor step: with `require_supervisor_verification` set, a
  submitted log is first "Verified by supervisor" by a Card Supervisor who is not its preparer (`verified_by/on`),
  and only then approved by a manager; the verifier counts as a preparer for the approval; a Card Supervisor may
  also return a Pending log in that mode. Every approval field (`approval_status`, `verified_by/on`,
  `approved_by/on`, `self_approved`, `return_reason`, `returned_by/on`, `submitted_by`, `edited_by`) is written by
  the server only, on every route (form save, REST insert with `docstatus` 1, `frappe.client.set_value`, bulk
  update): a draft and a submit always reset them to Pending, a change after submit is checked in
  `before_update_after_submit`, and a cancel (form, REST PUT with `docstatus` 2, savedocs, bulk) reads the stored
  approval with a row lock in `before_cancel` and keeps the stored approval fields. FR-121 style separation of
  duties: the creator, the submitter and every editor of the log and of every log of its amendment chain are its
  preparers, and so is every supervisor who verified one of them; when one of them approves, the company rule decides — "Warn only" (default, also for a company without
  a settings record) approves with a warning and marks the log `self_approved`, "Refuse" refuses (no role exempt,
  Administrator included). An approved log is cancelled only by an approver. Row rules, the same as the monthly
  card day rows and through the same functions: shift limits only warn (owner 2026-10-14; Card Settings
  `max_day_shift_hours` / `max_night_shift_hours`); a row with hours must be on an assignment of the equipment to
  the project on the log date (`card.transfer.validate_card_days`; equipment without assignment history is not
  checked, as on the card); the equipment status rule of the company (`check_equipment_status`, with the monthly
  card message); a stop reason must be an enabled reason of the log's company (`validate_downtime_fields`); day +
  night + stopped hours ≤ 24; no hours on a future date. One log per equipment, project and date (cancelled logs
  excepted): the equipment rows are locked, then the other logs are read with one locking query (`FOR UPDATE`, the
  latest committed rows), so two concurrent submits cannot both pass. Company isolation: the generic FR-131 hooks
  (already registered for Card Daily Log); every row's equipment must belong to the log's company
  (`check_child_companies`); the project's company must be the log's company; an amendment may only amend a
  cancelled log of the same company that the user can read (Frappe copies the original's attachments), and
  `card.company_scope.COMPANY_SOURCES` gains "Card Daily Log" so the `amended_from` link carries its company. Card
  Daily Log Settings is scoped by the Company User Permissions that apply to Card Daily Log (`applicable_for`
  included): `card.daily_log.settings_permission` / `settings_query_conditions`, and a DocShare of it with
  everyone or with a user outside its company is refused (`deny_cross_company_settings_share`), all registered in
  `card/hooks.py`. No
  monthly card is generated from a log yet (WP-K2). Affected functions: new `card/daily_log.py` (`prepare`,
  `validate_log`, `record_submitter`, `check_transition`, `check_cancel`, `self_approval_rule`,
  `requires_supervisor_verification`, `log_preparers`, `settings_permission`, `settings_query_conditions`), new
  controllers and `card_daily_log.js` (Verify / Approve / Return buttons); `card/company_scope.py`
  `COMPANY_SOURCES`; `card/hooks.py` (two permission entries and one DocShare validate entry for Card Daily Log Settings). Tests: `card/tests/test_daily_log.py`
  (53, including a two-connection concurrency test). `docs/governance/ROLE-ACTION-MATRIX.md` regenerated (three new
  DocType rows). PR #218.
  Impact: permissions — new DocPerms on the new DocTypes only (Card Daily Log: System Manager full; Card Manager
  full except delete; Card Supervisor read/create/write/submit/cancel/amend; Card Operator the same on own logs
  (`if_owner`); Card User read. Card Daily Log Settings: System Manager read/create/write/delete; Card Manager read);
  no existing role or DocPerm changed; no new whitelisted endpoint. Accounting none (CARD writes no GL; a log
  creates no document). Data: three new tables, nothing written to existing records, no patch. API: the new
  DocTypes' REST resources. Rollback limits: code rollback leaves the three tables and their rows (harmless,
  unused); delete the DocTypes to remove them, after K2 only if no monthly card was generated from a log.
- **FR-139 — Transport responsibility posting, per company: Hold (default) or Post (#49, #126, #43; WP-T,
  conflict C-09, owner decision O-14, PR #215).** Reason: #49 and #126 ask for customer transport charging and the
  posting of transport responsibility scenarios, while the owner decision of 2026-10-31 (FR-093, P1-2) holds every
  transport recorded with a responsibility out of the monthly build until the accountant and the tax adviser decide.
  Both now hold: new per-company setting Card Company Settings `transport_responsibility_posting` ("Hold (transport
  responsibility posting)", the default, also for an empty value and for every existing row; or "Post (transport
  responsibility posting)") and `transport_recharge_income_account` (Link Account, used by Post only). **Hold keeps
  the P1-2 filter of `card.gl.posting._supplier_sources` unchanged** (same query, same fields, same order — tested
  against a copy of the v4.7.0 query). **Post** (DRAFT standard ERPNext invoices only, through the existing monthly
  builder; no GL write, no auto-submit): on the transporter's monthly Purchase Invoice a submitted transport the
  company pays is added when the company bears it (line on its explicit cost project, place cost center or overhead
  cost center — never the origin or destination), or when its financial decision is approved: "Bill customer" (line
  on the approved billing project's cost center), "Recover from equipment supplier" by adjustment document (line
  only; the accountant issues the recovery document) or by deduction from monthly dues when the equipment supplier is
  the transporter (the line plus a negative recovery line on the same Purchase Invoice, same account and the
  company's CARD cost center; the transport reserves the net amount). On the customer's monthly Sales Invoice a
  transport whose approved decision is "Bill customer" with "Monthly invoice" adds one positive line of its
  `billing_amount` (never the transporter cost) on the billing project, with the recharge income account; a zero or
  negative amount is refused (ZATCA rule of 2026-10-15: no negative Sales Invoice line). VAT is never inferred: every
  line carries the company's CARD item tax template (FR-127 `standard_vat_rate`), as all CARD lines do. Still held in
  Post (listed as preview warnings): a pending or returned decision, "Company absorbs" (no cost project is recorded
  for the absorbed cost), a deduction from another supplier than the transporter (one transport is one supplier-side
  source), a "Separate invoice" on the customer side (the transporter line still posts), "needs review" and every
  move the company does not pay. A billing project of another company is refused. The duplicate guard is the FR-090
  one per side (GL Posting Source membership, then the invoice link on submit); the built signature and snapshot
  apply to the new lines. Transports recorded before P1-2 keep their P1-0 rule in both modes.
  Review fixes (independent accounting review of PR #215): cancelling the Purchase Invoice of a transport whose
  customer Sales Invoice is still submitted keeps it `posted` (Equipment Transport has no `sales_invoice` field, so
  `card.gl.events._other_side_still_posted` now reads the other side from its submitted GL Posting Log; other
  sources unchanged); a recovery above the transport cost is refused; the recovery deduction and the customer
  lines are split per machine in the proportions of the transport's equipment shares — only over machines with
  a positive share, the rounding remainder on the largest share, a negative part refused, so no negative Sales
  Invoice line and no part for a machine without cost; the recharge income account must be an Income account; a cancelled billing project is refused.
  Known limits (owner questions): transports held in Post ("Company absorbs", deduction from another supplier,
  "Separate invoice") have no manual-link path yet — "link supplier invoice" still refuses every P1-2 transport, so
  the accountant enters those invoices without a CARD link; the Transport Accounting Review report keeps its P1-2
  wording under Post (its status texts still say that posting waits, e.g. "Company cost recorded — Purchase
  Invoice posting waits for the accountant", "Customer billing recorded — invoicing waits for the accountant and the
  tax adviser" and "Recovery recorded — not posted until the accountant decides"); a customer-side Net Total discount (taxable card
  deductions) is apportioned by ERPNext over every line of the Sales Invoice, the transport recharge lines included
  (same VAT base; the per-line split of the discount is ERPNext's).
  Affected functions: `card.gl.posting._supplier_sources`, `_plan_monthly_posting`, `month_parties`,
  `transport_line_cost_center` (its place check moved to `_place_cost_center`, same behaviour), new
  `responsibility_line_allocation`, `_responsibility_transports`, `_customer_transports`,
  `_customer_transport_lines`, `_split_by_shares`; `card.gl.events._other_side_still_posted`; `card.gl.preflight`
  `posts_transport_responsibility`, `require_transport_recharge_account`; `card.transport_costs`
  `supplier_posting_kind`, `customer_billing_eligible`.
  Impact: permissions none (no role, DocPerm or `ignore_permissions` added; the new fields are permlevel 1 like the
  rest of the company row); accounting none under Hold; under Post more draft invoice lines, posted only after an
  accountant submits them; data: two new columns, empty on existing rows (= Hold), no patch; API: no new or changed
  endpoint (`post_month`, `rebuild_month`, `preview_month`, `posting_month_parties` keep their signatures). Not
  changed: the Transport Accounting Review report text and "link supplier invoice", which still refuses P1-2
  transports. Rollback: revert the commit; the two columns stay in the database and can be dropped only by a
  separate approved task. Drafts built under Post are ordinary CARD drafts and can be deleted (their sources are
  freed); submitted ones are reversed by cancelling the invoice (Sales Invoice: a credit note when ZATCA applies).
  After a revert, a transport already linked to a submitted Purchase Invoice stays linked.
- **FR-140 — Equipment Meter Reading: engine-hour readings per equipment (#31 D6; closure plan WP-H2).** Reason:
  #31 separates engine hours (meter) from billable hours, and O-11 D6 sets weekly meter readings by the site
  supervisor; no record of meter readings existed. New submittable DocType **Equipment Meter Reading** (naming
  `EMR-.#####`, track changes): `equipment` (Card Equipment), `company` (mandatory, read only, fetched from the
  equipment and always replaced by the equipment's company on the server), `reading_datetime`, `engine_hours`,
  `source` (Weekly reading, default / Handover reading / Service reading / Other reading), `is_meter_reset` with a
  mandatory `reset_reason`, read-only `previous_reading` / `previous_engine_hours`, a private `attachment` and
  `notes`. Rules (server, every entry point): engine hours are never negative; compared with the submitted readings
  of the same equipment just before and just after its date and time, a lower reading is refused unless it is a
  meter reset with a reason (a reset is accepted only for a lower reading), a backdated reading may not exceed the
  next one unless that one is a reset (and must stay above a later reset, so that reset stays lower), and two
  submitted readings never share a date and time; drafts and cancelled readings do not count; the check runs again
  on submit under a row lock on the Card Equipment record, so two parallel submits cannot both pass. A cancel takes
  the same lock and is refused when it would leave the next submitted reading out of sequence (lower than the new
  previous reading without a reset, or a reset without a higher previous reading). An amendment must amend a cancelled reading of the same company that the user
  may read (Frappe copies the attachments of `amended_from`). The attachment must be a private JPEG, PNG, WebP or PDF
  of this record or the user's own upload, which the reading then claims (`card.attachment_validator`). Affected
  functions: new `equipment_meter_reading.py` (`neighbour_readings`, `EquipmentMeterReading.validate`,
  `before_submit`, `before_cancel`, `on_update`). Tests: `card/tests/test_meter_reading.py`; `card/tests/test_company_scope.py`: the
  planned-DocType guard accepts Frappe's own `amended_from` self-link of a submittable DocType (any other self-link
  is still refused). `docs/governance/ROLE-ACTION-MATRIX.md`: new DocType row. PR #217.
  - Permissions: Card Manager (all), Card Supervisor (create, write, submit, cancel, amend), Card User (read, print,
    report); no DocPerm for any other role (Administrator only, as for every DocType). Company isolation through the
    generic company scope (FR-131, already registered for this DocType): a company-restricted user can neither read,
    list, create, move nor amend a reading of another company.
  - Accounting: none (no posting, no GL; CARD writes no GL). Data: one new table; nothing existing changes; the
    reading feeds nothing yet (monthly card, billable hours, diesel figures unchanged; WP-H1/H3 will read it).
  - API: the standard REST resource of the new DocType; no new whitelisted method.
  - Rollback limits: code rollback leaves the `tabEquipment Meter Reading` table and its rows (harmless); readings
    entered meanwhile stay in the database and become visible again on a later re-deploy.
  - Known limits: `previous_reading` / `previous_engine_hours` are a snapshot taken at save/submit; a reading added
    earlier or cancelled later does not update them. WP-H1/H3 must work out the sequence (and engine hours per
    period) from the submitted readings themselves, never from these fields. Engine hours only (no km meters; backlog).
    Parallel submits are proven by a lock and locking-read unit test and the reviewer's two-connection probe; a
    two-connection race test in the suite is backlog.
- **FR-141 — Dated rate agreements, built opt-in and not wired (#41; closure plan WP-M1, conflict C-16, owner
  decision O-08 default).** Reason: #41 needs effective agreements per equipment, party and project, and "no automatic
  billing when several agreements match"; FR-023 (dated agreements) was postponed by the owner on 2026-10-19, so the
  model is added unused and changes nothing until the opt-in wiring (WP-M2..M4) is merged and enabled per company.
  New submittable DocType Card Rate Agreement (company; an equipment or an equipment type; supplier and/or customer;
  optional project and work zone; valid from / valid to, empty end = open-ended; rates per hour, day, month and
  quantity unit in the company currency) and child table Card Agreement Responsibility (cost category Rental /
  Diesel / Transport / Maintenance, paid by Company / Customer / Supplier / Other party, share %, optional single
  equipment; shares total 100% per category). New `card/agreements.py`: `resolve(company, equipment, party, date,
  project=None, zone=None)` returns None when nothing matches, the agreement when one does, and raises
  `AmbiguousAgreementError` when several do (CARD never chooses); every filter runs in SQL (`valid_from` and
  `valid_to` indexed); the party is required; `project=None` / `zone=None` match only agreements without a project /
  zone; the zone is compared stripped and case-folded (`normalise_zone`); a zero rate means no rate for that basis.
  `validate_agreement`, `check_overlap` (same key and overlapping dates refused; at submit the company row is locked
  and the clashing agreements are read with a locking read, so the second of two concurrent submits sees the
  first); an agreement for one equipment takes that equipment's type; company checks on equipment, project,
  amendment and child rows (`card.company_scope.check_child_companies`); a responsibility row may name an equipment
  only on a type-level agreement. A changed rate is a new agreement (no field is allow-on-submit). Nothing calls
  `resolve()` yet. `test_company_scope` guard skips Frappe's own `amended_from` self-link; ROLE-ACTION-MATRIX DocType
  table regenerated. Tests: `card/tests/test_agreements_resolve.py`, `card/tests/test_agreements_concurrency.py`
  (two committed concurrent submits). PR #216.
  Impact: permissions: new DocType only (System Manager full; Card Manager create, write, submit, cancel, amend;
  Accounts Manager and Card User read; no existing role or DocPerm changed), records isolated by company through the
  FR-131 hooks; accounting none (CARD writes no GL; posting does not read agreements); data: two new tables (indexes
  on `valid_from`, `valid_to`), no patch,
  existing records untouched; API: standard REST of the new DocType, no whitelisted method. Rollback limits: code
  rollback leaves the two tables and any agreements entered (unused by older code, harmless).
- **FR-138 — Day billing basis per equipment: "Prorated by hours" (default) or "Full day" (#123, #44; WP-AB,
  conflict C-05, owner decision O-06 default).** Reason: FR-024 left the per-day ("باليوم") method open between the
  current hours-prorated amount and full-day billing (see "Planned" below); O-06 keeps prorated as the default and
  allows full-day billing per equipment where the contract says so. Card Equipment gets `day_billing_basis` (Select,
  "Prorated by hours" / "Full day", default "Prorated by hours", permlevel 1, a commercial field: a change needs a
  commercial change reason). Card Monthly Card gets `day_billing_basis` (read-only Select, same options, mirrored live
  from the equipment like the rates) and `day_billing_basis_used` (read-only Select, same options, no copy,
  snapshotted on submit); both are Selects so their values are translated. Rule: a side whose rate
  basis is "باليوم" under "Full day" is billed `billed days x rate`, where billed days = operating days + days billed
  only by billable stopped hours of that side (FR-134); the hours of a day no longer change its amount. Every other
  case (default basis, an empty value on equipment saved before FR-138, hourly or monthly rates) keeps
  `billed hours x hourly rate` exactly as before. On a sub-rental card each side applies the basis to its own rate
  basis and billed days. Submitted cards are never repriced (no recompute after submit; the snapshot records the
  basis used); a draft follows the equipment on its next save; an amended card is priced and snapshotted with the
  equipment's basis at its own submit. The Equipment Supplier Statement and the Equipment Customer Statement show a "Day
  billing basis" column (per-day cards only: the snapshot of a submitted card, the current basis of a draft).
  On the customer statement a "Full day" card's hourly rate is its customer amount over its billed hours
  (operating + customer-side billable stopped hours), as the supplier statement already shows it, instead of the
  nominal `customer_rate_used`; prorated cards keep the snapshot rate. The draft form preview
  (`card_monthly_card.js`) mirrors `bills_full_days` for the supplier amount. Affected functions:
  `card/card_value.py` (new `DAY_BASIS_PRORATED`, `DAY_BASIS_FULL_DAY`, `day_billing_basis`, `bills_full_days`);
  `CardMonthlyCard.before_validate` (amount and customer amount), `_snapshot_settings_used`;
  `card_equipment.py` `COMMERCIAL_FIELDS`; `equipment_supplier_statement.execute`;
  `equipment_customer_statement.execute`; `card_monthly_card.js` `card_load_hourly`, `card_calc`; patch
  `card.patches.v4_8_0.default_day_billing_basis` (fills the default on equipment with an empty value, idempotent,
  no modified change). Tests: `card/tests/test_day_billing_basis.py`. PR #214.
  Impact: permissions none (the equipment field is permlevel 1 like the rates; the card fields are level 0 and
  carry no amount; no role or DocPerm change); accounting none by default (amounts unchanged unless an equipment is
  set to "Full day"; postings take the card amounts as before; CARD writes no GL); data: one new column on
  `tabCard Equipment` (filled with the default by the patch), two new nullable columns on `tabCard Monthly Card`;
  cards submitted before FR-138 keep an empty `day_billing_basis_used`, read as "Prorated by hours" (they were
  priced so); API: the new fields appear in the REST documents. Known limits (O-06 decision text): one basis
  per equipment applies to both sides of a sub-rental card (a contract with a full-day supplier and a prorated
  customer, or the reverse, needs a later per-side option); a day-shift and a night-shift card of the same
  machine and day are each billed a full day under "Full day" (each shift card stands alone, as before); hours
  over `daily_hours` earn nothing extra under "Full day" and there is no overtime (FR-008 / WP-L1, O-13);
  `hourly_rate_used` / `customer_rate_used` keep the nominal rate / daily hours on a "Full day" card (the
  statements show the effective rate); the form preview treats every billable stop reason as Both until saved
  (FR-134 limit). Rollback limits: code rollback
  leaves the columns and their values (harmless); a card priced "Full day" keeps its stored amounts and would be
  repriced prorated on its next draft save only.
- **FR-132 — Fill price snapshot: currency, unit and valid-from on each diesel fill (#46, supports #124; WP-X,
  conflict C-18).** Reason: #46 asks for the applied price *and* its currency/unit snapshot on each fill; until now a
  fill stored only `unit_price`, `price_source` and `company_price`. New read-only, no-copy fields on Project Diesel
  Fill: `price_currency` (Link Currency), `price_uom` (Link UOM) and `price_valid_from` (Date). They describe
  `company_price` and are set where `diesel_price()` resolves it: from the Diesel price schedule row (its currency,
  else the company currency; its unit; its valid from), or for the company's `diesel_unit_price` (no dated row) the
  company currency with no unit and no date. An empty unit means per litre (the price label); no unit conversion and
  no currency conversion. Wherever the fill keeps its earlier company price (an unchanged price exception, a saved
  Company Price draft) it keeps the earlier snapshot too; submitted and cancelled fills never change; an amendment
  resolves its own. Card Diesel Price gets `fuel_type` (Select, one option "Diesel", default "Diesel"); it is
  informative only: the price lookup and the one-price-per-company-and-date rule are unchanged. Affected functions:
  `project_diesel_fill.py` new `diesel_price_details`, `_scheduled_price_row`, `ProjectDieselFill._set_price_snapshot`;
  `diesel_price` and `scheduled_diesel_price` now read through them (same values); `_apply_price`. Tests:
  `card/tests/test_fill_price_snapshot.py`. PR #209.
  Impact: permissions none (fields follow the fill's DocPerms, permlevel 0, as `unit_price`); accounting none (the
  price, the amount and the posting are unchanged; CARD writes no GL); data: three new nullable columns on
  `tabProject Diesel Fill`, fills saved before this change keep an empty snapshot (no backfill); one new column on
  `tabCard Diesel Price` whose database default fills "Diesel" into existing rows on migrate (no patch); API: the
  new fields appear in the fill's REST document; `get_diesel_price_context` unchanged. Rollback limits: code rollback
  leaves the extra columns and their values in the database (harmless; Frappe ignores columns not in the DocType);
  nothing else to undo.
- **FR-131: generic company scope for the planned CARD DocTypes** (closure plan WP-HK; enabler for #31, #35, #41,
  #44, #49, #52). Reason: the close-all packages add nine DocTypes, and each needs the company isolation of the
  existing CARD hooks; registering it once keeps later packages out of `card/hooks.py`. New `card/company_scope.py`:
  `has_company_permission` (record check: the company sent and stored, plus the company of each new or changed
  top-level Link to Card Equipment, Project, Card Monthly Card or Warehouse; for a DocType without a `company` field
  also the stored link; a new record of a restricted user that has no company yet is refused; CARD-module DocTypes
  only), `company_query_conditions` (list twin), `deny_cross_company_share` (DocShare validate) and the package
  helper `check_child_companies` (companies on child-table rows are each package's own responsibility).
  `card/hooks.py` registers them for Equipment Meter Reading, Card Daily Log, Card Rate Agreement, Card Period Run,
  Card Approval Delegation, Diesel Dispense, Tank Dip Reading, Equipment Operating Group and Card Intake Record; the
  DocShare validate hook becomes a list (the diesel fill check is kept first). PR #208 (branch `feat/company-scope-hooks`).
  - Permissions: deny-only; no role, DocPerm or User Permission change. Users without a company restriction and
    every existing DocType are not affected (their own hooks are unchanged). Hooks of DocTypes that do not exist yet
    are inert.
  - Accounting, data, API: none (no field, patch, endpoint or GL change).
  - Rollback limits: none; reverting the commit removes the hooks. A planned DocType merged after this change loses
    its company isolation if this change is reverted.
- **Card Reviewer role** (FR-137, #35 Q2, PR #207). Reason: the governance workflow (#35 G1) needs a reviewer
  role separate from the approver. `card/install.py`: `CARD_REVIEWER_ROLE` added to `CARD_ROLES`, so
  `ensure_card_roles()` (before_install and every roles patch) creates it with Desk access; new idempotent patch
  `card.patches.v4_8_0.ensure_card_reviewer_role` (new package `card/patches/v4_8_0`) creates it on existing sites.
  Impact: permissions none (no DocPerm names the role and no user is given it; later governance packages wire it and
  the owner assigns it); accounting none; data one Role record; API none. Default behaviour unchanged.
  Tests: `card/tests/test_card_reviewer_role.py`. Rollback: reverting the code leaves the unused Role record; it can
  be disabled or deleted by hand while no user holds it.
- **Main store, tool custody store and repeated-request window per company (FR-135, #50, #126, PR #211).** Reason:
  the materials warehouses and the repeat window were site-wide only (#50 "no hardcoded … per company"). Card
  Company Settings gets a Materials section with `store_warehouse`, `custody_warehouse` and `repeat_request_days`
  (all optional, empty by default). Readers (`card.settings.store_warehouse`, `custody_warehouse`,
  `repeat_request_days`) use the company value and fall back to the Card Settings value when it is empty (no row,
  no warehouse, 0 days), so the default is unchanged. Affected functions: `card.materials.repeat_days`,
  `last_asked_on` (company of the machine), `pull_requests`, `approve_review` (company of the review);
  `EmployeeToolCustody.validate`, `_check_company`, `_make_stock_entry` (company of the employee);
  `card.tool_custody.context` (new `default_stores` per permitted company; `default_store` unchanged), `move`
  (the store of the worker's company, set after the create check) and the new read-only
  `card.tool_custody.employee_company` (GET, screen role, employee in the `employee_query` scope): when the
  Employee changes, the Tool Custody dialog sets that company's store and searches only its stores.
  On Card Settings save (`validate_company_warehouses`, one call added in `CardSettings.validate`) a company
  warehouse must be an enabled, non-group warehouse of its row's company, and a company's custody store in force
  cannot change while any of its tools is held in custody. At read time a foreign-company warehouse is refused
  with a message that names neither the other company nor its warehouse (the screen does not offer it). Labels:
  "VAT 15% item tax template" → "VAT item tax template (company rate)"; its description, the Addition/Deduction
  Types description and the Card Adjustment Type `taxable` description no longer name 15% (FR-127 backlog LOW-3;
  the rate comes from the company's tax templates). Impact: permissions none (new child fields at permlevel 1 like the
  rest of the row, no role or DocPerm change); accounting none (CARD writes no GL; Stock Entries use the chosen
  warehouses); data: three new nullable columns, no patch, no existing value changed; API: `context` returns one
  more key, one new GET endpoint (in the role and action matrix). Rollback limits: reverting the code ignores the columns (the site values apply again); change a
  company's custody store only when no tool of that company is held in custody, or a Return/Loss reads stock from
  the new store.
- **Downtime governance** (FR-134, #45, PR #212, conflict C-07, owner decision O-03 default). Reason: #45 allows a downtime
  charge only as an explicit, approved manual addition with reason, party, agreement reference and audit trail, but a
  billable stop reason (FR-118) billed every stopped hour on both sides with no recorded approval.
  - Card Stop Reason: `billable_side` (Both / Supplier / Customer, default Both) and `billable_approval_reason`
    (required when billing is switched on or its side changes; switching an older billable reason off or editing it
    needs none; `track_changes` stays on). `billable` stays off by default.
  - Card Monthly Card (`before_validate`, `_resolve_stop_reasons`): a billable reason bills its stopped hours on its
    side only; on a card that does not bill that side the day row's `reason_billable` is 0. New read-only
    `supplier_billable_stopped_hours` and `customer_billable_stopped_hours` store the hours per side;
    `billable_stopped_hours` is kept unchanged for compatibility. A sub-rental card with a one-sided reason gets a
    review warning.
  - Equipment Supplier Statement, Equipment Customer Statement, Equipment Suppliers Summary and Equipment Customers
    Summary read the stopped hours of their own side (`card_stop_reason.side_stopped_hours`), also in the hourly
    rate (amount over operating + stopped hours); a card saved before FR-134 falls back to `billable_stopped_hours`.
  - Card Adjustment Type: flag `is_downtime_charge` (default off). Card Monthly Card Adjustment: `stop_reason`,
    `responsible_party_type`, `responsible_party`, `responsible_party_name`, `agreement_reference`; a row of a
    downtime-charge type must name an enabled stop reason of the card's company, the responsible party and the
    agreement reference (`card.adjustments.validate_downtime_fields`). A stop reason of another company is refused on
    any row. A downtime charge whose reason is also billed on the same side through the card's days is flagged for
    review (not blocked).
  - Card Monthly Card Adjustment (`validate`): a row saved or inserted on its own (REST PUT/POST on the row) may not
    change the amount, type, side or a downtime field; the change must go through the card's save, so the card's
    rules run and its Version history shows it (as #59 for unit components). A description-only edit still works.
  - Patch `v4_8_0.stop_reason_billable_side`: sets Both on existing reasons without a side (idempotent).
  - Patch `v4_8_0.backfill_side_stopped_hours`: on cards with billable stopped hours and no per-side figure, sets both
    sides to `billable_stopped_hours` (every reason billed both sides before FR-134); amounts, day rows and the
    modified time are unchanged, so no card is repriced (idempotent).
  - `docs/governance/DOWNTIME-MINIMUM-GUARANTEE.md`: the minimum-guarantee assessment #45 asks for.
  - PR #212.
  - Impact: permissions none (no role or DocPerm changed); accounting none by default (no reason is billable, no type
    is flagged; a downtime charge is an ordinary typed addition with the type's account and tax); data: new columns,
    existing reasons get side Both, the per-side stopped hours of existing cards are filled from the total, no amount or
    day row is written; API: new optional fields on the adjustment rows and two read-only card fields; a reason
    switched to billable through the API without an approval reason is refused; a direct REST write of a guarded
    adjustment-row field is refused.
  - Rollback limits: the new columns stay after a code rollback; a one-sided reason bills both sides again after a
    rollback; the statements then read `billable_stopped_hours` again.
- **FR-020 `min_hours` retired** (FR-134, #45, PR #212). Reason: no code reads it and CARD implements no minimum guarantee
  (O-03; see `DOWNTIME-MINIMUM-GUARANTEE.md`). Card Equipment `min_hours` is hidden, read only and labelled
  "Deprecated – not used" (Arabic «مُهمَل – غير مستخدم» in `ar.po`; the same msgid of the FR-124 settings now reads
  «مُهمَل» instead of «متوقف», which also means "stopped"); the column and stored values are kept. Impact: none on permissions,
  accounting, data or the API. Rollback: restore the label.
- **#54 acceptance suite: GL neutrality, two companies with two currencies, month end under a site time zone,
  POST-only writers** (FR-136, #54, #53, #40; branch `feat/acceptance-suite`, PR #210).
  Reason: the #54 acceptance tests and the test-matrix rows 1, 2, 4, 14 and 15 of
  `docs/architecture/07-international-test-matrix.md` were missing (risks R-16, R-26). New tests only:
  `card/tests/test_gl_neutrality.py` (static scan: no production module writes GL Entry, Payment Ledger Entry, Stock
  Ledger Entry or Account Closing Balance rows by document, `frappe.db`, raw SQL or query builder, or calls an ERPNext
  ledger writer; submit and cancel of monthly card, diesel fill and transport, and the draft monthly posting, add no
  ledger row; the Purchase Invoice submit adds only its own balanced rows; a second active posting log of the same
  party-month is refused by the unique `posting_key` in the database), `test_two_currency_posting.py` (a real second
  company in another currency, one supplier for both: each posting takes only its company's sources, is in its
  company currency at rate 1 against its own payable, expense accounts, cost centers and project, and posts ledger rows
  of its company and currency only), `test_month_end_timezone.py` (one UTC instant that is already 1 October in UTC+3 and
  UTC+14 and still 30 September in UTC-7 and UTC-10: site-local today, the future-day check of a card, the number cards'
  "last month", month ends 28/29/30/31, posting dated the month end after local midnight, period lock by date),
  `test_writer_methods_post.py` (every `@frappe.whitelist` names `methods=`; every writer of the FR-129 matrix allows
  POST only and Frappe refuses its GET; every GET endpoint is read-only in the matrix and has no direct write call).
  Known limit: the writer test sees only write calls made directly in an endpoint's body; a write reached through a
  helper is caught only by the FR-129 run-time no-write test. Impact: tests only; no change to permissions,
  accounting, data or the API. Rollback: revert the commit.
- **Posting Source Integrity report** (FR-136, PR #210, risk R-25, #54). Reason: a source's invoice link and `posted` flag are
  written with `db.set_value` on invoice submit, so a direct database edit, an import or an older version can split a
  source from its GL Posting Log without a trace. New read-only Script Report (System Manager, Accounts Manager; on the
  CARD Reports sidebar): for one company the user may see and a period, every monthly card, diesel fill and transport
  that a posting touched, with the check result: invoice link without a submitted log, link to another invoice than the
  log's, submitted log without the link, more than one submitted posting of a side, linked invoice missing or not
  submitted, `posted` flag out of step, cancelled source still posted; and log rows whose source no longer exists. It
  changes, links, posts and repairs nothing. Affected: new `card/card/report/posting_source_integrity/*`,
  `card/card/sidebar/card_reports/card_reports.json`. Impact: a new report for two existing roles; no DocPerm or role
  change; no accounting, data or API change. Rollback: revert the commit; the Report record stays on a migrated site until it is
  deleted by hand (it only reads).
- **FR-151 — Diesel Variance Anomaly report (#31; closure plan WP-H3).** Reason: #31 asks for a variance and anomaly
  report per equipment and period with thresholds per company, a basis and a nature on every consumption figure, and
  "variance ≠ loss". New read-only Script Report **Diesel Variance Anomaly** (sidebar label "Diesel Variance &
  Anomaly"; the record name has no "&" because Frappe derives the module path from it) in
  `card/card/report/diesel_variance_anomaly/*`, on the CARD Reports sidebar after Equipment Diesel Analysis. One row
  per equipment and calendar month of ONE company: expected litres = Σ day hours × the FR-144 rate valid on that day,
  with the FR-144 order (owner decision 2026-11-11): equipment dated row → static per-hour (`expected_consumption`
  when set, 0 = not set) → daily standard (`daily_diesel_consumption / daily_hours`) → type row of the equipment's
  company → type row with no company → None. The static per-hour decides over the daily figure when both are set.
  `RateBook` resolves it in memory from batched reads; a parity test against `card.consumption.consumption_rate_details`
  skips conditionally until #239 lands and that helper's order matches FR-144, with a direct unit test
  (`test_rate_book_pins_fr144_order`) pinning the order in the meantime. Hours from submitted Equipment Meter
  Readings (FR-140) when they cover the whole month ("Engine hours", "Recorded" when readings fall on the month
  limits, otherwise prorated by time and "Estimated"; a meter reset or a gap falls back), else the day rows of
  submitted monthly cards ("Billable-hours proxy", hours nature "Estimated", and expected nature "Estimated");
  with a project filter always the proxy (engine hours belong to the equipment). The engine basis is only used
  when the running user may read Equipment Meter Reading (checked at the session user, no elevated read); a user
  without that permission falls back to the proxy with a data note (MEDIUM-1, 2026-11-11). Filled litres = the
  company's submitted direct fills (`card_equipment` set; the "recorded" part of `card.diesel`, same rule);
  project-tank fills are NOT split across equipment (owner decision 2026-11-10 on #31, #118 rule 7) and are shown
  once as a project-level summary figure. Variance = filled − expected (litres, %, cost at the month's average
  direct-fill price), labelled "not a loss"; the report makes no loss claim (loss only from tank dips, WP-I).
  Amounts are at the fills' recorded price (VAT basis as entered on the fill row); the report never infers VAT.
  A day with hours and no rate leaves the expected side empty with a data note (never a crash or an invented
  rate). Anomaly flags (variance above threshold, fill without hours, hours without fill) only from the company's
  row in the new Card Settings table `diesel_variance_thresholds` (child DocType **Card Diesel Variance Threshold**:
  company, variance %, minimum litres, two checks; every field at permlevel 2 like the table: System Manager writes,
  Accounts Manager and Card Manager read; last on the Diesel Settings tab, no field help, `test_settings_layout`
  updated); no row = no flags (default). The table is a FR-133 scoped table (`SCOPED_TABLES`, `COMPANY_TABLES`,
  `SCOPED_CHILD_DOCTYPES`, `permission_query_conditions` in `card/hooks.py` — every scoped child DocType carries
  a hook row, asserted by `test_scoped_child_doctypes_registered_in_hooks`): a company-restricted user reads and
  changes his companies' rows only; one row per company, no negative threshold
  (`CardSettings._validate_diesel_variance_thresholds`). Access: the roles of Equipment Diesel Analysis (System
  Manager, Card Manager, Card User, Accounts Manager; Card Operator, Card Supervisor and CARD Mobile have none);
  `resolve_company` over Card Monthly Card, Project Diesel Fill and Equipment Meter Reading; rate and derived
  columns (rate, source, expected, variance, variance flag) removed for a user without level-1 read on Card
  Equipment, amount columns for a user without read on the fill amount's level. Data notes about rates ("No
  consumption rate on some operating days…", "The consumption rate changes between two meter readings…") are
  dropped from every row when rate columns are stripped (LOW-1, 2026-11-11). Fixed number of queries whatever the
  number of rows (tested); a period is at most 366 days. Tests: `card/tests/test_diesel_variance.py` (23). PR #233.
  Impact: a new report and a new optional settings table; no DocPerm or role change; no accounting, posting or
  stored-data change; no whitelisted endpoint. Rollback: revert the commit; the Report and DocType records stay on
  a migrated site until deleted by hand, threshold rows stay in the database and are read by nothing.

### Changed
- **Frappe version range declared in packaging (FR-165, Marketplace readiness; no runtime change).** `pyproject.toml` gains `[tool.bench.frappe-dependencies] frappe = ">=16.55.2,<17.0.0"`. `required_apps` (`erpnext` only) was checked against the code: no module imports `hrms`. Reason: the Frappe Marketplace needs a declared supported Frappe range (owner request 2026-11-13). The lower bound is the lowest Frappe version with recorded evidence for the current code: 16.55.2. Evidence: the Production platform runs frappe 16.55.2 (installed-applications record and running image, checked 2026-11-13), and the upgrade-rehearsal CI job runs this code on frappe 16.55.2. The unit-test job installs the moving `version-16` branch, so it proves no older 16.x. Support below 16.55.2 needs a pinned CI run on that version first. Affected: packaging metadata only; no function, DocType, permission, data, accounting or API change. Impact: permissions none; accounting none; data none; API none. Rollback: revert the commit. Logo for listing use: 512×512 PNG and SVG exported from the existing `card-logo.svg` (same design, no text, transparent background) at `card/public/images/card-logo-512.png` and `card-logo-512.svg`; README uses the PNG. PR: #256 (`chore/step0-release-readiness`).
- **Reports label money with the company currency** (FR-136, PR #210, #53, owner default O-17: company currency only,
  labelled, no conversion). Reason: a Currency column without a currency shows the site's default symbol
  (`frappe.meta.get_field_currency`), so a second company in another currency saw its amounts with the wrong symbol. New
  `card/report_currency.py`: the decorator `company_currency_report` on the `execute` of the 15 single-company CARD
  reports with money (Card Settlement Status, Diesel Invoice Reconciliation, Equipment Customer Statement, Equipment
  Customers Summary, Equipment Diesel Consumption, Equipment Expenses Without Equipment, Equipment Maintenance Cost,
  Equipment Partial Margin, Equipment Supplier Statement, Equipment Suppliers Summary, Operating Cost by Project,
  Transport Accounting Review, Transport Cost by Project, Unbilled Card Work, Posting Source Integrity) resolves the
  company the report ran for with the report's own doctypes and sets each Currency column without `options` to the row
  field `currency`, each dict row's `currency` and each Currency summary tile's `currency` to that company's default
  currency; Equipment Consumption, which spans the permitted companies, adds each row's company and its currency.
  Values, column order and labels are unchanged; nothing is converted. Impact: display only for a one-currency site
  (the symbol is the same); no permission, accounting, data or API change; report rows carry one more key
  (`currency`; Equipment Consumption also `company`). Known limits: a report total row keeps the site default
  symbol; server-side formatting (export, print) of Equipment Consumption formats every row with one currency; card
  and fill form fields are unchanged. Rollback: revert the commit.

### Security
- **FR-153 (SEC-2) — a stored child row can no longer be moved to another CARD document.** Reason: Frappe stores an
  existing child row with `UPDATE ... WHERE name=%s` and writes the row's `parent`, `parenttype` and `parentfield`
  from the document being saved, without comparing them with the stored row (`frappe/model/document.py`
  `update_child_table` / `db_update`, unchanged in Frappe 16.55.2). A save that carried the name of a row of another
  document therefore moved that row; the other document was not saved, so none of its checks (approval, update after
  submit, company scope) ran, and it could stay submitted or approved without the row. Reproduced on a sandbox site
  on Card Daily Log (rows of a submitted, an approved, another company's and the user's own other log), Card Monthly
  Card (days and adjustments of a submitted card, also by an update after submit that swaps one row for another)
  and Card Settings, and through a child row saved on its own (REST `/api/resource/<child>`,
  `frappe.client.bulk_update` of the child). Fix: new `card/child_integrity.py`. `check_rows` (parent `validate`,
  `before_update_after_submit`, `before_cancel`) refuses a row that is not new and whose stored parent, parent type
  or parent field differs from the document (one query per table field); `check_row` (the same events on the child
  DocType, which Frappe runs only when a row is saved on its own) refuses a change of the row's stored parent, parent
  type or parent field. New rows, amendments, `frappe.copy_doc`, and adding, removing and reordering rows are not
  affected. The DocTypes are read from CARD's own DocType JSON files (`card_doctypes`) and appended last to
  `doc_events` in `card/hooks.py` (no `"*"`, no ERPNext or Frappe DocType; existing handlers keep their order), so a
  new CARD DocType with a table is covered. Error `ForeignChildRowError` (translated). Detection of rows moved before
  this fix: read-only queries in `docs/governance/CHILD-ROW-REASSIGNMENT-CHECK.md` (SELECT only; not a patch).
  Tests: `card/tests/test_child_row_integrity.py` (every CARD DocType from meta; REST PUT v1/v2,
  `frappe.client.save`, `set_value`, `bulk_update`, savedocs, Desk bulk update, child routes, cancel, update after
  submit; legitimate flows; mutation-tested). Impact: permissions none (no role or DocPerm change); accounting none
  (no GL); data none (no patch, no stored value changes; only a save that carries another document's row is refused);
  API: such a request now fails with a validation error. Rollback: revert the commit;
  nothing to undo on any site. PR #238.
- **FR-142 / FR-140 — a cancel can no longer rewrite a Card Daily Log or an Equipment Meter Reading.** Reason: Frappe
  skips `validate` and `validate_update_after_submit` on a cancel and stores the fields and child rows the request
  sends (`frappe/model/document.py`); reproduced on a sandbox site: a REST PUT `{"docstatus": 2, ...}`, a savedocs
  Cancel with a modified document and a bulk update with `docstatus` 2 and data each stored changed hours rows, log
  date and notes on a cancelled daily log, and a REST PUT changed the engine hours, the reading time and the notes
  of a cancelled meter reading. Fix: both cancels now run the generic FR-123 guard of `card/cancel_reason.py`
  (`_refuse_changes`, `CancelChangesDocumentError`, already used by the monthly card): a cancel that changes any
  stored field or row is refused and the document stays submitted. The daily log first restores its server-written
  approval fields, preparers and editors from the database (FR-142 behaviour, unchanged) and then refuses any other
  change. No cancel reason is required on these DocTypes (unchanged). Affected functions: `card.daily_log.check_cancel`,
  `EquipmentMeterReading.before_cancel`. Tests: `test_daily_log.py` (REST PUT with rows, date, notes; savedocs with a
  row and the notes; bulk update with data; plain cancels still work), `test_meter_reading.py` (REST PUT, savedocs,
  bulk; plain cancel). PR #226.
  Also: Frappe checks `amended_from` on insert only, so a save (`frappe.client.save`, `frappe.client.set_value`)
  could clear or change it on a draft; reproduced on a Card Daily Log, where a cleared link dropped the earlier
  versions' preparers and let a manager who edited an earlier version approve the amendment under Refuse. A save of
  an existing Card Daily Log or Equipment Meter Reading now keeps the stored `amended_from`
  (`card.daily_log.prepare`, `EquipmentMeterReading._validate_amended_from`); tests clear it by `client.save` and by
  `set_value` and the approval stays refused, and set it on an existing record and it stays empty.
  Review hardening of the shared guard (`card/cancel_reason.py` `_changed_field`, `_rows_changed`, `_norm`,
  `_refuse_changes`): Frappe also skips `validate_constants` on a cancel and `db_update` writes every column, so a
  cancel could still rewrite the document's `owner` / `creation` and each row's `idx` (row order), `owner` and
  `creation`; reproduced on Equipment Meter Reading and Card Daily Log. These standard columns are now compared
  too; float fields are compared at 9 decimals, the stored precision (a change of 0.0000001 was accepted). The
  hardening also applies to the FR-123 doctypes (Card Monthly Card, Equipment Transport, Project Diesel Fill),
  whose message is unchanged; Card Daily Log and Equipment Meter Reading use a new neutral message ("... cannot
  be cancelled with changes: ... differs from the stored record.", Arabic added). Tests: owner and creation on the
  log, the reading and the three FR-123 doctypes; added, removed, reordered, emptied rows, swapped `idx` and a forged
  row owner or creation on the log; 100.0000001 engine hours on the reading.
  Impact: permissions none; accounting none; data: a cancel request that also changes the document is refused
  (a plain cancel is unchanged), and a save no longer changes `amended_from`; API: such a cancel request now fails
  with `CancelChangesDocumentError`, and a sent `amended_from` on an update is ignored. Rollback limits:
  code only; nothing stored to undo.
- **FR-146 follow-up — intake evidence of a submitted transport is kept (#52, #43; WP-N1 review of PR #220).**
  Reason: the intake evidence of a submitted Equipment Transport (`intake_evidence`, `intake_evidence_hash` and the
  attached File) could still be removed or replaced: a Card Manager could delete the File through
  `frappe.client.delete("File", ...)`, a File update (re-attach, detach, public/private flip, URL change) moved or
  rewrote it (Frappe's own private/public move writes the new URL into the transport with `db.set_value`), and
  deleting a cancelled transport deleted its evidence File and the file on disk (Frappe deletes the row before its
  attachments, so a File guard no longer finds the transport; review of PR #228). New in `card/intake.py`:
  - `keep_evidence_of_deleted_transport`, called from the new `EquipmentTransport.on_trash` (before Frappe deletes
    the row): a cancelled transport with intake evidence is never deleted (`frappe.delete_doc`,
    `frappe.client.delete`, the List view delete); Frappe already refuses deleting a submitted transport; a draft or a
    transport without evidence is deleted as before;
  - `keep_transport_evidence` (File `on_trash`): a File whose URL is the evidence of a transport with docstatus != 0 is
    never deleted, also after it was detached;
  - `keep_transport_evidence_file` (File `before_validate`): such a File, or one sharing its content (Frappe moves
    every row with the same content when one changes its private state), keeps its private state, URL, content hash,
    file name and size, and stays attached to its transport; re-attaching it to a transport that names it as
    evidence (the amendment of the cancelled transport) is allowed, and it stays protected there;
  - `freeze_submitted_intake` (called from `EquipmentTransport.before_update_after_submit`): no intake field changes
    after submit, also when a Property Setter marks one "allow on submit" (compared with `card.cancel_reason._differs`).
  The File hooks are registered additively in `card/hooks.py` after the custody receipt guards. `set_value` and REST
  PUT on a submitted transport stay refused by Frappe's update-after-submit check, and a cancel that changes any
  stored field stays refused by FR-123 (`card.cancel_reason._refuse_changes`); both are covered by tests.
  Default-safe, always on: the guards act only on the evidence of submitted or cancelled transports; a draft's
  evidence can still be replaced or removed, and no transport released before FR-146 has evidence.
  Tests (`test_transport_intake.py`): delete of a cancelled transport with evidence through `delete_doc`,
  `frappe.client.delete` and the List view `delete_items` as Administrator and System Manager, and of a submitted
  one (transport, File row and file on disk kept); File delete as Card Manager and Administrator, also after
  detaching and after cancel, each with a check that the file is still on disk; File move, detach, make public and
  rename for submitted and cancelled transports; a public copy with the same bytes made private; content hash, file
  name and size through REST PUT; re-attaching to the amendment; allow-on-submit customisation; cancel by REST PUT and
  by savedocs (outcome-based); forged hash through `frappe.client.set_value`, REST PUT and bulk update; intake fields
  frozen after submit; two committed drafts given the same key concurrently; case-insensitive key match; a real
  cancel freeing the key. The mutation check found every guard branch caught by a test except one judged not exploitable: dropping `before.content_hash` from the same-content lookup (only `doc.content_hash` left; M10).
  Docs: `INTAKE-PROVENANCE-DESIGN.md` section 0 and the FR-146 row record how N1 differs from the design. PR #228.
  Impact: permissions: no role or DocPerm added; a delete or change of such a File, and a delete of a cancelled
  transport with evidence, are refused for every user, including System Manager and Administrator (known behaviour,
  accepted by the coordinator 2026-11-10, the same as custody receipts); accounting none; data none (no patch); API:
  `frappe.client.delete`/`set_value` of such a File and `frappe.client.delete` of such a transport raise a
  ValidationError, an allow-on-submit change of an intake field raises `UpdateAfterSubmitError`.
  Known limits: (1) **the delete protection of the evidence File requires Frappe 16.55.0 or later**: before 16.55.0
  the core `File.on_trash` deletes the file on disk before CARD's hook refuses, so the File row survives a refused
  delete but its bytes do not (16.55.0 defers the disk delete to the commit). The custody receipt guard
  `card.custody_receipt.keep_while_recorded` has the same ordering and the same requirement (unchanged here).
  Production and CI run 16.55.2. Release PR: state "Frappe 16.55.0 or later" for these protections in the
  Compatibility and Known Limitations sections. (2) An upload with `attached_to_field` = `intake_evidence` to a
  submitted transport adds a File row (clutter only; the transport's evidence and hash do not change). (3) The
  `on_trash` lookup on `intake_evidence` uses no index (a prefix index may be added later if File deletes slow down). (4) Code that bypasses `on_trash` is not covered: `frappe.delete_doc(..., ignore_on_trash=True)`, and ERPNext's
  company transaction deletion (Transaction Deletion Record, a System Manager tool), which deletes these transports
  with raw deletes and leaves the evidence File detached, after which its uploader can delete it. (5) On a DRAFT,
  `File.optimize_file` can rewrite the evidence bytes while `intake_evidence_hash` stays as computed, so submit
  freezes a stale hash (backlog: recompute or verify the hash on submit).
  Rollback: reverting removes the guards; no data to undo.
- **Card Settings company scope (FR-133, #50, closure plan R-14 / C-19, owner O-19 default-on). PR #213.** Reason:
  the per-company rows of the Card Settings Single were all-or-nothing for a company-restricted user: with a Company
  User Permission for every doctype Frappe 16 refused him the whole form as soon as another company had a row; with
  one limited to CARD documents he read every company's rows (accounts, items, adjustment types, diesel prices) and
  their change history. Now, for a user with a Company User Permission that applies to CARD (not Administrator, not
  System Manager):
  - reads of the Single (Desk form, REST v1/v2, `frappe.client.get`, save replies of `savedocs`,
    `frappe.client.save` / `set_value` / `insert` and REST v1 PUT) carry only his companies' `company_settings`,
    `adjustment_types` and `diesel_price_schedule` rows; the form shows a note;
  - the form timeline (Version rows, via overrides of `frappe.desk.form.load.getdoc` and `get_docinfo` that wrap
    the Frappe methods, and the `savedocs` reply) carries no added, removed, changed or moved row of another company;
  - a save by him puts the stored rows of the other companies back unchanged at their stored position (never
    deleted); a changed copy, a new row or a row moved to another company is refused; he cannot change any
    site-wide (non-table) field; unchanged hidden rows are not re-validated or named in a message (every rule is
    per company, so his own rows, including the FR-125 one-price-per-date rule, are checked in full);
  - a child row read on its own, and the child-table list, value and report-view reads (`frappe.client.get_list`,
    `get_value`, `frappe.desk.reportview.get` with `parent="Card Settings"`), are refused while another company has a
    row (`has_permission` hook on Card Settings; Frappe 16 applies no list condition to a child table of a Single,
    so the `permission_query_conditions` added for the three child DocTypes are a second layer only).
  System Manager, Administrator, users without a Company User Permission and server code (`frappe.get_doc`,
  `frappe.get_all`, postings) read every row as before. Affected functions: `CardSettings.has_permission`,
  `apply_fieldlevel_read_permissions`, `before_validate` (`_reattach_hidden_company_rows`), `on_change`,
  `validate` (`_rows`), `_validate_company_scope`; new `settings_company_scope`, `settings_row_readable`,
  `has_settings_permission`, `settings_row_query_conditions`, `getdoc`, `get_docinfo` (via `_previous_override`),
  `scope_docinfo_versions`, `_ScopedRows` (FR-135 warehouse check on visible rows);
  `has_permission` of Card Company Settings, Card Adjustment Type and Card Diesel Price; `card/hooks.py`
  (`has_permission`, `permission_query_conditions`, `override_whitelisted_methods`); `card_settings.js` (note).
  Impact: permissions — Frappe's User Permission check on the Single runs on the user's companies' rows only, so a
  company-restricted Accounts Manager can open Card Settings and save his companies' rows (before: refused while
  another company had a row); he can no longer change site-wide fields nor read child rows on their own; no role,
  DocPerm or permlevel changed. Accounting: none (no GL write; posting reads unchanged). Data: none (no patch, no
  schema change; rows only re-attached, never rewritten). API: readers with a Company restriction get fewer rows and
  a filtered timeline; the two Desk load methods are overridden for every doctype but change only the Card Settings
  response. Known limits: (1) the two overrides wrap the override registered before CARD's
  (`override_whitelisted_methods` chain; Frappe calls only the last one), so DAWM's own `getdoc` /
  `get_docinfo` filter (installed before CARD) keeps running; with no earlier override they call Frappe's
  method; a re-entry calls Frappe's method (no loop). An app installed after CARD that overrides the same methods
  without calling the previous one would disable both filters. (2) The reply object of a save is filtered in
  `on_change` (the document cache is already cleared then; nothing is written): Webhooks, Notifications and Server
  Scripts that run after `on_change` on Card Settings during a restricted user's save see only his rows.
  Deploy preconditions: on Production `frappe.get_hooks("override_whitelisted_methods")` for both keys lists the
  DAWM entry, then the CARD entry; no Webhook, Notification or Server Script exists on Card Settings.
  Rollback: revert the commits; no data to restore.
- **Child-table rows follow the level of their table; the Card Settings timeline follows the reader's level
  (FR-148, SEC-1). PR #227.** Reason: Frappe 16 checks the fields of a child row against the child DocType's own
  `permlevel` on the child list routes (`frappe.client.get_list` / `get_value` with `parent=`,
  `frappe.desk.reportview` with a `` `tab<Child>`.`field` `` column or a child-field filter). It does not apply the
  level of the parent's Table field there; the form and `frappe.client.get` do. Four CARD tables above level 0 had
  child DocTypes whose fields were all at level 0. What leaked, with the DocPerms of the code:
  **Card Equipment `components`** (level 1; Card Equipment Component: component, role, from/to date, change reason)
  to **Card Supervisor** (level 0 only), through all three routes, the report-view filter and the form's change
  history; **Card Settings `diesel_price_schedule`** (level 1; Card Diesel Price: company, fuel type, valid from,
  unit price, currency, unit) to **Card Manager** (levels 0 and 2), through `get_list` / `get_value` and the Card
  Settings change history (`getdoc` / `get_docinfo` returned the Version rows with the full diesel rows).
  **Card Settings `project_transport_prices`** and **`location_cost_centers`** (level 2) had the same gap, but no
  role of the code reads Card Settings at level 0 without level 2. Card Operator, Card User (Card Settings),
  Card Reviewer and Accounts User have no read on these parents.
  Fix 1 (schema): every field of Card Equipment Component and Card Diesel Price is at level 1, every field of Card
  Project Transport Price and Card Location Cost Center at level 2, the level of their only table (no child DocType
  is shared by tables at different levels); no role, DocPerm, hook or data change.
  Fix 2 (Card Settings timeline): new `mask_docinfo_versions_by_level()` in
  `card/card/doctype/card_settings/card_settings.py`, run by the existing FR-133 overrides `getdoc` /
  `get_docinfo` and by the reply to a form save (`apply_fieldlevel_read_permissions`; only a role with write on
  Card Settings saves it: Card Manager's DocPerms there are read-only, levels 0 and 2), after the FR-133 company
  filter: per
  reader, the values of every Card Settings field and child row at a level he cannot read are replaced by the
  `card/field_privacy.py` mask in `changed`, `added`, `removed` and `row_changed`; who changed what and when stays.
  Both this mask and the FR-133 company filter (`_scoped_version_data`) read the Version data through
  `_version_changes`, which rebuilds it in Frappe's own shape only (`changed` [field, old, new], `added` / `removed`
  [table, row], `row_changed` [table, idx, row name, changes], and Frappe's `data_import`, `updater_reference`,
  `impersonated_by`, `audit_user`, `creation`, `created_by`): extra elements and unknown keys are dropped, and so is
  any entry whose table, field, company or row name is not a string or whose value is not a plain value; data that
  is not a JSON object is shown empty; it never raises.
  The Versions are stored unmasked, so a reader of the level (Accounts Manager) sees the real values; Card Settings
  is not added to the write-time `PRIVATE_DOCTYPES` (the owner's 2026-10-31 rule is unchanged).
  Affected: the four child DocType JSONs; `card_settings.py` (`getdoc`, `get_docinfo`,
  `apply_fieldlevel_read_permissions`, `_scoped_version_data`, new `_hidden_settings_fields`,
  `mask_docinfo_versions_by_level`, `_masked_version_data`); new `card/tests/test_child_permlevel_leak.py` (guard driven by an enumeration of every
  CARD DocType and by the installed meta; shared-child check; role probes for every CARD role, Accounts Manager,
  Accounts User and a test-only level-0 role on the three routes, the report-view filter and the form; report view
  for permitted readers; server reads; component history; Card Settings timeline masked for Card Manager and for a
  level-0 reader, real values for Accounts Manager, stored Version unmasked, a removed row, the form-save reply,
  malformed Versions; prints; a writer without the level (a test-only level-0 role) cannot overwrite or empty the
  rows of Card Equipment or Card Settings through `savedocs` or `frappe.client.save`); `card/tests/test_equipment_g2.py`
  (the #59 Version check now expects the masked component row).
  Impact on permissions: level-0-only readers lose the plain field values on the routes listed under "Closed";
  readers of the table's level keep the form, the print, report view (child columns and filters) and every server
  path (`frappe.get_all` / `frappe.db`, used by the posting, transport price, diesel price, component and location
  history code). Two Frappe 16 behaviours to know: (1) `frappe.client.get_list` / `get_value` on a child DocType
  return no field above level 0 to anyone, readers of the level included (`frappe/desk/reportview.py`
  `validate_fields`); no CARD Desk script, report, print or CARD Mobile screen reads these rows that way (Card
  Company Settings has behaved so since v1.2.2). (2) The change history of Card Equipment masks every field above
  level 0 for every reader (`card/field_privacy.py`, owner decision 2026-10-31): component row changes in new
  Versions keep who and when, not the values.
  **Closed** for a level-0-only reader of the parent (tests and sandbox probes, every fixed table): plain child
  fields selected through `frappe.client.get_list` / `get_value` with `parent=`; report-view child columns of a
  non-Single parent; report-view filters on child fields of the parent query (PermissionError); the form,
  `frappe.client.get` and prints; the Card Equipment change history from now on; the Card Settings change history
  (masked per reader on `getdoc`, `get_docinfo` and the form-save reply, old Versions included).
  **Still open (Frappe 16 core).** Queries on the child DocType itself with `parent=<Parent>`, through
  `frappe.client.get_list` / `get_value`, `frappe.desk.reportview.get` / `get_list` / `get_count` (doctype = the
  child) and REST v1 `/api/resource/<Child>?parent=<Parent>`, still accept filters, `order_by` and `group_by` on
  child fields and aggregate fields (`{"MIN"|"MAX": "<field>"}`). Until Frappe core is fixed, a determined level-0
  reader can still read every hidden field of every child row, one call at a time: with a `name=<row>` filter and a
  `{"MIN"|"MAX": field}` aggregate, or prefix by prefix with a LIKE filter on `frappe.desk.reportview.get`. REST v2
  (`/api/v2/document/<Child>`) refuses both. Cause: `frappe/database/query.py` skips the field-level check when the
  queried DocType has no permissions of its own, as every child DocType (`query.py:1031`; the filter and order-by
  checks of `:1374` pass no parent; the permission query conditions of `:1706-1709` are those of the parent, so a
  `permission_query_conditions` hook on the child is not applied), and `frappe/desk/reportview.py`
  `validate_fields` skips aggregate (dict) fields (`reportview.py:153`) and checks the child's levels against the
  child DocType itself (`:177`). Owner options: **Card Equipment** (not a Single): no clean CARD-only mitigation exists; an
  `override_whitelisted_methods` entry would cover the `/api/method/...` routes only, because REST v1
  `/api/resource` calls `frappe.client.get_list` directly, and `before_request` hooks run before token
  authentication; an upstream Frappe fix is needed. **Card Settings** (a Single): every child-query route reaches
  the CARD `has_permission` hook with a lazy Card Settings document for ptype select or read
  (`frappe/permissions.py:120-129` → `:903-910` → `:135-136` → `:239`); refusing that lazy-document check to a
  reader without a table's level would close the aggregate read and the filter oracle on Card Diesel Price (and on
  the level-2 tables), at a cost: for Card Manager, `frappe.get_print("Card Settings")`,
  `frappe.client.get_single_value` and a document-less `frappe.has_permission("Card Settings")` would be refused.
  Not implemented: it needs the owner's decision. Production context (from the code at `e566174` and a read-only
  check on 2026-11-10: no Custom DocPerm exists on Card Settings or Card Equipment): the level-2 tables are not
  reachable there; the remaining exposure is Card Supervisor to the unit component rows and Card Manager to the
  diesel price schedule. Accounting, data and API: no GL, no data change, no new endpoint. Rollback limits: revert
  the commits and migrate; the levels return to 0 and the Card Settings timeline is no longer masked. Card Equipment
  Versions written while the change was live keep the masked component values (nothing to restore; the rows
  themselves are unchanged); Versions written before it keep their raw values.

## [4.7.0] — 2026-11-10

Minor release on top of v4.6.0: five pull requests (#199, #200, #201, #202, #203). Security first: company checks on
Employee Tool Custody, Equipment Needs Request and Equipment Needs Review, and `card.tool_custody.move` checks create
before it reads anything (FR-129). New: equipment status guard on project diesel fills (FR-128, Warn only by default),
the read-only Equipment Location History report (FR-130), the role and action matrix with cross-company negative tests
(FR-129). Fixed: the VAT rate of the CARD item tax templates comes from the company's tax templates, no hardcoded 15
(FR-127). Architecture documentation pack (#202). No patch, no DocType schema change; no GL write by CARD. Full page:
[docs/releases/v4.7.0.md](docs/releases/v4.7.0.md).

### Security
- **Company checks on Employee Tool Custody, Equipment Needs Request and Equipment Needs Review** (FR-129, #51, #35,
  #54; PR #203). Reason: a user limited to company A could create records in company B, and with `docstatus` 1 also
  submit them, through `card.tool_custody.move` and `frappe.client.insert`: Frappe checks create/submit on the values
  the client sends (company empty, the user's default company, or any value) and `validate` then set the company from
  the employee, the equipment or the project. A submitted company-B Loss made B's draft Material Issue
  (`_make_stock_entry`, `ignore_permissions`) and changed B's custody balances; a Loss above the balance answered with
  B's balance. Fix: record-level checks on the company the server will set, on every path (read, create, insert with
  `docstatus` 1, save, submit, cancel): `has_custody_permission` (stored company and the companies of `employee` and
  `to_employee`, after the existing delete rule), `needs_request_permission` (stored company and the equipment's
  company, before the operator rule), new `has_review_permission` (stored company and the project's company,
  registered in `hooks.py`); `move` checks create on the new record before it reads anything for the worker.
  Affected: `employee_tool_custody.py`, `card/materials.py`, `equipment_needs_review.py`, `card/hooks.py`,
  `card/tool_custody.py`. Impact: permissions only (deny-only hooks); users without a Company User Permission, or
  with one covering every company, are unaffected; no accounting, data, schema or API change; existing records are
  not changed. Rollback: revert the commit; no patch or data to undo (records created across companies before the
  fix are not detected or changed by it).

### Added
- **Role and action matrix with cross-company negative tests** (FR-129, #51, #35, #54). Reason: one checked record of who
  may do what on every CARD DocType and endpoint, and a guard that no endpoint skips company isolation.
  `docs/governance/ROLE-ACTION-MATRIX.md` lists every CARD DocType (level-0 read, write, create, submit, cancel, delete roles,
  field levels, company mechanism from the DocType JSON and the `has_permission` / `permission_query_conditions` hooks) and
  every `@frappe.whitelist` endpoint (HTTP method, server gate, company isolation, side effects); both tables are rendered from
  `card/tests/test_bola_matrix.py` and a test fails when they drift. The new suite generates, per endpoint (63), a
  cross-company test (a user limited to company A with the endpoint's roles is refused on company B's records, or gets no
  company-B value; nothing is written), a role test (users without the role are refused; nothing is written) and, for read
  endpoints, a no-write test (transaction write counter, row counts and last `modified` of the watched tables unchanged);
  guard tests require every whitelisted function in the table with its decorator's HTTP methods. Four cross-company create
  gaps it found are fixed in the same PR (see Security above) and their tests pass. An allow-list guard requires every `ignore_permissions` site in production
  code to be listed with a reason, and four tests prove that Frappe's company and DocType checks run before the sites
  in `card/transfer.py`, `employee_tool_custody.py`, `card/api.py` `_sync_registry_row` and `card/party_registry.py`
  (a merge rename's `before_rename` writes before Frappe's rename check; the refusal rolls it back). PR #203. Affected (this entry): tests and documentation only;
  the production fix and its impact are under Security. Rollback: revert the commits (no data or schema involved).
- **Equipment status guard on project diesel fills** (FR-128; refs #124, #42). Reason: an ended equipment (status منتهية)
  could still get a new Project Diesel Fill; PR #191 (FR-122) guarded assignments, transports and monthly cards and left
  diesel fills as a TODO. Change: `ProjectDieselFill._check_equipment_status` calls the existing
  `card.equipment_status.check_equipment_status` (new use "diesel fill", one new message
  "Equipment {0} has status {1}; it should get no new diesel fill.") for the direct-charge equipment and every listed
  equipment, with the fill's company and its date as the day. A new fill, or a draft whose company or date changed, checks
  every equipment; otherwise only an equipment added to the draft is checked (compared with the stored fill, as the
  transport does), so an unchanged saved draft is not checked again on save. `before_submit` checks every equipment again;
  the validate of that same submit skips the check, so a warning shows once. An amended copy of a cancelled fill is a new
  fill and is checked: under Refuse, amending a fill whose equipment has ended without an exit date is refused; the
  workaround is to set the equipment's exit date (a fill on or before it is allowed), consistent with FR-122. Another
  company's equipment fails on the company match before its status is read.
  A fill dated on or before the equipment's exit date (else its rental end once passed; the FR-122 `_last_work_day`
  rule) is its last work and is never stopped. Same per-company rule as FR-122: Card Company Settings
  `equipment_status_rule` "Warn only (equipment status)" (the default, also for an empty value or a company without a
  row: a message and the fill is saved) or "Refuse (equipment status)". Only status منتهية stops; Stopped and Under
  Maintenance do not; a project-tank fill without equipment is not checked. Affected: `card/equipment_status.py`
  (`_messages`, docstrings), `project_diesel_fill.py` (`validate`, `before_submit`, `_check_equipment_status`, `_day`),
  locale (one Arabic string); tests `card/tests/test_diesel_fill_status_guard.py`. PR #200. Impact: permissions none; accounting
  none (no GL; submitted fills are never re-validated or changed); data none (no patch, no setting added, existing fills
  unchanged); API: saving a new or changed fill, or submitting a draft, with an ended equipment shows a warning by
  default, or raises a ValidationError when the company chose Refuse. Rollback limits: reverting the commit removes the
  check; nothing is stored by it.
- **Equipment Location History report** (FR-130, #53, #127). Reason: the owner needs to see where each equipment was on
  each period, not only today. New read-only Script Report `Equipment Location History` (roles as the equipment statements and
  Equipment Downtime: System Manager, Card Manager, Card User, Accounts Manager): for one company, an optional equipment and a
  date range, one row per date-aware segment with equipment, from date, to date, location type (Project / Workshop / Storage /
  Supplier / Initial place), location (project title, the transport's place, the equipment supplier of a return to the supplier,
  or the initial place), project, an "Overlapping projects" mark and the source document (Dynamic Link). Segments use the rules
  CARD already applies, from `card.transfer`: a project while a Card Equipment Assignment is in force (`_in_force`), with the
  transport that opened it as source; the assignment dates are those the transport wrote, so the move-day rule recorded on each
  transport (FR-117) is respected and a later change of the company setting does not rewrite history; otherwise the place of
  the last submitted transport on or before the day (as `current_location` does for today); otherwise the company's initial
  place (FR-116, empty when not set). A move to a workshop, storage or supplier on day T shows the project on T and the new
  place from T+1. A unit counts its own assignments and transports on every day and a component's only on the days the
  component is in the unit (`_in_unit_on`); every day is decided from the full history, so a row does not depend on the date
  range, which only clips it (`month_assignments`, used by cards, is unchanged). Two projects in force on the same days get one
  row each, marked, with a report message. Reads are batched: one assignment query, one component query, and per machine only
  its last transport before the range plus those inside it. Company isolation on the server (`resolve_company`; an equipment
  of another company is refused with PermissionError; transports and components of another company are not read); the user's
  roles must read Card Equipment, Card Equipment Assignment and Equipment Transport before anything is read. Added to the CARD
  Reports sidebar. PR #201. Affected: new `card/location_history.py` (`submitted_moves`, `company_segments`, `_History`),
  `card/card/report/equipment_location_history/`, `card/card/sidebar/card_reports/card_reports.json`, locale (the generic
  labels under `msgctxt "Card"`), `card/tests/test_location_history.py`, `card/tests/test_report_access.py`. Impact: permissions
  none (no role widened, no `ignore_permissions`); accounting none (no GL, no document created); data none (read only, no
  patch); API none (no whitelisted method). Known limit: the initial place covers the period before the first move whatever
  the equipment's creation date. Rollback limits: reverting removes the report; the Report and Sidebar records stay on a
  migrated site until removed by hand.

### Fixed
- **VAT rate of the CARD item tax templates from the company's tax templates** (FR-127, #50, PR #199). Reason:
  `ensure_posting_masters` created "CARD VAT 15% - <abbr>" with the rate 15 hardcoded, and the posting preview
  (`_masters_to_provision`) and the preflight (`check_template_mapping`) also expected a hardcoded 15; CARD rules forbid a
  hardcoded VAT rate. One source of truth, no new field: `card.gl.masters.standard_vat_rate(row)` is the single positive
  rate of the company's configured purchase and sales tax templates (Card Company Settings `purchase_tax_template` /
  `sales_tax_template`); a purchase and a sales template with different rates are refused (masters setup, preflight,
  preview block); no configured template gives no rate and no VAT lines, exactly as before; nothing is inferred. The
  item tax template, the posting preview (`_template_vat_rate`), the diesel inclusive net-back and the reconciliation
  (`_vat_rate`) all read this one rate. The rate rows of an existing linked item tax template are never changed
  (ERPNext recalculates `item_tax_rate` from the template on every validate, so changing them would change the VAT of
  old drafts at submit): at the same rate only its accounts are reconciled; at another rate a new "CARD VAT {rate}% -
  <abbr>" template is created and linked in the company row, and the old template stays as it is (not renamed, rates
  unchanged). The 0% template stays 0. The built posting log now also stores the built VAT (each line's
  `item_tax_rate` and `total_taxes_and_charges`, `integrity.vat_snapshot`, outside the signature); the submit gate
  (`check_built_vat`, when the content otherwise matches the built or accepted signature) refuses a draft whose VAT changed since the build; a log written before
  this change has no VAT key and is compared exactly as before. Tests: `card/tests/test_vat_rate_setting.py`. Impact:
  with the 15% templates in use, template names, rates and postings are unchanged. Permissions: none. Schema: none.
  Accounting: a changed company tax template rate gives new drafts the new rate; old drafts keep theirs; a draft whose
  VAT changed between build and submit is refused (rebuild). API: the posting log's `built_snapshot` JSON gains the key
  `vat` for new builds. Rollback: revert the commits; a "CARD VAT {rate}%" template created meanwhile stays (a master,
  harmless) and stays linked in the company row until the row is cleared.

### Documentation
- **Architecture pack** (`docs/architecture/`; #40, #54; PR #202). Reason: the epics ask for a domain map, state transitions,
  source-of-truth matrix, localization matrix, accounting examples, risk register, international test matrix and
  roadmap before any new design is coded. Eight files plus an index, read from the code on `main` @ `8ededce`
  (DocType JSON, controllers, `hooks.py`, `card/gl/`, patches); anything not implemented is marked Planned with its
  issue. The permission matrix is not repeated: it links to `docs/governance/ROLE-ACTION-MATRIX.md`. Documentation
  only: no change to code, permissions, accounting, data or the API. Rollback: revert the commit.

### Migration
- `bench migrate` runs no new patch: `git diff 87c375d be73af2 -- card/patches.txt` is empty.
- Schema: no DocType JSON changed (no new DocType, column or field property). Migrate adds the standard Report
  Equipment Location History and re-imports the Card Reports sidebar (one new link). It writes no GL entry, card
  amount, fill, transport, custody record, tax template or item tax template.
- Read-only pre-deploy check (FR-127, mandatory): for every company, the purchase and the sales tax template of its
  Card Company Settings row each carry exactly one positive rate and both rates are equal (expected 15%). The deploy
  stops if the check fails. Snippet: [docs/releases/v4.7.0.md](docs/releases/v4.7.0.md#124-mandatory-pre-deploy-check-fr-127-read-only).
- Rollback to v4.6.0 (`87c375d`): code only, no data to undo; it re-opens the cross-company gaps fixed by FR-129 and
  removes the diesel-fill status guard and the VAT checks. The `vat` key in new posting logs stays and is ignored by
  v4.6.0 (outside the signature). With 15% templates nothing else differs; a company whose rate is not 15% must not
  build CARD postings on v4.6.0 (it expects 15% and re-rates the linked item tax template). Details:
  [docs/releases/v4.7.0.md](docs/releases/v4.7.0.md#126-rollback-plan).

### Known limitations
- Behaviour changes by default: company-restricted users are refused cross-company custody, needs request and needs
  review records (FR-129); a company with purchase and sales tax templates of different rates, or a template with
  several positive rates, cannot build CARD postings until aligned, and a draft whose VAT changed since the build is
  refused on submit (FR-127). Warn only by default: diesel fills on an ended equipment (FR-128).
- Records created across companies before FR-129 are not detected or changed. FR-127 labels and descriptions that
  mention 15% are kept (backlog). FR-130: the initial place covers the period before the first move whatever the
  equipment's creation date. Details per pull request:
  [docs/releases/v4.7.0.md](docs/releases/v4.7.0.md#10-known-limitations--verified).

## [4.6.0] — 2026-11-10

Minor release on top of v4.5.0: the wave-2 merge train (19 pull requests from #161 to #198; #136, #148, #149, #166
and #204 without user impact). Security: read endpoints GET-only,
diesel fill company isolation, attachment validation, reviewer is not the approver. Governance: mandatory cancel
reason, reviewable period-lock override, dead settings retired. New: configurable stop reasons and the Equipment
Downtime report, effective-dated diesel price schedule, per-company equipment status guard, diesel fill project
check, initial place and move-day rule, other-party transport costs, the CARD Monthly Posting page with a preview,
three read-only analytics reports, card values on the workspace, optional meter extraction. Project-tank diesel posts
at project level. Three data patches; no GL write by CARD. Full page: [docs/releases/v4.6.0.md](docs/releases/v4.6.0.md).

### Added
- **Mandatory cancel reason and a reviewable period-lock override** (FR-123, WP-07, #35, #51, governance G0). Reason: a
  cancelled card, fill or transport had no recorded reason, a cancel request could still change the stored card (FR-050
  open gap 1), and a period-lock override was only in the server log. Card Monthly Card, Equipment Transport and Project
  Diesel Fill get `cancel_reason` (Small Text, no copy, read only; not "allow on submit": a cancel stores it without
  Frappe's update-after-submit check, so no update-after-submit path is opened). The form's Cancel asks for the reason
  and cancels through `card.cancel_reason.cancel_with_reason` (POST; one request, so a refused cancel keeps no reason).
  `before_cancel` refuses a cancel without a reason on every path (Desk, REST `docstatus` 2, Python/API) and refuses a
  cancel request that changes any other stored field or child row; `on_cancel` adds an Info Comment with the actor, the
  reason and the date. A save or submit drops a copied reason; an update after submit cannot set it. A period-lock override
  (`card.period_lock`) now also adds an Info Comment on the stored document (actor, action, date, lock date) next to the
  existing log. PR #197. Affected: `card/cancel_reason.py` (new), `card/period_lock.py` (`_log_override`,
  `_comment_override`), `card/hooks.py` (doc_events of the three doctypes, `doctype_js`), `card/public/js/cancel_reason.js`
  (new), the three DocType JSON files, `card/locale/ar.po`, `main.pot`. Permissions: none widened; the cancel uses Frappe's
  cancel permission and the doctypes' company has_permission hooks; Workflow and roles unchanged. Accounting: none (no GL
  entry, no posting change). Data: one new column per doctype; existing records untouched (records cancelled earlier keep
  an empty reason; no patch). API: a cancel without `cancel_reason` is now refused for these three doctypes, including
  Frappe's "cancel all linked documents". Rollback limits: code revert only; the added columns stay (harmless) and the
  stored reasons and comments remain.
  Review fixes (PR #197): the reason is stored as plain text (HTML tags and any left `<` `>` removed in
  `before_cancel`, because Frappe skips `_validate`/`_sanitize_content` on cancel; a reason that is only markup is
  refused); the change check has no default-value tolerance (Frappe fills defaults only for new documents and new
  rows). Known limits: an active Workflow's cancel action (`apply_workflow` -> `doc.cancel`) cannot send a reason, so
  it is refused (the Card Monthly Card workflow is inactive on Production today); the List view bulk cancel
  (`submit_cancel_or_update_docs`, a background job above 20 records) is refused too: cancel each record from its
  form with a reason.
- **Configurable stop reasons, the responsible party of a stopped day and the Equipment Downtime report** (FR-118,
  WP-09, refs #45 #123, PR #194).
  - **Reason:** #45 (owner decision): record why, how long and because of whom equipment stood still, from a
    configurable per-company catalogue, with **no rental for stopped periods unless explicitly configured**; #123 asks
    for a downtime report.
  - **Change:** new master DocType **Card Stop Reason** (`company` mandatory, `reason_name`, `enabled`, `billable`
    default off, optional `default_responsible_party_type`, `day_status` it matches, notes; named
    "<reason> - <company abbr>", unique per company; `track_changes` on; written by System Manager and Card Manager,
    read by Card User, Card Supervisor and Accounts Manager; Company User Permissions apply through its `company`
    link). Card Monthly Card Day gets `stop_reason` (Link, the form offers only enabled reasons of the card's company),
    `stopped_hours`, `reason_billable` (read-only snapshot of the reason's flag), `responsible_party_type`
    (Company / Supplier / Customer / Other), `responsible_party` (Dynamic Link) and `responsible_party_name` (Other).
    Card Monthly Card gets `billable_stopped_hours` (read-only). `CardMonthlyCard._resolve_stop_reasons` refuses a
    reason of another company, a missing or a disabled reason, takes the reason's default responsible party, sets a
    Company party to the card's company (another company is refused) and clears the fields that do not fit the type.
    Only the stopped hours of a row whose reason is billable are added to the billed hours of both sides
    (`amount`, `customer_amount`); `total_working_hours` and `working_days` stay operating figures. A billable
    stopped day must fall inside the assignment period and outside a unit-component period like a working day
    (`card.transfer.is_billed_day`, used by `validate_card_days` and `_refuse_unit_component_days`); stopped hours on a
    future day are refused. New read-only Script Report **Equipment Downtime** (`card/card/report/equipment_downtime`):
    stopped days, full stopped days, stopped hours and billable stopped hours by stop reason, responsible party,
    equipment, project, month or each day; one company through `card.report_access.resolve_company`, the cards the
    user may read through `frappe.get_list`, submitted cards (drafts on request); rows of older cards without a
    reason are shown under their day status. Added to the Card Reports sidebar. Patch
    `card.patches.v4_6_0.seed_stop_reasons` (post_model_sync) creates, for each company that has cards, one reason
    per non-working day status (إجازة, عطل, توقف من العميل) with billable off. The seed covers only the companies
    that have cards when `bench migrate` runs; a company that gets its first card later creates its reasons by hand.
  - **Review of PR #194:** the day queries that keep a submitted card day inside its assignment
    (`card.transfer._card_day_after`, `card_equipment_assignment._refuse_dropped_card_days`) and the cost-centre day
    choice of a CARD posting (`card.gl.posting.card_cost_center`) count a billable stopped day as a billed day;
    operating plus stopped hours over 24 on one day are refused (a day without stopped hours keeps the old rule);
    billable stopped hours count in the advisory shift-limit warning; a Supplier or Customer held responsible that
    is not the card's own gets a review warning (never a block); the internal value of an owned card
    (`card.card_value`) counts billable stopped hours (per hour) and billable stopped days (per day). The Equipment Supplier/Customer Statements and the two
    summaries count a billable stopped day in the days (`card.transfer.billed_day_rows`) and show a "Billable
    stopped hours" column with its totals only when a row has a value (`with_stopped_hours_column`; the approved
    print adds the column the same way, `statement_pdf._with_stopped_hours`, so a statement without billable stops
    prints exactly as before; the standard Print Format "Equipment Supplier Statement A4" ships the same template). Hourly rate: the
    supplier statement shows each card's amount over operating plus billable stopped hours (with no billable stop:
    amount / operating hours, exactly as before); the customer statement keeps the submit-time rate
    (`customer_rate_used`) for submitted cards and uses amount over operating plus billable stopped hours for
    drafts. The internal value per day (`card.card_value`) also counts the days billed only by billable stopped
    hours (new read-only card field `billable_stopped_days`).
  - **Defaults (no behaviour change):** a card without reasons bills exactly as before, every seeded and new reason
    is not billable, the four fixed day statuses and their effect (a non-working status zeroes the operating hours)
    are unchanged, and the patch writes no card or day row. `min_hours` is still not read (FR-020 stays an open owner
    decision).
  - **Impact:** permissions: one new master with the roles above, no role widened, no `ignore_permissions` in
    production code. Accounting: none by default; once a Card Manager ticks `billable` on a reason, the card amounts
    (and so the CARD postings built from them) include those stopped hours. Data: new table and new columns; the
    patch inserts reasons only. API: no new whitelisted method. No statement, summary or dashboard figure
    changes for cards without billable stops.
  - **Rollback:** revert the PR; the new columns and the Card Stop Reason table and rows stay in the database
    (harmless, unread). Cards saved with a billable reason keep their amounts until they are saved again (drafts) or
    amended (submitted).
- **Effective-dated diesel price schedule** (FR-125, #46, #124 WP-10). Reason: the diesel price changes over time and a fill
  must take the price valid on its own date. Card Settings > Diesel Settings gets the table **Diesel price schedule** (new child
  DocType `Card Diesel Price`: company, valid from, price per litre, currency defaulting to and limited to the company currency,
  optional UOM; level 1 like `diesel_unit_price`). It lives on Card Settings with a company column because Card Company Settings is
  itself a child table and Frappe has no nested child tables. A fill takes the price of its company's row with the latest valid
  from on or before the fill date; with no such row (no schedule, or a date before the first row) it takes `diesel_unit_price`
  exactly as before. Validation: one price per company and date, a required price above zero, company scope as for the other
  company rows. **Behaviour change (review M1):** once a company has schedule rows (after the seed patch: every priced company),
  its `diesel_unit_price` is read-only on the form and the server refuses a change; its price changes only by a new dated schedule
  row. A saved Company Price draft whose date moves to a period with another price goes to Needs Review (like a company change);
  it is never repriced silently. Known limit (review M3, the same gap main has for `company_settings`): Card Settings is a Single,
  so a user who can read level 1 receives the schedule rows of every company; the form shows the price box only for permitted
  companies and the server refuses changes to other companies' rows, but the rows are not stripped from the loaded document
  (stripping them would delete them on the next save).
  A new or changed row dated on or before submitted fills does not change them; the user is told how many submitted fills of the
  company are on or after that date. The Diesel Settings price box shows today's price and, for a company with a schedule,
  "Change price" adds a dated row. Patch `v4_7_0.seed_diesel_price_schedule` (post_model_sync, idempotent) gives each company with
  `diesel_unit_price` > 0 and no schedule one row with that price, valid from its earliest fill date (today without fills);
  `diesel_unit_price` is not changed. PR #195. Affected:
  `project_diesel_fill.py` (`scheduled_diesel_price`, `diesel_price(company, on_date)`, `get_diesel_price_context` gains `date`,
  `_apply_price`), `project_diesel_fill.js` (price on the fill date), `diesel_import.py` `_check_price` (session date),
  `card_settings.py` (`_validate_diesel_price_schedule`, `COMPANY_TABLES`), `card_settings.js`, `card_settings.json`, locale.
  Impact: permissions none (same level 1 as the price; no role widened); accounting none (no GL; the fill amount is litres x the
  price as before); data: one schedule row per priced company after migrate, no fill changed; API: `get_diesel_price_context`
  accepts an optional `date` (GET, read only). Rollback limits: reverting the code leaves the `Card Diesel Price` table and the
  seeded rows in the database (unused); fills saved while the schedule was active keep the price they took.
- **Diesel fill project check** (FR-126, #124 WP-11, #31). Reason: diesel charged to an equipment that is not on the fill's
  project puts the cost on the wrong project. A fill's direct-charge equipment and every listed equipment need a Card Equipment
  Assignment on the fill's project in force on the fill date, by the rule of `card.transfer._in_force` (a from date on or before
  the day, an empty or later to date; an assignment without a from date covers no day; the status field is not read, as in
  `_in_force`). On the day of a project-to-project move the fill goes to the project the company's move-day rule (FR-117) gives
  that day: the old project under "the day after the move", the new project under "on the move day". New Card Company Settings
  Select `diesel_fill_project_check` (level 1) with CARD-specific values: "Off (diesel project check)", "Warn only (diesel project
  check)" (default; an empty value also means Warn only: a message and the fill is saved) or "Refuse (diesel project check)".
  Only a new fill, or a fill whose company, equipment, project or date changed, is checked; submitted fills never reach validate
  and an unchanged draft submits as before. PR #196. Affected: `project_diesel_fill.py` (`ProjectDieselFill._check_equipment_on_project`,
  `equipment_on_project`, `_filled_equipment_of`), `card_company_settings.json`, locale. Impact: permissions none; accounting
  none (no GL; nothing reposted); data none (no patch, no fill changed); API none. Default: Warn, so existing work only sees a
  message. The equipment-status guard for diesel fills (TODO of PR #191) is not included; it is a follow-up (FR-128,
  PR #200, not in 4.6.0). Rollback limits: reverting removes the check; the stored setting value stays unused in the
  database.
- **Equipment status guard** (FR-122, PR #191; refs #42, #120).
  - **Reason:** the Card Equipment status was a plain field: an ended machine (status منتهية) could still get a new
    assignment, transport or monthly card.
  - **Change:** new `card/equipment_status.py` (`check_equipment_status`, `status_rule`) called from
    `CardEquipmentAssignment.validate`, `EquipmentTransport._check_equipment_status` (on save and again in
    `before_submit`) and `CardMonthlyCard.before_validate` (after the company match, so another company's status is
    never shown). An assignment or card is checked when it is new or its equipment changes (compared with the stored
    value). A transport is checked on save for a new transport, a changed destination or project (every machine) or
    an added machine, and on submit for every machine, so a draft saved while the machine was active, or switched
    from a supplier return to a project, is checked before it applies. New Card Company Settings field
    `equipment_status_rule` (permission level 1) with the stored values "Warn only (equipment status)" (the default,
    also for an empty value or a company without a row: message, then save) and "Refuse (equipment status)"
    (refused). Only status منتهية (Ended) stops new use; متوقفة (Stopped) and في الصيانة (Under Maintenance) stay
    allowed. Never stopped: a return to the supplier (end of a rental), a move of an owned machine to storage or a
    workshop (how it is retired), and a monthly card whose period starts on or before the equipment's exit date
    (else its rental end once it has passed; a contract end still ahead gives no allowance), so the final
    partial month is carded; without such a date every new card is checked.
    The assignment a transport creates is not checked again (`card_from_transport` flag in `card/transfer.py`).
    Project Diesel Fill is not guarded in this change.
  - **Impact:** permissions — none (the setting is level 1 like the other company fields). Accounting — none.
    Data — none: existing records are never changed; nothing is refused until a company chooses Refuse. API —
    saving a new assignment, transport or card, or submitting a transport, of an ended machine shows a warning, or
    raises a ValidationError under Refuse. Eight new Arabic strings.
  - **Rollback:** revert the commit; an older version ignores the new column.
- **Transport costs the company does not pay, and an "other party" responsibility** (FR-120, refs #43, #48, #121;
  WP-14; PR #190).
  - **Reason:** when the equipment supplier, the customer or another party pays a move, the amount agreed with
    them was lost (the transporter cost is 0 for these moves), and a party other than the supplier or the customer
    could not be recorded.
  - **Change:** Equipment Transport gets the responsibility **Other party bears the cost** (payer and cost bearer
    `Other Party`) with the party named in `party_type` (Supplier, Customer or Employee) and `party` (Dynamic
    Link, label "Other party bearing the transport cost"); an employee must be an active employee of the
    transport's company (the message never names another company), a missing or disabled party is refused. New optional
    Currency `informational_amount` ("Agreed amount (not company cost)") on moves the equipment supplier, the
    customer or the other party pays; every other move keeps 0 and no party. Affected functions:
    `EquipmentTransport._apply_other_party`, `_apply_informational_amount`, `_cancel_key` (a cancel cannot rewrite
    the new fields); `card.transport_costs.not_company_cost_project` and `not_company_cost_by_project`; the reports
    Transport Cost by Project (columns "Transports not paid by the company" and "Agreed amount (not company cost)"),
    Operating Cost by Project (column "Agreed amount (not company cost)", not in the total) and Transport Accounting
    Review (columns "Agreed amount (not company cost)" and "Other party bearing the transport cost"). New constants
    in `card/constants.py`.
  - **Impact:** permissions: none (no role, no permission change; the fields are level 0 like the transporter
    cost). Picking an Employee party on the form needs Employee read permission (no role is widened for it); the
    server-side company check is what enforces the scope. Accounting: none: the amount is never company cost, never in the partial margin and never posted (the
    P1-2 posting exclusion of transports with a responsibility is kept). Data: three new nullable/zero columns on
    Equipment Transport, new Select options; no patch, existing transports unchanged. API: the new fields are
    accepted on save; a client that sends payer and bearer `Other Party` gets the new scenario.
  - **Rollback:** revert the commit. The added columns stay in the database (Frappe does not drop them) and are
    then unused; a transport submitted with "Other party bears the cost" keeps that stored value, which an older
    version counts as a move the company does not pay in its reports but refuses on a new save (unknown
    responsibility); amend such transports before a rollback.
- **CARD Monthly Posting page with a posting preview** (FR-119, refs #49 #126; PR #193, branch
  `feat/posting-preview-49`).
  - **Reason:** accountants built the month-end drafts blind: `post_month` / `rebuild_month` had no Desk screen and
    no way to see the lines before a draft Purchase / Sales Invoice was created and its sources reserved.
  - **Change:** new Desk page `card-monthly-posting` (roles Card Manager and System Manager, the roles the build
    endpoints already require). Pick a company and a month; the page lists each supplier and customer with its status
    (Not posted / Draft / Posted), the documents not yet in a posting and its CARD postings; **Preview lines** shows the
    lines the next draft (or the rebuild of the current draft) would carry — item, account, amount, project, cost
    center, equipment, taxable / zero-rated and item tax template per line, totals, discount, an estimated VAT, the
    diesel VAT-basis note and the source documents — and the supplier invoices an accountant must review first
    (tickable only by Accounts Manager / Accounts User / System Manager, as before). **Create draft posting** /
    **Rebuild draft posting** call the existing `card.gl.posting.post_month` / `rebuild_month` unchanged.
  - **Affected functions:** `card.gl.posting.build_monthly_posting` is split into `_plan_monthly_posting` (all gates and
    lines; `dry_run=True` skips `ensure_posting_masters`, `integrity.lock_sources` and the reviewed-invoice refusal and
    returns the candidates instead) and the unchanged insert/log/reserve part; the item row is built by the shared
    `_invoice_item`; `rebuild_monthly_posting` reads its drafts through `_rebuildable_drafts`;
    `_held_by_active_log` / `_exclude_held` take an optional `ignore_logs` (rebuild preview only);
    `_supplier_sources` / `_customer_cards` accept `party=None` (party list);
    `card.gl.preflight.check_template_mapping` takes `provisioned=True` (default unchanged; a preview before the
    first post skips only the CARD item tax template rows, every other tax check still refuses). New:
    `preview_monthly_posting`, `month_parties` (batched hold lookup `_unheld_batch`), whitelisted `preview_month` and `posting_month_parties` (both `methods=["GET"]`, side-effect
    free, same role, company and party gates as `post_month`).
  - **Impact:** permissions — none changed; GL Posting Log stays readable by System Manager, Accounts Manager and Card
    Manager (Accounts User read is an open owner decision). Accounting — none: the real build runs the same steps in
    the same order with the same amounts; the preview writes nothing (tests patch every write path). Data — none, no
    schema change, no patch. API — two new GET methods.
  - **Rollback:** revert the commit; nothing is stored by the page or the preview.
- **Meter extraction inside the existing Diesel Fill** (FR-101, Owner decision 2026-11-02; no new DocType, field or table).
  An optional LOCAL worker (`card_meter_worker_url` / `card_meter_worker_token` in site_config; absent = nothing changes) reads the
  opening and closing meter photos after they are saved. CARD validates every byte the worker returns, crops the counter itself
  (private File + one Comment per pass) and decides inside the fill's own validation: when both photos are clear (every drum read,
  opening zero, closing above opening, the entered litres equal the reading) the closing reading is written and the fill stays a Draft
  (never submitted, never posted); any `?` / half-rolled / unreadable drum or defect writes NO reading and records the disputed reading
  (`Meter reading (closing): 0004? ...`) in `evidence_warnings`. Owner rule 2026-11-03: only a clear, validated reading stays a Draft; every other processed outcome (an unreadable
  or ambiguous side, no meter, a conflict, a clear reading that was not written) routes the fill to Needs Review with a visible line. A machine-written closing keeps an informational
  line in `evidence_warnings` (`written by meter extraction; check against the photo`) so it is not mistaken for a typed number; it never routes. A person's reading or litres is never overwritten, approved/rejected/submitted fills are never touched, the same
  photo bytes are processed once, and the job runs as the user who saved the photo. Expect most real photos to need a person until the
  engine is validated on verified labels. Invoice litres, litres quoted in the source messages and the totalizer can only ESCALATE a
  clear reading (it is then not written and the fill goes to Needs Review); they never verify one. A person-entered opening reading
  that disagrees with the photo blocks the write, so the entered litres never change. Audit markers are signed with the site secret
  and a user-typed Comment is ignored; the worker's engine name/version must match a strict character set, its interval is
  recomputed from the drums, requests ignore proxy environment variables, jobs for one fill run one at a time, and busy or
  unreachable answers are retried later instead of counting toward the three-attempt cap. A drum-count difference between the two
  photos is recorded but is not by itself a reason for Needs Review. The crop is refused only for a box over 60% of the image area or
  height (a close-up meter is a wide box and is cropped), and the Desk shows the disputed reading as an isolated left-to-right text, so
  its brackets and `?` keep their order inside an Arabic sentence. A full background queue or an
  unreachable Redis never fails the save: the extraction is skipped for that save, an Error Log row is written and the photo stays
  manual (no retry). PR #164; uses the attachment validator of PR #162 (FR-099, merged). Affected: `card/diesel_meter_extraction.py` (new), `ProjectDieselFill.validate`
  (`_apply_meter_extraction`, `_totalizer_window`), `project_diesel_fill.js`, `hooks.py` (`on_update` of Project Diesel
  Fill), `card/locale/ar.po`. Impact: permissions none (the job runs as the saving user, no `ignore_permissions`); accounting
  none (nothing submitted or posted); data: with the worker configured, a Draft's `closing_reading`, `review_status` and
  `evidence_warnings` may change, and private crop Files and Info Comments are added; API none (no whitelisted method);
  no schema change, no patch, no new Python dependency (`requests` and Pillow come with Frappe). With the worker off
  (the default) no photo bytes leave the site. Worker address (Owner decision 2026-11-10, review finding: a host name
  was resolved for the check and again by the request, so a changed DNS answer could send the photo elsewhere):
  `card_meter_worker_url` must use an IP literal host, `http` only to a loopback address (`127.0.0.1`, `[::1]`),
  `https` only to a loopback or private address (IPv6: only `::1` and unique local `fc00::/7`; 6to4 `2002::/16` and
  Teredo `2001::/32` refused; an IPv4-mapped IPv6 address is judged as IPv4); nothing is resolved.
  A host name (including `localhost`), a public, link-local or unspecified address is refused: the job stops before any
  photo is read (no attempt is counted) and one translated Error Log per reason and day says why, without the URL. A
  site that set a host name must change it to the IP address (for `https`, the worker's certificate must then name that
  IP). Rollback: remove the two site_config keys (feature off at once) or
  revert the commits; crops and markers already written stay as ordinary attachments and comments.
- **Governance inventories (documentation only; PR #186; refs #40, #50, #52, #54).**
  `docs/governance/SETTINGS-AND-CONSTANTS.md` lists every Card Settings and Card Company Settings field with its
  readers (file:line), the code defaults and inline fallbacks, the precedence document → Card Company Settings →
  Card Settings → code default, the four dead settings of FR-015 and the hardcoded values that affect behaviour
  (WP-18). `docs/governance/INTAKE-PROVENANCE-DESIGN.md` is a design, not implemented, for source keys, evidence
  hashes, idempotency, review and permissions of movement and operation intake (WP-21).
  `docs/governance/HRMS-PARITY.md` compares the CARD equipment model with the Frappe HR employee model (official
  HRMS `version-16` source and docs.frappe.io/hr only) and records the upgrade-rehearsal CI evidence. Impact on
  permissions, accounting, data and the API: none. Rollback: revert the commit.
- **Every monthly card shows its value on the CARD workspace** (FR-111, PR #185, owner requirement
  2026-11-10).
  - **Reason:** the chart "مبالغ الكروت الشهرية" and the number card "مبالغ الشهر الماضي" summed only the supplier
    `amount`, which is 0 for owned and managed equipment; a month with only owned cards (for example an owned crusher
    rented to a customer) looked empty.
  - **Change:** new module `card.card_value` and Dashboard Chart Source **Card Monthly Values**
    (`card/card/dashboard_chart_source/card_monthly_values/`). Per submitted card: supplier side (`مستأجَرة من مورد`,
    `إيجار من الباطن`) → `net_amount`; customer side (`مؤجَّرة لعميل`, `إيجار من الباطن`) → `customer_net_amount`;
    owned or managed equipment (`ملك`, `طرف ثالث`) with an internal rate → hours × rate, or working days × rate when the
    basis is per day. Each value is its own series and is never added to another. A card with no supplier or customer
    side and no internal rate still counts: number cards show how many such cards and how many hours last month.
    New Card Equipment fields `internal_rate_basis` (Select `بالساعة`/`باليوم`, default per hour) and `internal_rate`
    (Currency), level 2 like `internal_hourly_rate`, in the "Internal cost" section, which now also shows for managed
    (`طرف ثالث`) equipment; both are commercial terms (a change needs a reason). An equipment with only the older
    `internal_hourly_rate` is valued per hour with it. The chart filter "Include draft cards" is off by default, as the
    old chart (submitted cards only).
  - **Fixtures:** the chart "مبالغ الكروت الشهرية" becomes a Custom chart on that source (three series per month:
    "تكلفة إيجار من موردين", "قيمة تشغيل لعملاء", "قيمة تشغيل داخلي"); the number card "مبالغ الشهر الماضي" (name kept)
    becomes a Custom card for last month's supplier cost (label "تكلفة إيجار من موردين - الشهر الماضي", now
    `net_amount` with additions and deductions, it was `amount`); four new Custom number cards (customer value,
    internal value, "كروت بدون سعر داخلي", hours without an internal rate) are added to the Card workspace.
  - **Permissions:** none widened. Reads use `frappe.get_list`, so the Card Monthly Card read right and Company User
    Permissions apply (no hard-coded company; the optional company filter cannot widen them). The internal series and
    the two missing-rate cards need read access to the level-2 rate fields (System Manager, Card Manager, Accounts
    Manager); other users get the supplier and customer series only and "N/A" on those cards. The source is not
    cached (Frappe's `cache_source` key is per chart, not per user). The chart and the five number-card methods are
    side-effect-free reads declared `methods=["POST"]` because Frappe's dashboard widgets call them with
    `frappe.xcall`, which always sends POST.
  - **Accounting:** none. No document or GL entry is created or changed; the internal value is for display only.
  - **Data / schema:** two new nullable columns on `tabCard Equipment`; no patch (the fixtures overwrite the chart,
    number cards and workspace on `migrate`, as before). **API:** five new POST methods in `card.card_value` and the
    source method `card.card.dashboard_chart_source.card_monthly_values.card_monthly_values.get`.
  - **Rollback:** older code ignores the two new columns (they stay, with their values). Its fixtures restore the old
    Sum chart, number card and workspace on its next `migrate`; the four new number cards and the Dashboard Chart
    Source stay in the database, off the workspace, until removed by hand (their methods no longer exist there).
- **Analytics reports: Equipment Partial Margin, Unbilled Card Work, Equipment Maintenance Cost** (#53, #127 P8;
  audit work packages WP-16 and WP-17; FR-112, FR-113, FR-114; PR #188).
  - **Reason:** #53 and the go-live phase P8 (#127) ask for equipment profitability, unbilled work and a maintenance
    report; none existed.
  - **Change:** three read-only Script Reports in the CARD Reports sidebar, all for one company (mandatory filter,
    validated with `card.report_access.resolve_company`) and one period; shared reading helpers in the new module
    `card.analytics`.
    - **Equipment Partial Margin** (System Manager, Accounts Manager; General Ledger access required,
      `can_view_ledger`): per equipment and project, revenue from submitted Sales Invoice lines carrying the Card
      Equipment accounting dimension (net of VAT, company currency, credit notes included); the customer net of
      submitted cards no submitted document recognised yet, in a separate "not invoiced yet" column that is never
      added to revenue or the margin; supplier rental as recognised by submitted documents (CARD purchase invoices,
      linked invoices, accrual journal entries linked with `card.gl.journal_link`), with the supplier net not yet
      recognised shown apart and not added to costs; diesel of direct fills at the posting's valuation (the net booked
      on a submitted CARD posting; a fill not posted yet is converted to net by the posting's own rule,
      `card.gl.posting._apply_diesel_vat_basis`, and kept at its amount with a message where the diesel VAT basis is
      not verified); project-tank fills are not split by equipment and stay
      on a project-level line "unallocated tank diesel" (#118 rule 7); company-borne transport by its recorded
      equipment shares (same rule as `card.transport_costs`); maintenance and other costs tagged with the dimension.
      Labelled "partial margin: excludes depreciation, labour, insurance and overhead". The message states the timing:
      revenue and maintenance by document posting date, rental and the not-invoiced columns by the card's start date.
    - **Unbilled Card Work** (System Manager, Accounts Manager, Card Manager; the user's roles must read the GL Posting
      Log): submitted cards, supplier side and customer side apart, that no active GL Posting Log and no invoice link
      of that side holds; optionally the cards held by a draft posting.
    - **Equipment Maintenance Cost** (System Manager, Accounts Manager; General Ledger access required): submitted
      Purchase Invoice lines and Material Issue Stock Entry lines tagged with the Card Equipment dimension. Invoices
      that recognise CARD cards, diesel fills or transports (and their returns), fixed-asset lines and lines of stock
      items are left out (a stock item reaches the equipment through its material issue; counting the purchase too
      would count it twice).
    - Without the Card Equipment dimension (FR-031) the margin shows a clear message and leaves revenue and maintenance
      out; the maintenance report shows the message and no rows. Nothing fails.
  - **Changed (no behaviour change):** `card.transport_costs` exposes its company-cost rule as
    `company_cost_project(row)` and `TRANSPORT_COST_FIELDS`; `transport_cost_by_project` uses them.
    `card.report_access.role_reads(doctype)` is a public name for the existing role-read check.
  - **Affected:** new `card/analytics.py`; new reports `equipment_partial_margin`, `unbilled_card_work`,
    `equipment_maintenance_cost`; `card/transport_costs.py`; `card/report_access.py`; Sidebar "Card Reports"
    (three links; file `modified` bumped so migrate imports it); `card/locale/ar.po`, `card/locale/main.pot`;
    tests `test_analytics_reports.py` (20), `test_report_access.py` (filter check covers the new reports).
  - **Impact:** permissions — none widened: the reports read business documents with `frappe.get_list` (the user's
    permissions and User Permissions apply), child rows only of the parents returned, and the GL Posting Log only
    after the server-side role gate. Accounting — none: nothing is posted, created or changed; no GL write. Data —
    none written. Schema — none (three Report records and the sidebar rows are created by migrate). API — no new
    whitelisted method.
  - **Rollback:** code-only. Reverting removes the reports from the code; migrate does not delete the three Report
    records it created (delete them by hand if wanted). No data to restore.
- **A combined unit is owned equipment only** (#42, WP-04; FR-115; PR #187).
  - **Reason:** owner requirement in #42: the "two machines together" option is available only for owned equipment,
    in the UI and the backend, including ownership changes and existing records.
  - **Change:** `card_equipment.py` `validate_owned_unit` and `check_unit_components` refuse a rented (or third-party)
    equipment that becomes a unit, a unit or a listed component whose ownership changes away from owned, a piece that
    is not owned joining a unit, and any piece joining a unit that is not owned. The same rules cover the form, REST,
    `frappe.client`, a component row saved on its own and `replace_component` / `move_component`. Existing records are
    not blocked by an unrelated save and are never changed: `get_unit_integrity_issues` (`methods=["GET"]`, Card
    Equipment read, the user's Company User Permissions apply) lists them, and a piece of a legacy rented unit can
    still be taken out. The components grid and the unit actions offer only owned, non-unit equipment of the unit's
    company; the unit tick is read-only on equipment that is not owned.
  - **Impact:** permissions — none widened. Accounting — none. Data — none written. API — one new GET method.
  - **Rollback:** code only; nothing to undo in data.
- **Initial place of new equipment per company** (#42, WP-06; FR-116; PR #187). New field `initial_location` (Location) in
  Card Settings > Company settings. `card.transfer.current_location` returns it as the storage place of any equipment
  with no movement history (no assignment and no approved transport; this includes an existing equipment never moved,
  not only a new one), so the first transport shows it as From (row `from_location`,
  header `source_location`) and a move to that same place is refused as "already there". No place is hardcoded; empty
  (the default) keeps "storage without a place", as before.
  - **Impact:** permissions — the field is permission level 1 of Card Settings (Accounts Manager, System Manager
    write), like the other company fields. Accounting, data, API — none.
  - **Rollback:** code and schema; an older version ignores the column.

### Changed
- **Dead settings retired, not deleted** (FR-124, WP-08, FR-015, #50). Reason: four settings had no reader, so changing
  them did nothing. `auto_submit` and `notify_on_posting` (Card Settings) and `bank_cash_account` and `mode_of_payment`
  (Card Company Settings) are now hidden and read only with the description "Deprecated – not used" (Arabic in
  `card/locale/ar.po`); the two Card Settings entries are removed from `settings.py` `_DEFAULTS`. No reader was found for
  any of the four, so none was wired up. The account-company check of `CardSettings.validate` skips a retired (hidden,
  read only) account field, so an old value of another company stored there cannot block saving Card Settings while
  nobody can see the field to clear it. PR #198. Affected: `card_settings.json`, `card_company_settings.json`,
  `card_settings.py` (`validate`),
  `card/settings.py`, `docs/governance/SETTINGS-AND-CONSTANTS.md`; test `test_deprecated_settings.py` (fields hidden,
  no reader in the app code). Permissions: none changed (same permlevels). Accounting: none. Data: columns and stored
  values kept; no patch. API: the fields stay in the DocType and API reads; a write through the API is still stored but
  has no effect, as before. Rollback limits: code revert only (the fields show again).
- **CI: upgrade rehearsal on the current Production platform** (PR #192; refs #119, #120). The rehearsal now runs on
  frappe `v16.55.2` / erpnext `v16.54.0` (the Production platform of 2026-11-10; tags checked on GitHub) instead of
  16.51.1 / 16.50.0, and on every pull request: the path filter is removed because the job takes about 5 minutes
  and runs in parallel with the CARD unit tests (about 10-16 minutes), so no pull request waits longer, and Python
  code that migrate runs is rehearsed too. Files: `.github/workflows/upgrade-rehearsal.yml`,
  `.github/helper/upgrade_rehearsal.sh`, `docs/governance/HRMS-PARITY.md`. HRMS stays off the rehearsal site (CARD
  depends on frappe and erpnext only). Impact on permissions, accounting, data and the API: none. Rollback: revert
  the commit.
- **Project-tank diesel posts at project level** (D1, FR-100, Owner direction 2026-11-02). A Project Diesel Fill
  without equipment is now ONE Purchase Invoice line (its full amount, the project, no equipment) instead of one
  line per equipment split by operating hours; an hours-based split is an estimate, not a posting basis. Its cost
  center is the fill's own, else the project's (no assignment of any equipment; "Cost allocation needs review" when
  neither is usable). Direct fills (with equipment) are unchanged. The line description no longer says "estimated
  share". The GL equipment dimension therefore no longer includes tank diesel. Diesel reports and
  `get_card_diesel` keep their labelled estimates and are unchanged; the PI-item-based Equipment Consumption no
  longer includes tank diesel per equipment, while the Estimated reports still show the labelled estimate. The
  "Equipment Expenses Without Equipment" guard report no longer lists project-tank diesel lines (identified through
  the fill that points to the invoice) and counts them in a separate tile. Submitted invoices and posting logs are not
  touched. Tank diesel's cost center moves from the equipment assignment's to the fill's own or the project's, so
  cost-center and equipment-dimension reports around the release are not month-to-month comparable.
  **Rebuild open draft postings built before this release before submitting them.** Enforced (Owner decision
  2026-11-10): the builder now records its version (`"builder": 2`) in the GL Posting Log's `built_snapshot` JSON
  (not in the signature hash, so other drafts still match); `card.gl.integrity.check_built_signature` refuses the
  submit of a draft built by an earlier builder when it holds a project-tank fill ("Rebuild the posting from CARD
  before submitting it", Arabic translation in `ar.po`), also when an Accounts Manager accepted a correction on it.
  A pre-change draft without a project-tank fill submits as before. PR #163. Affected: `card/gl/posting.py`
  (`build_monthly_posting`, diesel loop, `fill_line_cost_center`), `card/gl/integrity.py` (`BUILDER_VERSION`,
  `stored_snapshot`, `check_builder_version`), guard report `equipment_expenses_without_equipment.py`. Impact:
  permissions none; accounting: the distribution of tank diesel moves to the project line (totals unchanged; no GL
  write by CARD); data: no patch, no schema change, existing logs and submitted invoices untouched; API none.
  Rollback: revert the commits; drafts built by the new builder keep one project-level tank line and the old code
  submits them as they are (rebuild them to get the old split).
- **Feature registry corrected (documentation only).** FR-073, FR-074, FR-075 (v4.1.0), FR-085, FR-086, FR-086b
  (v4.2.0), FR-087 (v4.2.1) and FR-088 (v4.2.2) were still *In review* / *In development* although merged and
  released; they are now Implemented with their pull requests, merge commits and releases. FR-038 names the
  transport cost-center checks of FR-091 and FR-093. Rows released in v4.3.0 to v4.4.3 no longer say "not
  deployed" (deployed 2026-11-09 per `DEPLOYMENTS.md`); v4.5.0 is released, not deployed.
  No row deleted. Impact: none. Rollback: revert the commit.
- **Move-day rule of a project → project transport, per company** (#43, #121, #122; WP-15; FR-117; PR #187). Owner wording in
  #43: "one effective date equal to arrival date" and "approval makes destination effective on arrival/effective
  date"; the open decision on #121/#122/#43: "on a project → project move, which project gets the move day?".
  - **Change:** new field `move_day_rule` in Card Settings > Company settings: "New assignment starts the day after the
    move" (default, the rule CARD always applied: the old project keeps the move day) or "New assignment starts on the
    move day" (the move day goes to the new project; the old assignment ends the day before). Each transport to a
    project records the rule of its company when it is saved and submitted (`Equipment Transport.move_day_rule`,
    read-only, not copied on amend, part of the cancel check), so a later change of the setting never changes how an
    approved move is applied or cancelled. Transports recorded before this change have no rule and keep the next-day
    behaviour. `card.transfer._apply_row_transfer`, `_written_by`, `check_cancel_allowed`. Card-day protection stays:
    under the move-day rule a submitted card day of the old project on the move day refuses the transport
    (`_refuse_dropped_card_days`), a machine that arrived on a project that day cannot leave it for another project the
    same day, and a submitted card day of the new project on or after the day its assignment starts refuses the cancel.
    First entries and moves to a workshop, storage or the supplier are unchanged.
  - **Impact:** permissions — none widened (the setting is permission level 1). Accounting — none directly; under the
    move-day rule the move day's card and cost belong to the new project. Data — none written on deploy. API — none.
  - **Rollback:** code and schema. A transport submitted under the move-day rule keeps assignments that end the day
    before the move; an older version cancels it only if the old assignment ends on the move date, so cancel such
    transports before a rollback or fix forward.
- **`is_unit_component` is derived from the units' component tables** (#42, WP-05; FR-057, FR-115; PR #187).
  - **Reason:** the flag was a manual tick, so a piece could carry its own monthly card while its unit's card billed
    the same days (FR-057 open point).
  - **Change:** the field is read-only and maintained by the server: ticked while a unit's component row lists the
    equipment with no To date (`sync_unit_component_flags`, on the unit's save and delete and on a component row
    inserted or saved on its own; a comment records each change; `move_component` syncs once after both units are
    saved). A save never writes it. The monthly card refuses working hours of a piece on a day inside a component
    period of any unit (`CardMonthlyCard._refuse_unit_component_days`; 0-hour rows pass, as in
    `validate_card_days`), and `get_card_context` no longer offers those days to the form. A piece no unit lists but
    whose flag was ticked before still takes no card at all. `resync_unit_component_flag` (`methods=["POST"]`, Card
    Manager level: the flag's permission level 1) sets one equipment to its derived value.
  - **Patch `card.patches.v4_6_0.derive_unit_component_flag`:** writes the flag only where it is unambiguous (the
    equipment is listed in a unit's component table: ticked when a row is open, cleared when every row is closed);
    keeps a ticked flag on equipment no unit lists (ambiguous: the unit's table may never have been filled in); lists
    those and every rented unit or rented component in one Error Log entry ("CARD unit records to review (#42)").
    Only the flag column is written (no modified date, no Version). Idempotent: a second run writes nothing.
  - **Impact:** permissions — none widened. Accounting — a piece can carry its own card for days outside its unit
    periods (before: refused for the whole time the tick was set); a listed piece that had no tick now takes no card
    for its unit days. Data — the patch above. API — one new POST method.
  - **Rollback:** an older version reads the flag as a manual tick again; the values the patch wrote stay and are
    correct for the component tables.

### Fixed
- **Diesel fill: a rejected fill returned to review re-checks its meter photos** (FR-085, PR #165). A rejected fill does not
  hold its photo, so a corrected fill may reuse it. Moving the rejected fill back to Draft or Needs Review did not check
  the photos again (the check ran only when a photo or the company changed), so two live fills could prove one photo
  and count the same litres twice. `ProjectDieselFill._check_photos` now also runs when the stored review status was
  Rejected and the new one is not; the save is refused while another live fill uses the photo. Tests:
  `card/tests/test_diesel_session_evidence.py` (2 new). Impact: no permission, schema, data or API change; no
  accounting effect (fills post only after approval). Rollback: revert the commit.

### Documentation
- **README rewritten** (PR #136). New "How CARD works" section with a flow diagram and five steps in order
  (equipment, transport, project assignment, monthly card, daily hours), in English with an Arabic summary.
  Grouped badges (CI, Linters, CodeQL, Codecov, release, license, platform), a screenshots gallery of the
  main pages (CARD v4.1.2, fictional test data, new files in `.github/images/`), a table of the CI
  workflows, the report count corrected to 19, and the Features section brought up to v4.5.0 (settlement,
  posting integrity, transport cost responsibility, equipment financial privacy). Requested by the owner. Documentation only: no change to
  code, permissions, accounting, data or the API. Rollback: revert the commit.
- **No user impact (listed for completeness):** #136 is the README rewrite above; #148 records the v4.4.2, v4.4.3 and platform-update deployments in
  `docs/releases/DEPLOYMENTS.md`; #149 bumps `actions/upload-artifact` from 4 to 7 in the upgrade rehearsal
  workflow; #166 raises the build requirement to `flit_core >=4.2.0,<5`; #204 syncs the feature registry with the
  merged pull requests. Impact on permissions, accounting, data and the API: none. Rollback: revert the commit.

### Security
- **Reviewer is not the approver on equipment needs** (FR-121, PR #189; refs #125, #51; FR-005 open point).
  - **Reason:** reviewer and approver of an Equipment Needs Review were separated by role only; one user holding
    both roles could review, edit or submit a review and then approve it.
  - **Change:** Equipment Needs Review records on the server who submitted it (`submitted_by`, new read-only field,
    set in `before_submit`) and every user who saved the draft (`edited_by`, new hidden field, from the stored value
    as in `EquipmentTransport._record_editor`); neither can be set by the client. `card.materials.approve_review`
    (the only approve entry point) refuses with a PermissionError every preparer (`review_preparers`): the reviewer
    (`supervisor`, or the owner of a legacy review without one), the submitter and every recorded editor. No role
    is exempt: Administrator and System Manager are refused like anyone else. The form hides Approve from them.
    Enforced by default (FR-005 already called for it).
  - **Impact:** permissions — narrower: whoever prepared a review cannot approve it; another Card Manager (or
    System Manager) approves it. Accounting none (approval still makes draft Material Requests only). Data — two
    new columns, empty on existing reviews (a legacy pending review falls back to its supervisor or owner); no
    record is changed, an already approved review stays approved. API — `approve_review` can now raise
    PermissionError. Three new Arabic strings.
  - **Rollback:** revert the commit; an older version ignores the two columns.
- **Attachment validation and privacy** (H-CARD-1, H-CARD-2; FR-099; PR #162).
  - **Reason:** meter photos, the custody receipt, fitment evidence, the transport authorization document and the Card
    Equipment registration / inspection / insurance / TUV files accepted any bytes under any name, and the transport
    document and the equipment files could be a public file or a file of another record.
  - **Change:** a shared validator (`card/attachment_validator.py`: `check_attachment_content`, `require_record_file`,
    `claim_file`) accepts only JPEG, PNG, WebP or PDF, detected by content (the file name must agree), up to 10 MB;
    an image must decode and stay at or below 50 megapixels (checked from the header before decoding; Pillow's
    decompression-bomb warning is an error); meter photos accept images only. Bytes are read through the File API
    (`File.get_content(encodings=())`). Used by `ProjectDieselFill._check_photos`, `EmployeeToolCustody` (signed
    receipt), `CardEquipmentPart` (fitment evidence), `equipment_transport._billing_values` (authorization document)
    and `CardEquipment.validate_document_files`. It runs only when a file is new or changed (not on a company change,
    not when an amendment keeps the amended record's photo or receipt), so evidence saved earlier stays valid. The
    transport document and the four equipment document files must be private files of their own record; the user's
    own unattached upload is claimed by the record on save. The old "any readable File with this URL" check is
    removed. The four equipment document fields are `no_copy` (Duplicate no longer copies them).
  - **Impact:** permissions and API: stricter; a save with a non-allowed, oversize, undecodable, public or another
    record's file is refused. Data: no patch, nothing changed or deleted; files already stored as public stay public
    until a separate owner decision; unchanged legacy values are not re-checked. Schema: `no_copy` on four Card
    Equipment fields (DocType JSON, applied by `bench migrate`). Accounting: none.
  - **Known limits** (accepted by the owner, review of PR #162): HEIC photos are refused (Pillow has no decoder);
    save them as JPEG first. A financial re-decision that keeps a transport's existing authorization document is
    refused when that document is an older unattached upload: the accountant uploads it again. When the same user
    saves two records at the same time with one unattached upload, only the first record claims the file; the
    second keeps a link to a file attached to the first.
  - **Translations:** the eleven new messages of `card/attachment_validator.py` are translated in
    `card/locale/ar.po` (and listed in `main.pot`).
  - **Convention:** an Attach / Attach Image field that holds evidence or a document is validated in its controller
    with `card.attachment_validator` when the value is new or changed.
  - **Rollback:** revert the merge of PR #162 and migrate (the `no_copy` flags return); nothing to undo in data. File
    rows claimed by a record stay attached to it (they are that record's own files).
- **Read endpoints GET-only and diesel fill company permission** (H-CARD-3, H-CARD-4; FR-098; PR #161).
  - **Reason:** a whitelisted function without `methods=` answers GET, POST, PUT and DELETE, and Frappe checks CSRF
    for the last three only; read handlers should answer GET. Project Diesel Fill had no record-level company check.
  - **Change:** `card.api.party_figures`, `card_suppliers_query`, `card_customers_query`, `report_defaults`,
    `card.diesel.get_card_diesel` and `card_equipment.get_shift_heatmap` declare `methods=["GET"]`;
    `card_project_options` and `card_company_options` declare `methods=["GET", "POST"]` (read-only; the Autocomplete
    control posts). Their direct Desk callers pass `type: "GET"`. Project Diesel Fill gets a `has_permission` hook
    (`project_diesel_fill.has_diesel_fill_permission`): the company sent and the stored company must both be in the
    user's permitted companies, the same pattern as Card Monthly Card and Equipment Transport. Frappe 16 consults a
    DocShare after a controller denial, so a DocShare `validate` hook (`deny_cross_company_share`) refuses sharing a
    fill with a user outside its company, or with everyone. Every `@frappe.whitelist` in CARD now declares `methods=`
    (re-checked after the merge of v4.5.0, including `statement_pdf.download_pdf` and
    `journal_link.link_accrual_journal`, both POST). The two new share refusal messages are translated in
    `card/locale/ar.po` (and listed in `main.pot`).
  - **Impact:** permissions — narrowed only (cross-company read, write and share of a fill refused; unrestricted users,
    System Manager and Administrator unchanged). API — the six GET-only functions refuse POST, PUT and DELETE; CARD
    Mobile calls none of them. Accounting, data, schema — none. No patch.
  - **Rollback:** revert the merge of PR #161; nothing to undo in data. Shares refused while it ran were never created.

### Migration
- `bench migrate` runs three new `post_model_sync` patches, each idempotent (a second run writes nothing):
  `card.patches.v4_6_0.derive_unit_component_flag` (writes `is_unit_component` only where a unit's component table
  gives an unambiguous value; lists the rest in one Error Log entry), `card.patches.v4_6_0.seed_stop_reasons` (three
  non-billable Card Stop Reasons per company that has cards) and `card.patches.v4_7_0.seed_diesel_price_schedule`
  (one Card Diesel Price row per company with a diesel price, same price).
- Schema: new DocTypes Card Stop Reason and Card Diesel Price; new columns on Card Company Settings, Card Equipment,
  Card Monthly Card, Card Monthly Card Day, Card Settings, Equipment Needs Review, Equipment Transport and Project
  Diesel Fill; `no_copy` on four Card Equipment document fields; four settings hidden. Migrate also adds four reports,
  the page `card-monthly-posting`, the Dashboard Chart Source Card Monthly Values and re-imports the workspace
  fixtures. It writes no GL entry, card amount, day row, fill price or transport.
- Manual, not done by migrate (separate approval): the Card Equipment accounting dimension
  (`bench --site <site> execute card.dimension.ensure_card_equipment_dimension`), the per-company settings and the
  internal rates. Rebuild open CARD draft postings that hold a project-tank fill before submitting them.
- Rollback: the last recorded version on Production is v4.4.3. Its code runs on the 4.6.0 database (it ignores the new columns and
  tables), but a code rollback does not remove the columns, the two tables and their seeded rows, the patch-written
  component flags or the cancel reasons and comments. Prepare it as described in
  [docs/releases/v4.6.0.md](docs/releases/v4.6.0.md#126-rollback-plan) (other-party transports, move-day transports,
  `diesel_unit_price`, v4.5.0 journal links); a database restore only when it loses no Production transaction.

### Known limitations
- Default-on behaviour changes (owner decisions): GET-only read functions, stricter attachments (HEIC refused),
  owned-only units, reviewer not approver, mandatory cancel reason (Workflow cancel action, List view bulk cancel and
  "cancel all linked documents" refused for the three doctypes), `diesel_unit_price` read-only once a company has a
  schedule, older drafts with a project-tank fill refused on submit until rebuilt.
- Equipment Partial Margin and Equipment Maintenance Cost need the Card Equipment dimension (missing on Production per
  records). The stop-reason seed covers companies with cards at migrate time only; `min_hours` is not read. Project
  Diesel Fill has no equipment-status guard yet (PR #200). Card Settings exposes every company's schedule rows to
  level-1 readers. Meter extraction is off by default and needs an IP-literal worker URL. The posting page is not on
  a workspace sidebar; Accounts User read of GL Posting Log is an open owner decision. Details per pull request:
  [docs/releases/v4.6.0.md](docs/releases/v4.6.0.md#10-known-limitations--verified).

## [4.5.0] — 2026-11-09

Minor release on top of v4.4.3 (PR #182): settlement phase 1. An accountant links an existing supplier accrual
Journal Entry to the monthly cards it recognised, so CARD never invoices them again, and the new read-only Card
Settlement Status report shows paid and remaining per card from the ledger. No patch, no schema change, no GL write;
one new POST API method and one new report. Accounting stays disabled unless the site enables it.

### Added
- **Settlement phase 1: link a supplier accrual Journal Entry to its cards; Card Settlement Status report** (owner
  decisions 2026-11-09, Q2/Q3/Q8).
  - **Reason:** supplier cards recognised by hand with a Journal Entry (expense debit, supplier credit) showed as "not
    invoiced through CARD", and the monthly posting would have invoiced them a second time.
  - **Change:** `card.gl.journal_link.link_accrual_journal` (`methods=["POST"]`, accountant roles, read and submit right
    on the Journal Entry) records a Linked GL Posting Log of type Journal Entry for submitted supplier cards of the
    same company and supplier, when the entry is an ordinary journal entry (no opening entry, no row against
    another document) that credits exactly that supplier, and its credit less its tax rows equals the cards' net
    (a difference only with an accepted reason). The cards are reserved: the monthly posting and every other link skip
    them, and the statements count them as recognised (`card.reconciliation.cards_invoiced`). Cancelling the Journal
    Entry frees them (`Journal Entry` `before_cancel`). New read-only report **Card Settlement Status** (System Manager,
    Accounts Manager; ledger access required): per card the recognising document, the card's share, paid, credit notes and
    remaining from the Payment Ledger Entry (the user's card permissions apply), allocated oldest first, a
    "ledger entry not found" status instead of a settled one, and the party's payments not allocated to a document
    up to the end date.
  - **Impact:** permissions — none widened (new report for accounting roles only). Accounting — nothing is posted,
    created or changed in ERPNext; no GL write. Data — a GL Posting Log row per link; the card's `posted` and
    `gl_posting` fields. Schema — none (the Journal Entry option already existed). API — one new POST method.
  - **Rollback:** an older version ignores Journal Entry logs: the cards count as not invoiced again and the monthly
    posting would build them; cancel or keep accounting disabled until the link is supported.

## [4.4.3] — 2026-11-09

Patch release on top of v4.4.2 (PR #180): the PDF button of the Equipment Supplier Statement renders with the
Frappe Chrome PDF generator on one A4 portrait page, and the statement font is no longer replaced by a site print
style. No patch, no DocType or schema change, no change to permissions or accounting; one new POST API method.

### Changed
- **CI: the PR title check runs on `pull_request`** (owner, 2026-11-09). GitHub blocks `pull_request_target` in public
  repositories by default (enforced from 2026-12-02; a brownout on 2026-11-09 stopped the check). The check only reads
  the title, so the read-only `pull_request` token is enough. No change to the app, permissions or data.

### Fixed
- **Arabic messages of the statement PDF**: the three new messages of `statement_pdf.py` are translated (commit
  `5c63b8d`).
- **Equipment Supplier Statement PDF and print** (owner, 2026-11-09).
  - **Reason:** the report PDF button used the standard wkhtmltopdf path, which misshapes the Arabic alef after a
    joining letter ("حساب", "الصافي"). A site print style can set every print font with `!important`, so the browser
    print showed another font. In landscape, the signatures moved to a second page.
  - **Change:** the PDF action of this report only posts the filters to the new
    `card.card.report.equipment_supplier_statement.statement_pdf.download_pdf` (`methods=["POST"]`). The server runs
    the report with the user's permissions (report access, print permission on Card Monthly Card, company check),
    builds the page itself with the CSS of the print template, and renders it with the Frappe Chrome PDF generator
    (`frappe.utils.pdf.get_chrome_pdf`). The endpoint never accepts HTML from the browser. Other reports keep the
    standard PDF. The template font rule is `!important` and more specific than `.print-format *`; the site print
    style is not changed. The page is A4 portrait; the signatures and the issued-by line stay together on one level.
  - **Impact:** permissions — none widened (same rights as running and printing the report). Accounting, data, schema
    — none. API — one new POST method. An Access Log row is written for each PDF, as for the standard report PDF.
  - **Rollback:** a v4.4.2 image restores the wkhtmltopdf PDF; the A4 print format needs the forced re-import of the
    v4.4.2 file (`import_file_by_path` with `force`).

## [4.4.2] — 2026-11-09

Patch release on top of v4.4.1 (PR #178): the A4 supplier statement prints every card of the period and totals
from the cards only. No patch, no DocType or schema change, no change to permissions, accounting, data or the API.

### Changed
- **Equipment Supplier Statement A4: every card, card totals and full period dates** (FR-089; PR #178, commit
  `6a16f52`; Owner requests 2026-11-09, after the v4.4.1 check showed a supplier with un-invoiced cards printing
  all-zero ledger totals; branch `fix/statement-totals-card-net`). The print lists every row of the period:
  project, equipment (sub-heading) and every card with its shift, numbered, whatever their count. The totals come
  from the cards only: cards net for the period and, when positive, the work done not yet invoiced through CARD
  (before VAT; no VAT is computed). The ledger lines (opening, invoices, payments, closing) are no longer printed
  and no footnote is printed (the server note still prints only when the period has no rows). A last line reads
  "Issued by the electronic system of <company>" (the company comes from the filter; nothing hard-coded). The
  period prints as full dates (first day of the start month to the last day of the end month), as the report
  computes it. Font: Noto Sans Arabic (owner 2026-11-09) — the installed font first (server PDF), the app's
  bundled copy (`/assets/card/fonts`) as a fallback for browsers without it; the CARD document prints already use
  it. Files: `equipment_supplier_statement.html`, `equipment_supplier_statement_a4.json` (`modified` bumped),
  `card/locale/ar.po`, `card/locale/main.pot` (new CARD msgids "Cards net for the period", "Work done not yet
  invoiced (before VAT)", "Issued by the electronic system of {0}"), `card/tests/test_supplier_statement_print.py`.
  The report code (`equipment_supplier_statement.py`, which already sends the `net_cards` and `not_invoiced`
  summary keys) is unchanged. Impact: display only; no change to permissions, accounting, data or the API.

### Migration

- **Patches:** none. `card/patches.txt` is unchanged; `bench migrate` runs no CARD data patch.
- **DocType / schema:** no change. No new column, field level, role or DocPerm.
- **Records synced by `bench migrate`:** only the standard Print Format `Equipment Supplier Statement A4` (file
  `modified` 2026-11-09 23:00, newer than the v4.4.1 row). The other print formats and the fixture are unchanged.
- **What migrate does not write:** no card, transport, fill, receipt, posting, GL Posting Log or settings value;
  no GL entry; no role or permission change.
- **Code:** restart the web and background workers after the update (normal for an image deploy); compile the
  CARD translations (`ar`) into the image as before, or the new labels print in English.
- **Rollback:** last stable version v4.4.1 (runs on Production since 2026-11-09). v4.4.1 code runs on the v4.4.2
  database (no schema change). A plain migrate does **not** restore the v4.4.1 A4 format (its file is older than
  the row): re-import it from the v4.4.1 file with `force` (steps on the v4.4.2 release page).

### Known limitations

- Published ≠ deployed: deployment of 4.4.2 to any site is a separate, site-verified fact.
- The PDF button of the A4 supplier statement (a Script Report print) still uses frappe `report_to_pdf`, which
  always renders with wkhtmltopdf, so its PDF can still break Arabic letter joining; use the browser Print of
  the report, which uses the installed or bundled Noto Sans Arabic.
- The printed totals no longer show the supplier's ledger balance (opening, invoices, payments, closing); the
  screen report and the ERPNext ledger keep it. "Work done not yet invoiced" is before VAT; no VAT is computed.
- A period with many cards prints on several A4 pages; a print of a real long period is not part of the release
  evidence.

## [4.4.1] — 2026-11-09

Patch release on top of v4.4.0 (PR #175): display fixes found in the v4.4.0 production check. The CARD document
prints use frappe's Chrome PDF generator, because wkhtmltopdf broke Arabic letter joining in their PDF, and the
A4 supplier statement prints a short statement of totals. No patch, no DocType or schema change, no change to
permissions, accounting, data or the API (the report summary items gain an added `key` field).

### Fixed
- **CARD document prints: Arabic letter joining in the PDF** (FR-055, FR-045; PR #175, merge `beca0df`; Owner
  request 2026-11-09; branch `feat/supplier-statement-simple-totals`). `pdf_generator` of
  `Card Monthly Card Print`, `Equipment Transport Print`, `Project Diesel Fill Print`, `Tool Handover Receipt`
  and the fixture `كارت تشغيل شهري` changes from `wkhtmltopdf` to `chrome`: the v4.4.0 deployment check found
  wkhtmltopdf breaking Arabic letter joining (alef after a joining letter), while the Chrome generator printed
  Arabic correctly on the same site. Report prints (the PDF button of the A4 supplier statement) still go
  through frappe's `report_to_pdf`, which always uses wkhtmltopdf (see **Known limitations**); their browser
  Print is unaffected. Files: the four print format JSON files and `card/fixtures/print_format.json`
  (`modified` bumped), `card/tests/test_print_formats.py` (every CARD Jinja document print uses `chrome`).
  Impact: display only; no permission, accounting, data or API change.

### Changed
- **Equipment Supplier Statement A4: short totals** (FR-089; PR #175, merge `beca0df`; Owner request
  2026-11-09). The printed totals keep only opening balance + period charges (incl. VAT) − payments = closing
  balance (with ledger access), the card net (without), or equipment / days / hours (owned equipment). The
  reconciliation figures (accrual vs. invoiced through Card, invoices outside Card) and the reconciliation notes
  stay on the screen report and are no longer printed (the server note prints only when there are no rows). The
  report summary items carry a stable `key` so the print picks them whatever the language. The closing balance
  is now rounded from the rounded opening, charges and payments so the printed lines add up to the cent. New
  CARD msgid "Period charges (incl. VAT)"; "Payments" uses the existing erpnext translation. Files:
  `equipment_supplier_statement.py` / `.html`, `equipment_supplier_statement_a4.json` (`modified` bumped),
  `card/locale/ar.po`, `card/locale/main.pot`, `card/tests/test_report_access.py`,
  `card/tests/test_supplier_statement_print.py`. Impact: display only; no permission, accounting, data or API
  change (the summary `key` is an added field; no stored data).

### Migration

- **Patches:** none. `card/patches.txt` is unchanged; `bench migrate` runs no CARD data patch.
- **DocType / schema:** no change. No new column, field level, role or DocPerm.
- **Records synced by `bench migrate`:** the five standard Print Formats `Card Monthly Card Print`,
  `Equipment Transport Print`, `Project Diesel Fill Print`, `Tool Handover Receipt` and
  `Equipment Supplier Statement A4` (file `modified` 2026-11-09 16:10, newer than the v4.4.0 rows), and the
  Print Format fixture `كارت تشغيل شهري` (fixtures are re-imported with `force` on every migrate).
- **What migrate does not write:** no card, transport, fill, receipt, posting, GL Posting Log or settings value;
  no GL entry; no role or permission change.
- **Chrome PDF generator:** the four document formats and the fixture need frappe's Chrome PDF generator to work
  on the site. On Production a standard Sales Invoice printed correctly with the Chrome generator during the
  v4.4.0 check (2026-11-09) (Partially Verified); print each CARD document format once after the deploy.
- **Code:** restart the web and background workers after the update (normal for an image deploy); compile the
  CARD translations (`ar`) into the image as before, or the new label prints in English.
- **Rollback:** last stable version v4.4.0. v4.4.0 code runs on the v4.4.1 database (no schema change; the extra
  summary `key` is unused). A plain migrate does **not** restore the v4.4.0 standard print formats (their files
  are older than the rows): re-import the five from the v4.4.0 files with `force` (steps on the v4.4.1 release
  page). The fixture returns to its v4.4.0 content on that migrate.

### Known limitations

- Published ≠ deployed: deployment of 4.4.1 to any site is a separate, site-verified fact.
- The PDF button of the A4 supplier statement (a Script Report print) still uses frappe `report_to_pdf`, which
  always renders with wkhtmltopdf, so its PDF can still break Arabic letter joining; use the browser Print of
  the report instead.
- The Chrome generator on CARD prints of a real site is checked only through a standard Sales Invoice; a printed
  PDF of each CARD format after the deploy is not part of the release evidence.

## [4.4.0] — 2026-11-09

Minor release on top of v4.3.0: the six CARD print formats (the five document prints and the A4 supplier
statement) take the owner-approved standard Frappe print style, print in the print language with its page
direction, and the supplier statement hides empty Additions/Deductions columns. New Jinja method
`card.print_utils.card_print_is_rtl`. Backward compatible; no patch, no DocType or schema change, no change to
permissions, accounting, data or the API.

### Improved
- **CARD print formats: standard print style and the print language** (FR-055, FR-045, FR-083; PR #172, merge
  `e1cc2c4`, with fix `de3643d`; Owner request 2026-11-09; branch `feat/card-prints-standard-style`). The five CARD document print formats, `Card Monthly Card Print`, the
  fixture `كارت تشغيل شهري` (name unchanged), `Equipment Transport Print`, `Project Diesel Fill Print` and
  `Tool Handover Receipt`, now use the owner-approved SDCE print design of the Equipment Supplier Statement:
  the standard Frappe print look with the Frappe v16 print greys as literal colours (text #171717, labels
  #7c7c7c, table header #f3f3f3, borders #d1d8dd, heading underline #aaa; no navy band, coloured boxes,
  CSS variables or remote fonts, so the wkhtmltopdf PDF keeps them). Company name above the title, document
  details as label/value lines, row tables with a grey header and centred cells (text follows the page
  direction, numbers read left to right and are right-aligned, dates and counts centred), the totals as
  label/value lines at the end side of the page with the net or grand figure last and bold, signature lines
  at the bottom. The monthly card shows its additions/deductions, card totals and the settlement of each
  billed side in three columns so a sub-rental card with adjustments still fits one A4 page; the transport
  print lists its equipment with their cost shares; the tool receipt lists the tool, quantity and serial
  number. The page direction follows the print language, read at render time by the new Jinja method
  `card.print_utils.card_print_is_rtl` (frappe `is_rtl()` plus Urdu, as CARD Mobile does; `hooks.py` jinja), and every fixed text is translated
  (25 new CARD msgids in `ar.po` / `main.pot`, CARD-specific where frappe or erpnext translate the generic
  word differently, e.g. "Card totals", "Amount summary"); stored Arabic option values (shift, ownership,
  direction, rate type, day status, adjustment type) print through the existing `en.po` entries, the weekday
  from the date in the print language. Business logic unchanged: which blocks and sides print, the
  supplier/customer sums and the nets are the same; every data value stays escaped (the fixture now escapes
  its values too). Wkhtmltopdf geometry fixes are kept (`.print-format` override, `text-rendering: auto`, no
  rowspan, one font weight per cell). The status of a cancelled transport or diesel fill prints as
  "(Cancelled)" / "(ملغي)" and a draft as "(مسودة)" (core translated "Draft" as a project). Tests:
  `test_print_formats.py` renders under Arabic (labels unchanged) with the new totals markup, plus one test
  for the English print (`dir="ltr"`, English labels, the same amounts) and Urdu (`rtl`); the class
  compiles Card's ar catalogue into a temporary folder so the Arabic assertions do not depend on a stale
  bench catalogue. The fixture's `default_print_language` (was `en`) is cleared so it prints in the user's
  language like the other formats; the Friday row is now taken from the date. Files: the four print format JSON
  files (`modified` bumped so `bench migrate` re-syncs them), `card/fixtures/print_format.json`,
  `card/locale/ar.po`, `card/locale/main.pot`, `card/tests/test_print_formats.py`, `card/print_utils.py`,
  `card/hooks.py`. Impact: display only; no
  change to permissions, accounting, data or the API. Rollback: not by `bench migrate` alone (the older format files
  are not re-imported); see **Migration → Rollback**. No data to restore. Fix `de3643d`: the Friday row condition
  is parenthesised (Jinja refused a bare conditional expression in an `{% if %}` test; seen in the upgrade
  rehearsal) and a new test compiles every CARD Jinja print format.
- **Equipment Supplier Statement A4: new print style** (FR-089; PR #171, merge `22ae3e6`, with fix `e52d43f`;
  Owner request 2026-11-09). Looks like a
  standard Frappe print: colours and borders follow Frappe v16 `templates/styles/standard.css` and
  the espresso gray scale (text #171717, labels #7c7c7c, table header #f3f3f3, borders #d1d8dd,
  heading underline #aaa). Company name above the title, the statement details (company, type,
  supplier, from, to, issue date) as label/value lines, project rows and the grand total in bold.
  The print sets its own text direction from the user's language (`frappe.utils.is_rtl()`, as the
  report print page does): text cells follow it, numbers read left to right and are right-aligned
  so the decimals line up, dates, counts and the row number are centred, cells are vertically
  centred.
  The summary figures moved below the rows as a "Totals" table (الإجماليات; CARD-only msgid
  "Statement totals", so the generic frappe "Totals" translation is not overridden), placed right under the last (amount) columns, at the end side
  of the page as in a standard invoice. The print no longer shows the equipment number, rate type or rate
  columns (the screen report keeps them); the remaining widths fill the A4 landscape width.
  The Additions and Deductions columns print only when some row has a value; the other columns
  share the freed width and the Totals table follows the width of the amount columns. Everything
  the template writes is translated into the user's language, including the statement type (the
  filter stores the Arabic option value; it now prints as "Supplier" / new msgid "Owned
  equipment"). Names in the data (company, supplier, project, equipment, card) print as stored.
  Files: `equipment_supplier_statement.html` and the `Equipment Supplier Statement A4` Print Format
  (`modified` bumped so `bench migrate` re-syncs it). Same data, filters and escaping; literal
  colours (no CSS variables, no remote font) so the wkhtmltopdf PDF keeps them; font Cairo when
  installed, else the bundled Noto Sans Arabic. The logo comes from the Letter Head chosen in the
  print dialog (nothing company-specific is hard-coded). Impact: none on permissions, accounting,
  data or the API. Rollback: not by `bench migrate` alone (the
  older format file is not re-imported); see **Migration → Rollback**. No data to restore.

### Migration

- **Patches:** none. `card/patches.txt` is unchanged since v4.2.2; `bench migrate` runs no CARD data patch.
- **DocType / schema:** no change. No new column, field level, role or DocPerm.
- **Records synced by `bench migrate`:** the five standard Print Formats `Card Monthly Card Print`,
  `Equipment Transport Print`, `Project Diesel Fill Print`, `Tool Handover Receipt` (file `modified`
  2026-11-09 14:00) and `Equipment Supplier Statement A4` (2026-11-09 13:30), re-imported because their file is
  newer than the database row; the Print Format fixture `كارت تشغيل شهري` (html/css replaced,
  `default_print_language` cleared from `en`; fixtures are re-imported on every migrate).
- **What migrate does not write:** no card, transport, fill, receipt, posting, GL Posting Log or settings value;
  no GL entry; no role or permission change.
- **Code:** `hooks.py` adds the Jinja method `card.print_utils.card_print_is_rtl`; restart the web and background
  workers after the update (normal for an image deploy). Compile the CARD translations (`ar`) into the image as in
  previous deployments, or the Arabic print shows the English labels.
- **Rollback:** see the v4.4.0 release page. Last stable version: v4.3.0. v4.3.0 code runs on the v4.4.0
  database (no schema or data change). Checking out v4.3.0 and running `bench migrate` does **not** restore the
  v4.3.0 standard print formats: frappe re-imports a standard document only when its file `modified` is newer
  than the database row, and the v4.3.0 files are older. The four restyled DocType formats call
  `card_print_is_rtl()`, which v4.3.0 does not register, so they fail to render after a code-only rollback until
  the v4.3.0 formats are re-imported with `force` (steps on the release page). The fixture returns to its v4.3.0
  content on that migrate (fixtures are imported with `force`).

### Known limitations

- Published ≠ deployed: deployment of 4.4.0 to any site is a separate, site-verified fact.
- The print look was checked by template tests and a Jinja compile test in CI; a printed PDF from a real site
  (wkhtmltopdf, A4 fit of a sub-rental card with adjustments) is not part of the release evidence.
- Names stored in the data (company, supplier, project, equipment, card, Data fields) print as stored, so an
  English print can still show Arabic names.
- A4 supplier statement: Landscape must still be chosen in the PDF dialog.
- In a language without a CARD catalogue the CARD-specific labels print in English.

## [4.3.0] — 2026-11-09

Minor release on top of v4.2.2: posting integrity and project/equipment cost allocation for CARD postings,
transport cost responsibility, three read-only reconciliation and review reports, Card Equipment financial
privacy, a night-shift customer rate, an A4 supplier statement, and the first version compatible with the ERPNext
v16.54.0+ portal catalog / Company Restriction (shown by CI). Breaking changes are listed under **Migration**.

### Security
- **Card Equipment financial privacy** (FR-096, PR #156, Owner decision 2026-10-31). The Asset purchase value (a read-only
  copy of the Asset's `net_purchase_amount`), the internal hourly rate, the Asset cost center and the equipment's own
  cost center (filled from the Asset) were readable by every reader of the equipment, including Card User and Card
  Supervisor, who have no Asset read; the supplier's hourly rate (`approved_hourly_rate`) was readable by Card
  Supervisor. These four fields move to permlevel 2, read by System Manager, Card Manager and Accounts Manager (System
  Manager and Card Manager keep editing them); `approved_hourly_rate` moves to permlevel 1 with the supplier rate it is
  computed from. Frappe applies these levels to the form, the REST API, list and report queries and their exports.
  The change history (Version) reaches every reader of a document at any level, so new Versions of Card Equipment
  keep who changed a field above level 0 and when, but not its values (`card.field_privacy`, a Version
  `before_insert` hook). Existing history holds none of the financial values on Production (checked). Nothing is
  deleted: the fields, their values and the columns stay; the server-side code that reads them is unchanged.
  Impact: permissions narrowed (no role gains access; Card User can no longer read or set the equipment cost center),
  no schema or data change, no accounting change. Rollback: revert the commit and migrate; the fields return to their
  former levels.
- **Asset prefill follows the equipment's field levels** (FR-097, PR #157, Owner decision 2026-10-31, after FR-096). The
  values CARD sends to the equipment form from a chosen Asset (`card.api.get_asset_prefill`, and the prefilled form
  that `card.api.create_equipment_from_asset` returns when something is still missing) included the Asset's cost
  center for any user who may read the Asset, also when the user may not read the equipment's cost center
  (permlevel 2). Both responses now hold only the Card Equipment fields the user may read (Frappe's permitted fields
  for the user). Authorized users (System Manager, Card Manager, Accounts Manager) still receive the cost center; what
  is saved is unchanged (the Asset cost center and purchase value are still copied onto the record on save). Impact:
  API responses narrowed, no permission, schema, data or accounting change. Rollback: revert the commit.

### Added
- **Night-shift customer rate on Card Equipment** (FR-109, PR #167, Owner decision 2026-11-08). A machine rented to a customer
  can carry a different price per shift (for example a crusher rented at one monthly price for the day shift and a
  lower one for the night shift, both on 26 days x 10 hours). Card Equipment gets an optional field
  `customer_rate_night` (Currency, non-negative, permlevel 1 like `customer_rate`, shown only for the customer-billing
  directions, tracked as a commercial field). A night-shift Card Monthly Card (`shift = ليلي`) of a customer-billing
  equipment mirrors this rate into its `customer_rate` (same basis `customer_rate_type`); a day-shift card, and a
  night card of an equipment without a night rate (empty or zero), keep the customer rate exactly as before.
  Submitted cards keep their stored values. Affected: `card_equipment.json/.py`, `card_monthly_card.py`
  (`before_validate` mirror), `card_monthly_card.js` (the form shows the night rate before save, display only), `card/constants.py` (`SHIFT_DAY`, `SHIFT_NIGHT`), `card/locale/ar.po`;
  tests `card/tests/test_shift_customer_rate.py` (8). Impact: one new nullable column; no permission widening; no
  accounting change (CARD writes no GL entries; the customer amount feeds the existing Sales Invoice flow); no API
  change. Rollback: revert the commit and migrate; the column stays in the database unused (Frappe does not drop
  columns), and draft night cards re-mirror the customer rate on their next save.
- **Equipment Meter Reconciliation report** (FR-094, PR #155, maintenance plan R1, 2026-10-31). A read-only Script Report
  (Card Manager, Accounts Manager, System Manager; the user's roles must also read Card Equipment, Card Monthly Card
  and Asset — on a standard site Asset is read by Accounts User, so a user needs both) that
  compares, per machine, the hour-meter readings recorded elsewhere on the site — the legacy fuelling log of another
  app when that DocType exists and the user may read it, and the hour-meter fields an Asset may carry — with the
  operating hours of CARD's submitted monthly cards over the same period. Meter readings are cumulative: only the
  differences between consecutive plausible readings count as hours. Each reading is checked: invalid, duplicate,
  backward, meter reset, impossible jump, and a "hours run" equal to the whole meter (ignored). It also flags a
  possible identity conflict between an Asset ID and its own name or item, Asset meter fields that disagree with the
  last plausible reading, and CARD hours that differ from the meter hours beyond a tolerance. It shows the kept
  maintenance policy (alert at 250 hours, oil change at 300) and sets no maintenance baseline: a baseline needs a
  verified reading and verified maintenance history.
  Impact: read-only (no write, link, post or change of any kind, also not to the other app's data), no schema
  change, no new role or permission, no dependency on another app (its DocType is looked up at run time), a sidebar
  link under Card Reports, Arabic strings. Rollback: revert the commit.
- **Asset Mapping Review report and minimum-input Create from Asset** (FR-095, PR #155, maintenance plan M1, 2026-10-31).
  A read-only Script Report (Card Manager, Accounts Manager, System Manager; roles must also read Asset and Card
  Equipment) classifies every
  submitted Asset of a company for an Owner decision: linked; linked to equipment that is not owned; linked with a
  type that differs from its category's type; not in CARD with an equipment type available; not in CARD without a
  type for its category; sold or scrapped. It also lists owned equipment without an Asset link and flags a
  possible Asset identity conflict. It creates nothing. "Create from Asset" on a new equipment form now asks for the
  Asset and its ownership (owned by default, or third party; a rented machine is refused — it never gets an Asset).
  When nothing else is needed (owned, the Asset category maps to an equipment type, a default daily-hours setting)
  the equipment is created at once with the user's own permissions and full validation; otherwise the prefilled
  form opens with the missing fields. One Asset still links to one equipment only; no Asset is ever created.
  Impact: `card.api.create_equipment_from_asset` (POST) takes optional `ownership` and `save`; without them it
  still inserts nothing and returns the prefilled owned equipment, which now also carries the default daily hours
  and a `missing` list of the fields left to complete (for a third-party machine always including its
  commercial terms, `rental_direction`); no schema change, no new role or permission, a sidebar link, Arabic strings.
  Rollback: revert the commit.
- **Transport cost responsibility** (FR-093, PR #154, integration plan P1-2, operational part, 2026-10-31). Equipment
  Transport asks one question, "Transport responsibility", with seven plain choices: the company bears the cost;
  the company pays and bills the customer; the company pays and recovers from the equipment supplier; the
  equipment supplier bears the cost; the customer pays the transporter directly; no transport charge; or
  "responsibility needs review" (unknown or unsupported — recorded, never costed or posted). From that choice the
  server stores the actual payer, the party that finally bears the cost, and the customer-billing and
  supplier-recovery eligibility apart. Only a move whose cost the company bears asks for a cost project — chosen
  explicitly, never taken from where the machine comes from or goes to (the form offers the source or destination
  project as a button only); a move to a workshop or storage takes the place's configured cost center, which must
  be a valid cost center of the company. A recharged move (customer or equipment supplier) carries no cost
  project. It waits for a financial decision — bill the customer (billing project, customer from that project,
  agreed amount, authorization reference, the accountant's confirmation; monthly invoice by default, a separate
  invoice needs the authorization document), absorb (reason), recover from the equipment supplier (amount;
  deduction from monthly dues by default) or return for correction — recorded by an Accounts Manager of the
  transport's company who did not create, edit or submit it, nor the transport it amends
  (`record_financial_decision`, POST, row lock; permlevel-1 fields with the approver and time; a generic comment
  ("Financial decision recorded.") and a Version with the status change only, so neither the decision nor an
  amount reaches readers without permlevel-1 access). Cancel and amend start a new decision. A read-only **Transport Accounting Review** report (Accounts
  Manager, System Manager) lists transports recorded before this change (readable as recorded, nothing filled in),
  responsibilities that need review and open or recorded decisions. Cost reports use the cost project for new
  transports.
  Disabled on purpose: customer transport invoicing, supplier recovery documents, Purchase Invoice posting of
  P1-2 transports (excluded from the monthly build and refused by "link supplier invoice"), any tax treatment,
  account mapping (5125/4160 not used) and any historical adjustment. Transports recorded before this change keep
  the P1-0 rules.
  Impact: schema (new Equipment Transport fields; `cost_borne_by` kept read-only for old records), a new POST
  method, a new report and sidebar link, Arabic strings; no new role; no GL. Rollback: revert the commit; the new
  columns stay in the database with their values and can be dropped only by a separate approved task. After a
  revert, transports recorded with a responsibility have an empty `cost_borne_by`, so the old monthly supplier
  build treats them as company-paid and refuses that supplier's month ("who pays this move is not recorded")
  until each such transport is cancelled and amended, or its old field is restored by a separate approved data
  task. This fails closed only for a revert to the P1-0 code (main before PR #154). Rolling back to v4.2.2 does
  not refuse: v4.2.2 posts such transports as company-paid, so the rollback plan for this release is a backup
  restore or a fix forward (see `docs/releases/v4.3.0.md`, section 12). The Transport Accounting Review report
  record also stays in the database and must be removed by that task.
- **Diesel Invoice Reconciliation report** (FR-092, PR #153, integration plan P1-1, 2026-10-31). A read-only Script Report
  (Accounts Manager, System Manager — the roles that read both diesel sessions and Purchase Invoices) that compares CARD diesel sessions (Project Diesel Fill) with the
  suppliers' own submitted Purchase Invoices for one company and a period. The litres are read from the invoice line
  text (the suppliers' invoices carry them only there); delivery charges, as a separate line or folded into the
  diesel line, are kept apart from physical diesel; the VAT basis of each invoice (VAT-inclusive, VAT-exclusive or
  unverified) comes from its own figures against the session price — never a company-wide assumption. Sessions
  match one delivery invoice (same supplier, date window, equal litres or litres + delivery charge, or amount only)
  or, for aggregated invoices, a period (sessions after the previous invoice up to the bill date); several suppliers
  can be reconciled as one delivery stream. Rows show the status, litres, gross, net, VAT, VAT %, projects and the
  evidence; exceptions: session without invoice, invoice without session, period litre gaps, lines without project.
  Each row states its match confidence: confirmed only by a document link (the session names the invoice);
  inferred from the invoice text (equal litres, or litres plus a delivery charge); estimated by amount or by period; the submitted/draft split of its sessions (and a "submitted only" filter), the physical
  diesel litres apart from the delivery-fee equivalent, the VAT as booked, and a project/equipment allocation check
  (reported, never changed). A period difference is a point to review, never a confirmed over-billing or missing
  payment.
  Impact: no write of any kind (no posting, link, save or submit), no schema change, no new role or permission (the
  user's roles must read Project Diesel Fill and Purchase Invoice; one permitted company); a new GET options method
  `card.diesel_reconciliation.diesel_supplier_options`; a sidebar link under Card Reports; Arabic strings. Rollback:
  revert the commit (nothing to undo in data).
- **A4 print of the Equipment Supplier Statement** (FR-089, PR #150, Owner request 2026-10-29): a standard Report
  Print Format `Equipment Supplier Statement A4` (JS, Arabic RTL, A4 landscape) and the same layout as the
  report's own print template. It prints the company, supplier, statement type and period, the report's
  summary figures at the top, the project and equipment rows with the grand total, and three signature lines
  (accountant, reviewer, supplier — the supplier line only on supplier statements), the report's notice line, and
  an "includes draft cards" note when drafts are included. Landscape is set in the page CSS; choose Landscape in
  the PDF dialog (the PDF engine follows the dialog). The report pre-selects the format in the PDF dialog; the Print dialog with
  an empty format uses the same template. Text is escaped. Display only: no permission, accounting, data or
  API change (`get_print_format_data` keeps the report's own permission checks). Rollback: remove the two
  print files and disable the Print Format record. New strings in `ar.po`.

### Improved
- **Agent skills rule** (owner decision 2026-11-02, documentation only). AGENTS.md "Skills": an official Frappe
  skill is installed only under a license that permits it and its content is never copied into the repository;
  the nonexistent `frappe-ui` skill is replaced by the official frappe-ui documentation and source; when an official
  skill is not available the agent records `SKILL NOT FOUND` and continues only with an owner-approved substitute
  listed in the new [docs/governance/SKILL-SUBSTITUTES.md](docs/governance/SKILL-SUBSTITUTES.md), else it stops;
  without `frappe-code-review` an independent review with the register's checklist is mandatory. No test, CI step,
  security scan, approval step or Production safeguard is removed. Impact: none on code, permissions, accounting,
  data or API. PR #160 (`65ad8e0`). Rollback: revert the commit.
- **Project/equipment cost allocation on CARD postings** (FR-091, PR #152, integration plan P1-0, 2026-10-30). Card, diesel
  and transport lines of CARD postings carry the project/equipment allocation instead of the company default. One
  rule (`resolve_cost_center`) applies to every line: the assignments of the line's equipment to its project that
  cover the line's days (a card's worked days, a direct fill's or transport's date, a tank-fill share's worked days; for a unit without its own
  assignment, its components' assignments) each give their cost center or, when empty, the project's; one result is
  used, different results refuse the build for review. Without an assignment the project's cost center applies.
  A cost center that is set but unusable (group, disabled, other company) refuses the build. The equipment's own
  (asset) cost center is never used for project work: a project without a cost center whose equipment has one is
  refused for review. A project line with no cost center at all is refused too: the Card Company Settings cost
  center is never used for project work (Owner decision 2026-10-30). A fill's own cost center still wins; the
  equipment (Card Equipment dimension) stays on every line. An equipment that worked on two projects in a month
  has one card per project.
  Transport (Owner decisions 2026-10-30) follows its explicitly verified cost bearer: only a move the company
  pays is billed (`cost_borne_by`; a move without the company recorded as payer is refused; moves paid by the
  equipment supplier or the customer are not on the transport supplier's invoice); a move to a workshop or storage
  takes the cost center configured for that place in Card Settings, only when the cost center copied on save is
  valid and is still the configured one. CARD records no cost-bearing project, and neither the project a move
  leaves nor the project it goes to (nor the equipment's or the company default cost center) is assumed, so every
  company-paid move to or from a project — first entry, transfer, return to the supplier, or a historical move
  without its origin — refuses the build for review; the transport record is kept unchanged and the accountant
  enters the supplier's invoice. This blocking is a temporary financial safety control, not the final design: P1-2
  adds explicit cost-bearing fields to the transport. Exception messages point to cancel and amend for submitted
  transports; the new messages have Arabic translations (`ar.po`, `main.pot`). Impact: GL cost centers of new CARD postings (project
  costing); builds are refused where Projects/assignments have missing or unusable cost centers and for every
  company-paid move to or from a project — check the data before release. No permission or API change; the P0 signature covers the new values. Rollback: revert the
  commits; submitted postings keep their cost centers.
- **Feature Registry: FR-093 to FR-097 marked implemented** (PR #159, documentation only). No user impact.

### Fixed
- **Catalog for Card portal roles under ERPNext Company Restriction; period-lock tests on the new Desk cancel**
  (FR-076, PR #169, CI, 2026-11-09). ERPNext `version-16` v16.54.0 registers `permission_query_conditions` hooks for Item,
  Customer, Supplier and `*` (Company Restriction). The restricted catalog read of the Card portal roles (Card
  Operator and the CARD Mobile catalog view) refused to read whenever any such hook existed, so after that ERPNext
  release their catalog, OEM numbers, alternatives, filters and the mobile item search would be empty (18 tests on
  CI). `card.catalog._read` now applies the hooks the way the latest frappe v16 `frappe.get_list` does (`_query_rule_criteria`: a string
  condition is wrapped as raw SQL, a pypika term is used as it is; `_get_all_with_rules` builds the same query with
  the query builder and adds them). A Permission Query server script still closes the restricted read. Readers of
  the DocType keep `frappe.get_list`. Frappe v16 from November 2026 also reloads the stored document on a Desk
  Cancel, so a changed date in the request is dropped instead of refused; the five Desk cancel-request tests in
  `test_period_lock_extra_keys` now check that the stored date never changes under either behaviour, and two
  new tests keep CARD's own refusal covered for a Python/API cancel that changes the date. Tests:
  `card/tests/test_catalog_query_rules.py` (7). Impact: the restricted read gains the same row rules as
  `frappe.get_list` (it can only narrow what it returns); no new role, permission, schema, accounting or API change.
  Production today has no Company Restriction (checked read-only 2026-11-09), so nothing changes there until
  ERPNext is updated. Rollback: revert the commit (the portal catalog is empty again on ERPNext v16.54.0 or later).
- **Test setup: standard Party Types on a clean test site** (CI, PR #168, merged with PR #169, 2026-11-09). ERPNext `version-16` (v16.54.0,
  `495380b`, 2026-11-06) now refuses a GL row whose party type has no Party Type record ("Supplier is not a valid
  Party Type"). The setup wizard creates these records on a real site, but the CI test site skips the wizard, so 118
  posting, reconciliation, catalog and period-lock tests failed on `main` and on every PR. The shared test masters
  (`_ensure_masters`, run committed by `card.install.before_tests`) now create the four standard Party Types
  (Customer, Supplier, Employee, Shareholder) when they are missing. Affected: `card/tests/test_controllers.py` only.
  Impact: tests only; no application code, schema, permission, accounting or API change; Production is not affected
  (its four Party Types exist, checked read-only 2026-11-09). Rollback: revert the commit.
- **Period-lock tests no longer depend on the calendar** (test-only, PR #158, Owner approval 2026-10-31). On main CI of
  `ef4f412` the test site's date was already the 1st of a month. `card/tests/test_period_lock_extra_keys.py`
  recorded hours on day 2 of the open month, and the card's future-day rule refused that day, so 4 tests failed
  (2 failures, 2 errors).
  - The tests now run on a fixed site date (Frappe `freeze_time`, mid-month).
  - Worked days are written only up to the frozen today.
  - Two new tests cover the 1st of a month: an open card keeps the cancel rules, and hours on day 2 are refused
    as a future day.
  - No application code, validation, period-lock rule, permission, data, accounting or API change. Rollback:
    revert the commit.
- **Monthly posting integrity, P0** (FR-090, PR #151, integration audit 2026-10-30; QA failures T3b, T3c, T9h2, T9h3, T9i).
  - *Edited drafts*: the builder stores a signature of every financially significant field of the draft
    (party, company, accounts, items, quantities, rates, projects, cost centers, Card Equipment, tax
    template and rows, discounts, descriptions). Submit refuses any difference. An Accounts Manager may
    accept a corrected cost center or expense/income account (same company, enabled leaf, same root type)
    with a reason (`card.gl.integrity.accept_correction`, POST); the acceptance is tied to that exact
    content. Drafts built before this change must be rebuilt before submit.
  - *Copies*: a Purchase/Sales Invoice that is not itself an active CARD posting cannot be submitted when
    it repeats the lines of a CARD posting (Desk "Duplicate") or names a CARD source that an active posting
    holds. A CARD posting may not reuse the supplier bill no. of another live invoice of the supplier.
  - *Hand-booked supplier invoices*: before building a supplier month, CARD lists the supplier's draft or
    submitted Purchase Invoices (not returns) that it did not build, dated (posting or bill date) from one
    month before to two months after the CARD month, with a line on any Expense account, a CARD account or
    a CARD item (lines without an item count by their account). The build is refused until each one is linked to the CARD sources it
    pays for (`card.gl.integrity.link_supplier_invoice`, POST, accountant roles: a Linked GL Posting Log
    reserves the sources; nothing is reposted and the invoice is not changed) or declared unrelated by an
    accountant (`reviewed_invoices` on `post_month` / `rebuild_month`, recorded on the log). Several
    legitimate invoices per supplier and month stay possible. Rebuild never deletes a linked invoice.
    A link never shows unmatched amounts as matched: the sources are compared with the invoice's net total
    on one VAT-exclusive basis (cards and transports net; diesel fills by the Diesel price VAT basis, net of
    VAT when it is Inclusive and the invoice carries VAT). A gap, or a basis that is not verified, needs an
    accountant's explicit acceptance with a reason and is stored on the log (`link_difference`). Sources may
    span several months. Linking needs an accountant role, the company in the caller's CARD and accounting
    scope, read on the supplier and the sources, and submit right on the invoice. An imported diesel session
    that carries a supplier invoice no. can be linked only to the invoice with that bill no. A hand-booked
    invoice submitted for a supplier that CARD posted for a nearby month shows those postings as a warning.
    A linked draft is re-checked at submit (same company and supplier, not a return, net equal to the linked
    sources plus the accepted difference); a source cannot be listed twice in one link; a hand-booked invoice
    cannot reuse the supplier bill no. of a CARD posting. The reconciliation counts a linked card in its own
    month and keeps the rest of a linked invoice (diesel, transport, difference) among the invoices outside Card. A linked source cannot be cancelled while the
    invoice stands; credit and debit notes against linked or CARD invoices stay allowed.
  - *Diesel VAT basis*: new Card Company Settings field `diesel_price_vat_basis` (Exclusive / Inclusive /
    empty). For a VAT-registered supplier, empty refuses the build for review; Inclusive books the net
    part (fill amount × 100 / (100 + VAT rate)) so the invoice total stays the fill amount; Exclusive keeps
    the earlier behaviour. Imported diesel sessions stay outside CARD posting (FR-086b).
  - *Concurrency*: sources are row-locked in a stable order and their reservation re-checked before the
    draft is written.
  - Impact: accounting controls only; no GL written by CARD; new fields on GL Posting Log and Card Company
    Settings (migrate). Permissions: two new POST endpoints with role checks (Accounts Manager for
    corrections; Accounts Manager / Accounts User for links and reviews). Rollback: revert the commit;
    the new columns stay unused.

### Migration

- **Patches:** none. `card/patches.txt` is unchanged since v4.2.2; `bench migrate` runs no CARD data patch.
- **DocType sync (new nullable columns, no value written to existing rows):**
  - Card Company Settings: `diesel_price_vat_basis` (Select, permlevel 1; empty on every existing company).
  - Card Equipment: `customer_rate_night` (Currency, permlevel 1; empty on every existing equipment).
  - Equipment Transport: `responsibility` (Select, mandatory), `payer`, `cost_bearer`, `cost_basis`,
    `customer_billable`, `supplier_recoverable`, `cost_project`, `overhead_cost_center`, `financial_status`,
    `submitted_by`, `edited_by`, and at permlevel 1 `financial_decision`, `customer`, `billing_project`,
    `billing_amount`, `billing_mode`, `billing_reference`, `billing_document`, `absorption_reason`,
    `recovery_mode`, `recovery_amount`, `decision_note`, `financial_approver`, `financial_decided_on`.
    `cost_borne_by` becomes read-only and loses its `Company` default; its stored values are kept.
  - GL Posting Log: `origin`, `built_signature`, `lines_signature`, `built_snapshot`, `accepted_signature`,
    `accepted_by`, `correction_reason`, `reviewed_invoices`, `link_difference`.
- **Field levels changed on Card Equipment** (metadata only, values unchanged): `cost_center`,
  `asset_cost_center`, `asset_purchase_value` 0 → 2; `internal_hourly_rate` 1 → 2; `approved_hourly_rate` 0 → 1.
- **Records synced:** four Script Reports (Diesel Invoice Reconciliation, Transport Accounting Review, Equipment
  Meter Reconciliation, Asset Mapping Review), the Report Print Format `Equipment Supplier Statement A4`, and the
  Card Reports sidebar links. New hook: Version `before_insert` (`card.field_privacy.mask_restricted_version`).
- **What migrate does not write:** no transport, card, fill, posting, GL Posting Log, Version or settings value;
  no `responsibility` / `payer` / `cost_bearer` on existing transports; no diesel VAT basis; no night rate; no GL
  entry; no role or DocPerm change.
- **Breaking changes — act on them after migrate:**
  1. *Equipment Transport* (FR-093): `responsibility` is required and `cost_borne_by` no longer defaults to
     Company. Draft transports saved under v4.2.2 need `responsibility` (or `payer` + `cost_bearer`) before their
     next save or submit. External or REST clients that create or save transports must send those fields; a v4.2.2
     payload (no responsibility, no payer) is refused. No patch fills them in. Submitted transports keep their
     `cost_borne_by` and stay readable as recorded.
  2. *Card Equipment field privacy* (FR-096, FR-097): Card User and Card Supervisor (and any other role without
     the level) no longer read `cost_center`, `asset_cost_center`, `asset_purchase_value` and
     `internal_hourly_rate` (now level 2: System Manager, Card Manager, Accounts Manager); Card Supervisor no longer
     reads `approved_hourly_rate` (now level 1). This applies to the form, REST API, list and report queries and
     exports; `card.api.get_asset_prefill` and `card.api.create_equipment_from_asset` return only the fields the
     user may read. Card User can no longer set the equipment cost center.
  3. *Posting integrity* (FR-090): posting drafts built before 4.3.0 must be rebuilt before submit (they carry no
     built signature). For a VAT-registered supplier, an empty `diesel_price_vat_basis` on Card Company Settings
     refuses the build: set Exclusive or Inclusive per company first.
  4. *Cost allocation* (FR-091): a build is refused when a cost center is missing, unusable (group, disabled,
     other company) or conflicting, and for every company-paid move to or from a project. Check the project and
     assignment cost centers before the first build.
- **Rollback:** see the v4.3.0 release page. Last stable version: v4.2.2. v4.2.2 code can run on the migrated
  schema after a `bench migrate` with that code (the new columns are nullable and stay unused; no patch wrote
  data), but whether it runs *safely* on data created
  under 4.3.0 is **Unknown**: v4.2.2 takes every submitted, not yet invoiced transport with an empty `cost_borne_by` into the
  transport supplier's monthly build as a company-paid move, and every transport saved under 4.3.0 has an empty `cost_borne_by`. The rollback is a
  restore of the pre-upgrade backup (only while no transaction was made after it) or a forward fix.

### Known limitations

- Published ≠ deployed: no site runs 4.3.0 yet.
- Transport (FR-093): customer transport invoicing, supplier recovery documents, Purchase Invoice posting of
  P1-2 transports, tax treatment and account mapping are disabled on purpose; the accountant enters the
  transporter's invoice for those moves.
- Posting (FR-004): the monthly build still has no Desk button.
- Existing Card Equipment Version records are not changed by FR-096 (they held no financial value on the checked
  site).
- The four new reports are read-only; the meter reconciliation sets no maintenance baseline; a diesel period
  difference is a point to review, not a confirmed over-billing.
- A4 supplier statement: Landscape must be chosen in the PDF dialog.
- Compatibility with ERPNext v16.54.0+ (Company Restriction) is shown by CI on the latest `version-16` only; no
  site with Company Restriction has been checked. The upgrade rehearsal ran on frappe 16.51.1 / ERPNext 16.50.0.

---

## [4.2.2] — 2026-10-27

### Changed
- **Diesel fill: meter photos shown large in place of the file link, clearer reading labels** (FR-088,
  Owner 2026-10-27). The opening and closing meter photos now show as a card in place of the file
  link, full width up to 480 px high, so the meter can be read without opening the file; a click
  opens the photo in a new tab. On an editable fill the card has the control's own change (image
  uploader) and remove (with its confirmation) buttons. Only a file of the site (`/files/...` or
  `/private/files/...`) is shown this way, and a private photo still needs read permission on the
  fill; any other value keeps the standard link. The standard Attach Image control shows only the
  file name, with a 150 px preview on hover. Arabic labels: "قراءة عداد التعبئة عند البداية" /
  "... عند النهاية" (the session meter that is reset at each fill, not the totalizer), and the two
  messages that name them. Functions: `project_diesel_fill.js` (`card_photo_previews`),
  `card/locale/ar.po`. Impact: display only; no schema, permission, accounting, data or API change.
  Rollback: revert the commit.

### Migration

No patch, no new column and no DocType change. Form script and Arabic translations only. Rollback: v4.2.1 code runs
on the same database; nothing to undo in data.

---

## [4.2.1] — 2026-10-27

### Changed
- **Simpler diesel fill form** (FR-087, Owner approval 2026-10-27). The `Project Diesel Fill` form opens with three
  sections: the fill (date, project, supplier; the company is filled and hidden for a user with one company, as on
  Equipment Transport), **Meter readings** (opening and closing photo and reading, then the litres; open, was the
  collapsed "Session evidence") and **Equipment filled** (the list and the direct-charge equipment). The price shows
  as one line (price per litre and amount); the company price is hidden (same value) and the price source shows
  only when it is not the company price. The evidence check shows only with a warning or an inconsistent
  totalizer; the operations review shows after the first save; the totalizers, photo times and place move to a
  collapsed **Meter details**; the price exception section shows only to the exception roles or on a fill that has
  one; the import fields show only on an imported fill (**Supplier invoice and source**); cost center and posting
  links move to a collapsed **Cost Center and posting**; remarks come last. Field help texts removed. Messages say
  "session import" instead of "WhatsApp import". Layout only: no field, column, permission, validation, price or
  posting change. Rollback: revert the commit. Translations: ar for the 4 new section labels.

### Migration

No new patch and no new column. `bench migrate` syncs the `Project Diesel Fill` DocType layout (field order,
sections, visibility). Rollback: v4.2.0 code runs on the same database; nothing to undo in data.

---

## [4.2.0] — 2026-10-27

### Added
- **Import of reviewed WhatsApp diesel sessions as draft fills** (FR-086, Owner 2026-10-26; builds on
  FR-085). New server function `card.diesel_import.import_sessions(manifest, photos_dir, dry_run=1)`,
  run by a Card Manager or System Manager with `bench execute` (not a web endpoint). Each session in
  the JSON manifest becomes a draft `Project Diesel Fill` with its opening/closing meter photos as
  private files attached to the fill; the photos must match the SHA-256 in the manifest and the
  photo names cannot leave the given folder. One fill per source key: new read-only fields
  `source_key` (unique), `source_messages` (message ids and the original photo SHA-256, since the
  site may strip EXIF on upload) and `source_caption` keep the source; only the import may set
  them (a form or REST save that sets or changes them is refused), and a re-run skips every key
  that exists in any state. The fill's own validation applies (readings give the litres,
  duplicate photos are refused, totalizer check, review status). The price is always the company
  price: a session without a price or with another price is refused. Reported equipment is kept as names only
  (match status Unmatched, no litres). The import never approves, submits or posts, and a failed
  session leaves no fill and no file. Dry run is the default and keeps nothing. Impact: no new
  permission, endpoint or accounting effect; schema: 3 new columns on `Project Diesel Fill`, no
  patch. Rollback: revert the commit; imported drafts stay until deleted by a manager. Tests:
  `card/tests/test_diesel_import.py`.
- **Historical price of imported diesel sessions** (FR-086b, Owner design approval 2026-10-27,
  option A). A session in the import manifest may carry its own supplier invoice (`invoice`: number,
  quantity, price per litre, delivery charge litres, file and SHA-256). The fill then keeps the
  invoice price instead of the current company price and waits as `Needs Review`. Only the price
  exception role (Card Settings) approves it with the existing price exception and a reason; there
  is no automatic price approval, and a Card Manager cannot change the price. The exception role
  cannot move it to the company price either; removing its exception returns it to the invoice
  price as Needs Review. An amendment keeps the source and invoice evidence of its original (the
  unique `source_key` stays with the original) and stays out of the posting; only a real amendment
  inherits it (cancelled original of the same company, amend permission, the only live amendment;
  security review SR-1). New read-only
  evidence fields on `Project Diesel Fill`: `supplier_invoice_no`, `invoiced_litres`,
  `invoice_unit_price`, `delivery_charge_litres`, `invoice_evidence`; only the import sets them. The
  litres and the amount stay the meter's: the delivery charge billed as litres is evidence only.
  The monthly posting (`card/gl/posting.py`) now leaves out every imported fill and its amendments (`source_key` or `source_messages` set):
  its supplier's own invoice is the Purchase Invoice, and its price includes VAT. Impact: no new
  permission or endpoint; accounting: imported fills are never posted by CARD; schema: 5 new
  columns, no patch. Rollback: revert the commit. Tests: `card/tests/test_diesel_import.py`,
  `card/tests/test_s3_posting.py`.
- **Diesel fill as a metered session with evidence and an operations review** (FR-085, Owner Phase 1
  approval 2026-10-26). `Project Diesel Fill` gets opening/closing meter photos, readings,
  totalizer readings and photo times; when a closing reading is given, the litres are
  `closing − opening`. A totalizer check (Not Checkable / Consistent / Inconsistent) compares the
  session with the meter's cumulative counter: exact readings may differ by 1 litre (measured on
  real photos), and an unreadable last drum widens the range by its own 0–9 digit only. It is
  advisory and never approves a fill. Meter photos must be private files uploaded to the fill
  itself (on an unsaved form: the uploader's own file under the form's temporary name; a
  client-sent temporary name of another record is ignored). The same photo (same file or same
  bytes) cannot prove two live fills; a rejected fill releases its photo, and a fill of another
  company is never named. A second fill on the same project and day is
  allowed with a warning. New child table `Diesel Fill Equipment` lists the filled equipment
  (equipment, name as reported, match status, notes) **without litres**; it is exclusive with
  the single `card_equipment`, and the diesel allocation and posting ignore it. Allocation stays
  recorded (one equipment) or estimated (hours split). New operations review: `review_status`
  (Draft / Needs Review / Operations Approved / Rejected, permlevel 1). Only Card Manager or
  System Manager approve or reject it; approval needs the closing photo and reading; the reviewer
  and time are set on the server; a material edit after approval (litres, readings, photos,
  totalizers, company, project, date, supplier, equipment, cost center or the equipment list)
  returns the fill to Needs Review.
  **Behaviour change:** submit now needs Operations Approved (before: any valid fill could be
  submitted by Card Manager). Impact: new permlevel-1 DocPerm rows on `Project Diesel Fill`
  (Card Manager and System Manager write; Card User and Accounts Manager read); no change to the
  price lock, allocation, posting, accounting or API; schema: 15 new columns + 1 child table, no
  patch. Existing fills keep their data, and submitted fills are never re-validated. Rollback:
  revert the merge commit. The new columns stay in the database until removed by hand. Tests:
  `test_diesel_session_evidence.py` (new), `test_diesel_allocation.py`
  (`test_listed_equipment_never_counts_as_recorded`), and the existing fill tests approve before
  submit (`card/tests/diesel_price.py::approve_fill`).
- **Parts fitment in the catalog search, catalog phase 2b (FR-078; Owner decisions A–D, 2026-10-23; PR #110)**: the catalog
  shows each Item's fit for a chosen machine, in four separate states: Confirmed (for this machine, or for its
  model), Not compatible (warning), Pending technical review, and No fitment record. The machine's decided row wins
  over its model's; a pending row is never a fit (O6). "Fits this machine" lists only confirmed fits, filtered and
  paged on the server; Not compatible items stay in the normal search with a warning. New GET endpoints
  `card.fitment.fit_for` (up to 50 Items) and `card.fitment.machines` (machines the caller may use);
  `card.catalog.search` takes `equipment` and `fits` (unchanged answer without them). A machine is used only by a
  user who may read it (DocPerms, User Permissions, company isolation) or by its own operator. Results carry the fit
  and the model name only, never evidence, reasons, reviewers or notes (Q8). **Card User** opens CARD Mobile as a
  read-only catalog viewer (decision A): the new Catalog page and his profile only, no Employee needed; request
  endpoints still refuse him, and he still has no access to fitment rows. Request lines (Q10, decisions C and D):
  `Equipment Needs Request Item` gets `fit_status` (read only) and `fit_reason`; at submit every picked Item without
  a confirmed fit needs the reason (CARD Mobile, the older `/equipment-needs` page and Desk); the review line shows
  both. Proposals stay in Desk (decision B). Nothing in search, requests or reviews changes a fitment row (Q6).
  Translations: ar for all new strings, bn / hi / ur for the operator strings. Impact: two new columns on each of
  `Equipment Needs Request Item` and `Equipment Needs Review Item` (DocType sync); Card User gets CARD Mobile catalog
  access (Owner decision A); no ERPNext DocType, role or permission change; no data patch; no accounting change.
  Rollback: revert the merge; the new columns stay (empty or kept); Card User loses the catalog page.

### Fixed
- **An equipment assignment can no longer stop covering a submitted card day** (found in the
  2026-10-26 backlog triage, #43). Submitting an Equipment Transport ends the machine's open
  project assignment on the transport date; a backdated transport, or a manual edit of the
  assignment (later start, earlier end, other project or equipment, delete), left the submitted
  card days of that project outside every assignment, for the machine and for a unit card that
  lists it as a component (only the transport cancel path checked card days). The save is now
  refused and names the card and the day (`CardEquipmentAssignment.validate` / `on_trash`,
  `_refuse_dropped_card_days`; the machine row lock of D4 and a locking read). A transport on or
  after the last submitted card day is unchanged. No data, permission, accounting or API change;
  existing assignments are not rechecked. Known limit: a card submitted at the same moment as the
  transport is not locked against it (card validation reads assignments without a lock).
  Rollback: revert the merge commit. Tests: `test_transfer.py` (3 new).
- **The application name is CARD in every language** (WS-013, Owner decision 2026-10-26). The record
  names stay `Card` (frappe names the Workspace, Workspace Sidebar and Desktop Icon after their
  label, so a rename would break `/app/card`); the display name comes from translations instead:
  msgid `Card` maps to `CARD` in every CARD locale, and CARD now ships a locale with that one entry
  for each of the other 38 languages frappe translates (before, for example, fr showed "Carte" and
  fa "کارت"). The apps screen titles are `CARD` and `CARD Mobile`, and the
  CARD group in the Supplier, Customer, Asset and Project connections shows `CARD`.
  Patch `v4_1_3.remove_app_name_translations` removes the site `Translation` rows whose source text
  is exactly `Card` with no context (for example ar `Card` -> `كارت`), which override the app's
  locale files; every other Translation stays, and frappe keeps each removed row as a Deleted
  Document. Idempotent. Tests: `test_i18n.py::TestCardNameNotTranslated`,
  `test_app_name_translation_patch.py`.
  Impact: no permission, accounting, API or schema change. The frappe field label "Card" (Number
  Card Link) uses the same msgid and also shows `CARD`. Rollback: the previous release restores the
  old locale files; a removed Translation can be restored from its Deleted Document.

### Migration

One new patch, `card.patches.v4_1_3.remove_app_name_translations` (removes only the site `Translation`
rows whose source text is exactly `Card` with no context; frappe keeps each as a Deleted Document;
idempotent). DocType sync adds: 23 columns on `Project Diesel Fill` (session evidence, operations
review, import source with a unique `source_key`, supplier invoice fields), the new child table
`Diesel Fill Equipment`, and `fit_status` / `fit_reason` on `Equipment Needs Request Item` and
`Equipment Needs Review Item`. No data is rewritten: existing diesel fills keep their values and get
review status Draft by the column default. Behaviour change: a diesel fill now needs Operations
Approved (Card Manager or System Manager) before submit. Rollback: v4.1.2 code runs on the migrated
database (the new columns and the child table are ignored by it); a removed Translation can be
restored from its Deleted Document, or restore the pre-upgrade backup.

---

## [4.1.2] — 2026-10-25

### Fixed

- **CARD launcher shows all its sections again.** frappe 16 lays a site's `Dock` layer over the
  app's dock, and a saved layer is the whole rail: entries an app ships later are not added to it
  (`frappe/desk/doctype/dock/dock.py`, `resolve_app_dock`, `keep_unnamed=False`). A site layer saved
  before v3.0.0 (on production: 2026-10-13, one entry) hid nine of the ten launcher entries, so
  the dock rail showed one entry ("Card (Custom)") and `/desk/card` only the dashboard sidebar (Card,
  Card Monthly Card, Equipment Transport).
  `card.navigation.restore_launcher_entries` (run after every migrate) appends the missing entries,
  in the shipped order, to every non-standard CARD `Dock` layer last saved before the shipped dock
  file, so entries added by later releases also reach such layers. Existing rows, their
  order and hidden flags are kept; nothing is deleted; a layer saved later is not touched. Reach is
  unchanged: frappe still hides an entry the user may not open. No permission change.
- **Equipment Transport form is simpler.** Order: ownership → equipment supplier → equipment table →
  Route (current place, read-only, shown once known; destination) → Cost and date (transport cost,
  cost borne by, transport supplier, cost center shown once set, date, method, company, remarks).
  The system links (created/previous assignment, Purchase Invoice, GL posting, posted, amended from)
  move to a collapsible **Linked Records** section that appears only once one of them is set or the
  transport is submitted. The company is filled and hidden when the user has only one company; it
  stays visible and required with several. `card.company.only_visible_company` now also accepts the
  `select` permission on Company (what a link field needs), so a Card Manager without Company read
  gets the company filled too; it lists only the companies frappe already lets the user pick. Ownership and, for rented equipment, the equipment
  supplier are taken from the first machine when left empty; values the user picked are kept.
  Controller, transfer and accounting logic unchanged.
- **English error messages no longer contain Arabic.** List separators are translatable
  (`, ` / `; `, Arabic `، ` / `؛ `) and the shift value in the shift-limit message is translated.
- **English users no longer see Arabic stored values.** Stored Select values (ownership, rate type,
  shift, day status, statuses, directions, adjustment kind, diesel policy) and the Arabic-named
  workspace number cards, charts, shortcuts and section headers get English translations in `en.po`; `bn.po`, `hi.po` and `ur.po`
  carry the same English text, so these languages fall back to English, never to Arabic. Stored data
  is unchanged (display translation only).
- **Arabic users: 47 CARD strings that had no Arabic translation now have one** (descriptions,
  GL Posting Log fields, linked-record labels, report columns). Generic words (Item, Owner, Posted,
  Cost, ...) are scoped with `msgctxt` to the CARD DocType or the `Card` context so they never
  change ERPNext screens; the report columns and one button pass `context="Card"`.

### Added

- Tests: `test_launcher_restore` (the production layer shape, old layer restored in order, rows and
  hidden flags kept, newer layer untouched, idempotent), `test_transport_ownership_default`, and the i18n guard
  `TestNoArabicFallback` (every Arabic value shown on screen has a non-Arabic translation in
  en/bn/hi/ur).

### Migration

No new patch. A new `after_migrate` hook, `card.navigation.restore_launcher_entries`, writes only
non-standard `Dock` layers of the app `card` older than the shipped dock file; once saved, a layer
is newer than the file, so later migrates write nothing until a newer dock file ships. Rollback: the previous
version runs on the migrated data; to undo the navigation change, remove the appended rows from the
site's dock layer (Manage Dock) or restore the pre-upgrade backup.

### Known limitations

- Stored Arabic values show in Arabic for languages that CARD ships no locale for (any language
  other than ar, en, bn, hi, ur) and wherever frappe shows a raw value without translating it (for
  example a Data field, list filters typed by hand, exports). Print formats are Arabic by design.
- The monthly card's day names (`day_name`) are stored Arabic text in a Data field and are not
  translated.
- The launcher (dock) tooltips show each entry's stored title untranslated in every language
  ("Card Fleet", and on production the site's own "Card (Custom)"): frappe 16.51.1 draws
  `row.title` without `__()` (`frappe/public/js/frappe/ui/sidebar/sidebar.js`, line 984). Not
  changeable from the app without editing core.
- Otherwise the same as v4.1.1.

---

## [4.1.1] — 2026-10-25

### Fixed

- **Tool Custody screen: item search works without an ERPNext Item read permission (this PR).**
  Card Manager and other Tool Custody screen roles could not search for items in the New Handover
  dialog or the page filter because those Link fields used the standard Frappe link search, which
  requires `select: 1` on the `Item` DocType. Added a scoped `item_query` endpoint
  (`card.tool_custody.item_query`, GET) that returns stock items (non-fixed-asset, enabled) using
  `ignore_permissions=True` after `_check_screen()` confirms the caller holds a screen role and can
  read Employee Tool Custody. The JS link fields now use this endpoint instead of plain filters.
  The Stock Manager confirmation boundary (Stock Entry submit) and all other screen permissions are
  unchanged. No DocPerm change; no data change.

### Migration

No migration required. No new patches.

### Known limitations

Same as v4.1.0.

---

## [4.1.0] — 2026-10-25

> First production go-live release candidate (issue #118, phases P1–P3: equipment registration, transport,
> project assignment). Everything merged since v4.0.0.

### Added
- **Upgrade rehearsal in CI (go-live P0 #119, Owner decision D2; tooling only).** New workflow
  `upgrade-rehearsal.yml` (pull requests that touch patches, DocType JSON, fixtures, install or hooks, and manual
  runs): a site on the production frappe 16.51.1 / erpnext 16.50.0 gets CARD v1.0.1 and synthetic data shaped like a
  site in use (3 rented machines, 3 assignments, 5 monthly cards incl. cancelled and amended ones), is upgraded to
  the code under test, migrated twice and compared: every kept record and amount unchanged, no ledger, invoice,
  stock or Material Request document created, no transport invented, no Card role given, every patch ran once, the
  second migrate changes nothing; then legacy machines save, submitted cards load and a first transport submits
  (rolled back). Evidence is the run's `upgrade-rehearsal` artifact. No app code, data or permission change.
- **Equipment chassis and plate numbers are unique per company (FR-080, go-live P1 #120, Owner decision D1).** A
  Card Equipment refuses a chassis number (`serial_no`) or plate number (`plate_no`) that another equipment of the
  same company already uses. Numbers are compared without case, spaces, `- _ / .` or invisible marks (Unicode NFKC),
  with Arabic-Indic digits read as ASCII (new hidden fields `serial_no_key`, `plate_no_key`, indexed with the
  company); empty numbers are never compared; another company may use the same number. The check runs on the server
  (Desk, REST, imports) when the number is set or changed or the company changes, under a CARD lock per company
  (MariaDB named lock; no ERPNext row is locked) and a locking read, so two saves at once keep one equipment. The
  message names the other equipment only to a user who may read it. "Duplicate" no longer copies the two numbers.
  - **Migration:** patch `card.patches.v4_1_0.backfill_equipment_identity_keys` fills the two keys of existing
    equipment (no `modified` change, no Version) and lists numbers that existing equipment already share in the
    Error Log; those records are kept unchanged, an unrelated save of them is allowed, and their number can be
    corrected.
  - No role, DocPerm, setting, accounting or API change. Rollback: revert; the two key columns stay unused.
  - **Fix:** backfill patch passes `page_length=0` so all equipment records are processed, not only the first 20
    (Frappe v16 default page length).
- **Tool Custody screen (issue #113, PR-T3; Owner decisions U-1 to U-5, 2026-10-23).** A new Desk page
  `tool-custody` ("Tool Custody", Card Materials sidebar, before Employee Tool Custody) puts awaiting handovers,
  held tools and history in one responsive screen (desktop, tablet and phone; Arabic right-to-left), with employee
  and tool filters and server paging (25 rows).
  - **Who:** Card Supervisor, Card Manager, Stock Manager and System Manager with custody read (U-3). Card User and
    Card Operator do not see the page or its sidebar row. Default tab by role (U-5): the store side and Card Manager
    start on Awaiting, a supervisor on Held tools; every permitted user can switch tabs.
  - **Actions:** each row shows only the actions the server allows for this user (confirm, not handed over, new
    handover for the rest, return, transfer); the worker gets no action on own custody, and the approver or
    requester of a line cannot confirm it (same rule as the controller, now one function `confirmer_excluded`).
    Confirm is one dialog: quantity, Serial No when the item needs it, Print receipt, signed receipt attachment
    (Handover / Transfer), then the standard Submit with all controller rules. New Handover / Return / Transfer
    drafts fill their defaults (Card Settings store; for a Handover the worker's machine and its project).
  - **Stock (U-4):** the Awaiting tab shows the store quantity read with the user's own ERPNext rights (no figure
    without stock read); confirmation checks the stock again in ERPNext.
  - **Receipt (U-2):** standard print format "Tool Handover Receipt" for Employee Tool Custody: employee, item,
    quantity, equipment / project, issuer, receiver, date and two signature lines; right-to-left in Arabic.
  - **Searches without extra permissions (Owner, 2026-10-24):** the Employee and Store fields of the screen use its
    own Link searches `card.tool_custody.employee_query` and `store_query` (GET): active employees (the page filter
    also finds those who left) and enabled, non-group stores of the companies the user may see for custody, limited
    further by User Permissions on Employee or Warehouse; name and title only, for the screen roles only. The screen
    roles need no Employee or Warehouse read, and none was granted. The rows carry what the dialogs need (Serial No
    flag, receiver name), so the dialogs read no Item or Employee either. Return and Transfer dialogs say whose tool
    it is, which tool and how many are held; a Transfer shows "giver → receiver" in Awaiting, History and the confirm
    dialog.
  - Endpoints `card.tool_custody.context`, `view`, `employee_query` and `store_query` (GET, read only) and `confirm`
    and `move` (POST); custody reads go through `frappe.get_list` (DocPerms and Company User Permissions), writes
    through Employee Tool Custody with the user's own rights. No role, permission, DocType or accounting change; no
    data patch. The review approve message now says that tools wait for the store. Arabic translations for the new
    CARD strings.
  - Known limits: worker digital acknowledgment (T11) is a later phase; a receipt printed before confirmation names
    the person who printed it as issuer; Held totals count only the movements the user may read (the server checks the
    full balance on Return and Transfer); the Held tab reads all submitted movements before paging; the employee and
    store searches apply User Permissions on Company, Employee and Warehouse only (saving still checks the custody
    permissions); the open-record arrow of the Employee and Store fields needs read on those records. Rollback: revert
    the merge (the page, print format and sidebar row stay on a migrated site until removed by hand).
- **Parts fitment, catalog phase 2a (FR-077; Owner decisions Q1–Q11, 2026-10-23)**: which ERPNext Item fits which
  machine. New masters `Card Equipment Make` (CMK-) and `Card Equipment Model` (CEM-, one make and one equipment
  type); a normalised unique key refuses the same make or model written twice ("PC200-8" = "pc 200 8"), also when
  two users save at the same moment. ERPNext Manufacturer (the part maker of Item Manufacturer) is not used for
  machines. Card Equipment gets `equipment_make` and `equipment_model` (permlevel 1: Card Manager writes); the model
  must belong to the machine's make and equipment type; the free-text Brand / Model fields stay as they are and
  nothing is copied. New `Card Equipment Part` (CFP-): a fitment row on an equipment model or on one machine, with
  the DESIGN v4.1 states Pending Technical Review / Confirmed / Not Compatible, evidence source and reference, a
  private evidence file, quantity per use and technical notes. Every new row starts pending; status and audit fields
  are written by the server only (form, REST, `frappe.client`, import). Card Supervisor proposes and documents own
  pending rows; Card Manager or System Manager decides with evidence. **No final self-approval**: a decision by the
  row's proposer (Administrator included) is stored as a first review with reason and evidence file and the row stays
  pending (Pending Second Review) until another Card Manager or System Manager decides. A machine row Confirmed
  against its model's Not Compatible row needs technical notes. Rows are retired with a reason, never deleted; a
  restored row is reviewed again; history in the Version log. Machine rows follow the machine's company (permission
  query and document check); model rows are technical data without a company. Card User and Card Operator get no
  access to fitment rows or evidence files (the search view comes in phase 2b). Read-only Script Report
  "Equipment Make Model Values" (Card Manager, System Manager) lists the free-text brand / model values for manual
  set-up. Card Materials sidebar: Equipment Makes, Equipment Models, Parts Fitment and the report (shown only to
  users whose role may open it). Connections on Card Equipment,
  make and model. Arabic translations for the new CARD strings; generic words keep the Frappe / ERPNext
  translation. Impact: three new DocTypes and two new columns on Card Equipment, created by the DocType sync; no
  data patch; no ERPNext DocType, role or permission change; no accounting or API change (no new whitelisted
  method). Rollback: revert the merge; the new tables and columns stay (empty or kept); no data is deleted.
- **Catalog search (FR-076, phase 1 of the catalog; Owner 2026-10-22)**: CARD Mobile's item picker gets a
  "Browse catalog" dialog over the standard ERPNext catalogue (Item, Item Group, Brand, Item Barcode, Item
  Manufacturer, Item Alternative); CARD adds no item master and no DocType. Search by item name, item code, barcode
  or OEM part number; filter by item group (with its sub-groups) and brand; item image, OEM numbers and the
  standard alternatives (one-way, or both ways when `two_way` is set; pick an alternative directly); server paging
  with "Load more" (no total count). New GET endpoints `card.catalog.search` and `card.catalog.filter_options`
  (reads only). Permissions on the server: a user whose roles read Item gets `frappe.get_list` (his roles, User
  Permissions and rules apply); a Card portal role without Item read (Card Operator, the G1 exception of
  `search_items`, widened by Owner decision D-1 to OEM numbers and alternatives) gets the same item rules with his
  User Permissions (on the record and on every Link field, as `frappe.get_list` applies them) and shares; a test
  compares this read with `frappe.get_list` for the same User Permissions. The restricted read is only for Card
  portal roles: any other user without read on Brand, Item Group, Item Manufacturer or Item Alternative gets none of
  them, and the restricted read returns nothing where Frappe would add permission query rules CARD cannot apply.
  Barcode matches run inside the item query and OEM matches through the same permission path as the OEM numbers
  shown, without a cap, so a hidden item is never found or counted and a visible one is never crowded out. No
  stock, price, supplier or account is returned (the stock hint stays F2-only);
  private image files keep their own access (a placeholder shows when the image cannot load). English UI strings
  with ar, bn, hi and ur translations under the context "Card Mobile"; Item Group names are translated by Frappe,
  item names and brands show as entered. Desk: a "Catalog" row in the Card Materials sidebar opens the standard
  Item list (image view and filters are standard); no Workspace, fixture, role or permission change; its label is
  translated in ar only, like the other Desk labels of CARD.
  `card.materials.search_items` (the inline suggestions of `/cdms` and `/equipment-needs`) now uses the same rules
  and rights (it also matches barcodes and OEM numbers, hides ended items and keeps `%`/`_` literal).
  Data, schema and accounting: no change. (#106, merge `c0ee350`; FR-076 phase 1 only. Not released or deployed;
  target: next release. Real ERPNext integration in a browser not verified.)
  Rollback: revert the merge; the next `migrate` removes the sidebar row; nothing else to clean up.
- **CARD Mobile at `/cdms` — foundation** (planned for v4.1.0): a phone-only Progressive Web App served by CARD
  itself, built like the Frappe HR mobile app (Vue 3, TypeScript, frappe-ui in `frontend/`, built by
  `bench build` into `card/public/frontend` and `card/www/cdms.html`). In-app sign-in with the
  user's ERPNext account (Frappe session and CSRF); the user needs a CARD portal role and an
  Active Employee. Operator screens: Home (machines, open requests), New request, My requests,
  Profile; they call the existing operator endpoints (`get_portal_context`, `search_items`,
  `submit_needs`) and add no business logic. On a computer the same phone UI shows in a centered
  480 px column. Installable: web app manifest with maskable icons, Apple touch icon and iOS meta,
  safe areas; the service worker is served at `/cdms/sw.js` (scope `/cdms/`, `page_renderer`
  hook). Arabic and Urdu right-to-left; English, Bengali and Hindi. Generic words carry the
  translation context "Card Mobile", so they never override Frappe or ERPNext translations.
  Real iPhone and Android installation is **not yet tested**.
- GET `card.mobile.get_session_context` (the signed-in user's CARD Mobile context; reads only).
- **Diesel price lock per company (FR-002)**: a Project Diesel Fill takes its price per litre from the
  company's row in Card Settings and users cannot type another one. No new fill is saved without an approved
  price. A price exception needs the role in Card Settings `diesel_price_exception_role` (default Accounts
  Manager) plus write rights on the fill, and a mandatory reason; the fill keeps the company price it replaced,
  who approved it and when (also in the Version log). A zero price needs `diesel_zero_price_role` (empty by
  default = nobody). Submitted and cancelled fills are never repriced, and a saved draft keeps its price when
  the company price changes (it only shows the current price); a new company price applies to new fills only.
  Drafts saved before this change keep their price and, when it differs from the company price, wait for an
  explicit choice before submit. Every change of a saved draft's price (setting or changing an exception,
  "Remove price exception", "Use company price") needs the exception role and a written reason; the server
  records the old and new price, the user, the time and the reason (comment, Version and log). A plain save or
  a REST call cannot end an exception. No data patch: existing rows are unchanged.
- **Codecov coverage upload (CI only):** CI already measured coverage but nobody could see it. The "CARD unit
  tests" job now uploads the report that `run-tests --coverage` writes (`sites/coverage.xml`) to Codecov with
  `codecov/codecov-action@v5` and the `CODECOV_TOKEN` repository secret, so each pull request shows its coverage.
  A failed upload does not fail the job (`fail_ci_if_error: false`). The new `codecov.yml` makes the Codecov
  statuses informational only. It also keeps `tests/`, `test_*.py` and `patches/` out of the report (Frappe already
  omits some of these paths). No app code, permission, accounting, data or API change. (#93) Rollback: revert the
  merge.
- **Codecov coverage badge (documentation only):** `README.md` shows the Codecov coverage badge next to the CI and
  release badges, so readers see the Python test coverage of `main` (CARD Mobile `frontend/` is not measured). The
  repository is public, so the badge URL has no token.
  No app code, permission, accounting, data or API change. (#94) Rollback: revert the merge.
- **Security tests for the coverage program, Batch 1a (tests only):** new and stronger tests for the Asset link
  endpoints (`get_asset_prefill`, `create_equipment_from_asset`, `available_assets_query`) and the equipment Asset
  link, `get_shift_heatmap`, `get_equipment_location`, `refresh_supplier` / `refresh_customer`, `party_figures`,
  `get_card_diesel`, the company scoping of assignments, registries, party and diesel-fill link queries, the monthly
  card company guard, the operator request rules and the operator page guest redirect. Each deny has a permitted
  control. The Asset tests build their own fixtures, so they run in CI instead of skipping. `card/install.py`:
  `before_install` / `after_install` are excluded from coverage (`# pragma: no cover`) because they run at
  `install-app`, before coverage measurement starts. No behaviour, permission, accounting, data or API change.
  (#96) Rollback: revert the merge.

### Changed
- **Tool handover confirmation (issue #113, PR-T2; Owner decisions T1, T2, T2b, T5–T9, H-1–H-3, H-5–H-7,
  2026-10-23).** Management approval and the physical handover are now separate steps:
  - **Approval** (`card.materials.approve_review`) of a Tool line makes a draft Employee Tool Custody Handover for the
    request's worker, with the item, approved qty, line warehouse, project and equipment, linked to the review line.
    It is "Awaiting handover": it moves no stock and counts for nobody. A tool from the store gets no Material
    Request any more (before: a draft Material Transfer MR, and a second move by the custody record). A bought tool
    keeps its Purchase MR and gets the same draft. The approver also needs create permission on custody records.
  - **Confirmation** is the standard Submit of the custody record, by the store side. For a Handover or a Return
    the Stock Entry store ↔ custody store is inserted **and submitted** in the same transaction, with the
    confirmer's own ERPNext rights. ERPNext refuses a store without stock and the whole confirmation rolls back.
    So the confirmer needs custody submit **and** Stock Entry submit permission (Stock Manager, or a Card Supervisor
    / Card Manager who also has Stock User). No role or permission was added (T2b, H-5).
  - **Evidence:** a Handover and a Transfer need a signed receipt (`handover_receipt`): a private file uploaded to the
    record, signed by the receiving employee and the issuer (H-1, H-3). CARD records that the file was attached; it
    does not verify signatures. `handed_by` / `handed_on` record who confirmed and when.
  - **The signed receipt stays private and on its record** (`card.custody_receipt`, File hooks `before_validate` and
    `before_insert`; Employee Tool Custody `protect_attached_files`). Frappe shares one disk file and URL between
    File rows with the same bytes, and making any of them public makes all of them public. A file's owner can also
    make it public or delete it. Found by a probe on an isolated copy: the uploader could publish the receipt to
    Guest or delete it, and a reader could re-upload the downloaded bytes onto the receipt's file. Now the
    receipt, and any file that shares its content or URL, cannot become public; no second File row may carry its
    content or URL outside a custody record that names it (an Amend, or the uploader reusing one signed scan for
    several of his drafts), and no public copy at all; a receipt cannot be detached from its record (its owner can
    edit the File's attached_to fields); and a receipt of a confirmed or cancelled record cannot be deleted (a
    cancelled movement with a receipt is not deletable either: Frappe removes the disk file inside File.on_trash,
    so only its earlier permission check can keep it; Administrator, whom Frappe does not check, is the exception). A file
    is a receipt when a custody record names its URL in `handover_receipt` (the record decides, not the File row);
    other attachments keep Frappe's behaviour. An unattached file counts as the receipt only when the user uploaded it
    after the record was made (not an old scan). Other files
    keep Frappe's behaviour. No Frappe setting or core change. Limit: a user who may read the receipt can still
    save it and share it outside CARD; a copy that Frappe rebuilds from decoded text is a separate file.
  - **Date:** a confirmed Handover or Return is dated the day it is confirmed, the day its Stock Entry posts.
  - **Amend** only a cancelled movement of the same company that the user may amend (an amendment copies the
    attachments of the record it amends); `amended_from` never changes on an existing record. A receipt's File
    row keeps its URL, and no file sharing a receipt's content changes its public / private state (Frappe would
    change it, and the URL, on every row with that content).
  - **One tool leaves custody once:** a Return, Transfer, Loss or Damage takes a row lock on the worker and reads
    the balance again with a locking read, so two movements at the same moment cannot take the same tool twice.
  - **Reviewed drafts:** the store side may choose another store of the company and lower the quantity; the
    quantity is checked against the approved rest also when a draft is saved.
  - **Separation of duties** (server): the worker(s), the requester, the user who entered the request for the
    worker and the approver of the review cannot confirm. Administrator is not exempt (H-6).
  - **No double handover:** the custody row and the review line are locked during the confirmation. The quantity
    is checked against approved minus handed. A partial confirmation leaves a new draft for the rest (T6). The
    review links, the status and the confirmation fields are written by the server only.
  - **Failed handover:** `card.materials.close_tool_handover` (POST; store side or Card Manager) closes a waiting
    draft as "Not handed over" with a mandatory reason. The draft is then read only and never submitted.
    `card.materials.make_tool_handover` (POST; Card Manager only, H-2) makes a replacement draft for the rest of the
    line. It refuses a line approved before this change, because that line's Material Transfer MR already moved the
    tools. The worker cannot close their own handover. A reviewed handover cannot be deleted or amended. Desk buttons
    for these two actions come with PR-T3.
  - **Cancel:** cancelling a Handover or Return confirmed this way cancels its own submitted Stock Entry in the same
    transaction (ERPNext refuses to cancel an entry while a submitted custody record links it) and gives the qty back
    to the review line. The user needs Stock Entry cancel permission. An older record keeps "cancel the Stock Entry
    first". Known limit, unchanged by this PR: when the stock team has submitted that older entry, neither can be
    cancelled from the app.
  - **Unchanged:** Loss and Damage (draft Material Issue for the stock team; their approval comes in a separate PR,
    H-4), custody reports and Part lines.

  Effect on supervisors today: a Card Supervisor can still create and edit custody drafts of every movement. Without
  Stock User they can no longer submit a Handover or a Return themselves (the store side confirms). A Handover or
  Transfer also needs the signed receipt, and nobody confirms a movement of their own custody.

  Existing data (H-7): no patch and no data change. Open tool Material Transfer MRs stay for the stock team to close.
  On the dev site there are no custody records and no such MRs. Production was not inspected (needs a separate
  read-only approval).

  New fields: Employee Tool Custody `handover_status`, `handover_receipt`, `not_handed_reason`, `handed_by`,
  `handed_on`, `review`, `review_item`; Equipment Needs Review Item `tool_custody`, `handed_qty` (the DocType sync adds
  them). Arabic translations for the new CARD strings.

  Tests: `test_v4_materials` (approval drafts, store-side confirmation with a submitted entry, supervisor without
  stock rights, separation of duties, partial, store without stock rolled back, bought tool, closed and replaced
  handover, server-only fields, cancel, return and transfer with evidence, receipt file rules, other-company user;
  a cancel refused while later transfers or returns use the tools, or while the tools are no longer in the custody
  store (ERPNext refuses the reverse move, everything rolls back); cancel of a partial handover; who can open the
  signed receipt)
  and `test_tool_handover_concurrency` (two database connections: one replacement draft, one transfer).

  Rollback: reverting the code leaves the new columns empty and harmless. Custody records confirmed with this version
  keep their submitted Stock Entries; drafts made by approvals stay drafts (close or delete them by hand after a
  revert).
- **Go-live priority rule (documentation only):** `AGENTS.md` has a new "Go-live priority" section. Issue #118 sets
  the order of release work (P0 to P8); work stays on the current phase, optional improvements go to the backlog,
  and a phase closes only after real use is accepted (CI, merge or QA is not LIVE). The existing approval ladder,
  backup and rollback rules are unchanged. No code, data, permission, accounting or API change. Rollback: revert
  the commit (documents only, nothing to restore).
- **Agent skills rule (documentation only):** `AGENTS.md` has a new "Skills" section. Before each development or
  review task, an agent loads the official Frappe skills that fit the task with its Skill tool (`frappe-ui` for CARD
  Mobile), records them under `SKILLS_LOADED` in its report, and stops with `SKILL NOT FOUND` when a required skill
  is missing. Reason: agents that start inside the repository did not see this rule. No code, data, permission,
  accounting or API change. Rollback: revert the commit (documents only, nothing to restore).
- **CARD Mobile Home: the equipment list uses the frappe-ui `List` family** (`frontend/src/pages/Home.vue`;
  `List`, `ListRows`, `ListRow`, `ListCell` from `frappe-ui/list`, frappe-ui 1.0.2 as before). Reason: first step of
  the incremental adoption of official frappe-ui components in CARD Mobile. Same data in each row (equipment name or
  code, project), not clickable as before. Look: rows are at least 68 px and grow with large fonts; the dividers start
  at the text, not at the icon. No change to
  permissions, accounting, data, prices, the API or the server. Rollback: revert the commit (frontend only; a new
  `bench build` is needed on a site that ran it).
- **Change, versioning and rollback policy (documentation only; target: next release):** new binding
  [Change, Versioning & Safe Rollback Policy](docs/governance/CHANGE-VERSIONING-ROLLBACK-POLICY.md) (commits,
  CHANGELOG and Feature Registry duties, SemVer and release requirements, safe rollback, task closing, approval
  ladder), a public [deployment record](docs/releases/DEPLOYMENTS.md) (versions only), and `AGENTS.md` /
  `CLAUDE.md` at the repository root so agents find the rules. Pointers added to RELEASE-POLICY.md,
  FEATURE-REGISTRY.md and CONTRIBUTING.md. No code, data, permission, accounting or API change; no past tag or
  release changed. Rollback: revert the commit (documents only, nothing to restore).
- **Card Settings layout (simplified):** the diesel price per litre shows on top of "Diesel Settings" as one
  clear value with a "Change price" button for users who may edit it (the value is still
  `Card Company Settings.diesel_unit_price`; a company picker appears only when the user has several
  companies; users who cannot read the price do not see the box). The main diesel section keeps only the
  supplier policy and the supplier. Transport prices per project move to "Transport Settings", cost centers
  per workshop to "Warehouse & Cost Centers", and the four role fields to "Advanced Permissions", shown only
  to users who may change them. No field, permission, validation or stored value changed; two field help
  texts were removed.
- **Apps screen (G4):** the Card entry is hidden from Website Users and from users who can read
  none of the CARD Desk documents (Card Equipment, Card Monthly Card, the supplier and customer
  registries, Equipment Transport, Project Diesel Fill, Equipment Needs Review, Employee Tool
  Custody) — operators, for example — as Frappe HR does; a second entry, *Card Mobile*, opens
  `/cdms` for users with a CARD portal role and an Active Employee. An operator who signs in at
  `/login` lands on Frappe's apps screen (`/apps`), where Card Mobile is offered and the Card Desk
  entry is not (verified on a dev site, Frappe 16.51.1).
- **Operator item search (G1):** `search_items` lists only enabled stock or purchase items (no
  templates), 20 at most, with code, name and unit only — the documented exception to the
  operator's lack of Item read permission.

### Fixed
- **CARD tests no longer rewrite the bench-wide translation files.** `test_mobile`'s Card Mobile translation test
  called Frappe's `compile_translations`, which writes `sites/assets/locale/ar/LC_MESSAGES/card.mo` for the whole
  bench, so a test run from any branch changed the Arabic translations every site of that bench shows (found on the
  QA bench on 2026-10-23). The test now compiles Card's Arabic catalogue in its own process, with Frappe's compile
  step, into a temporary folder and reads it from there; no `.mo` file of the bench is written. It still clears and
  refills the site's translation cache while it runs (also before this change), and clears it again at the end,
  also on error. Test-only change: no product, permission, data or API impact. Rollback: revert the commit.
- **Tool lines and tool custody: item type and company checks (issue #113, PR-T1; Owner decisions T3, T4,
  2026-10-23).** A tool goes into employee custody, so a Tool line of an Equipment Needs Review with an approved
  quantity must be a stock item and not a fixed asset; the review refuses it on save and `card.materials.approve_review`
  checks it again before it makes any Material Request (the Item can change after the review). Before, a non-stock
  Tool line reached a Material Request that ERPNext could never fulfil, and a fixed asset was refused only later by
  the custody record. Setting the approved quantity to 0 still refuses the line; Part lines are not changed. Employee
  Tool Custody now refuses a non-stock item on a Handover when it is saved (before, it failed only when its Stock
  Entry was made); other movements keep only the fixed-asset check, so a tool already held can still leave custody.
  Every linked record must belong to the employee's company: the receiving employee of a Transfer (before, a tool
  could be transferred to an employee of another company), the warehouse, the project, the equipment and, for
  movements that move stock, the custody store of Card Settings. Shared check `card.materials.tool_item_error`. Two
  new CARD strings with Arabic translations. Tests (`test_v4_materials`): `test_a_tool_line_must_be_a_stock_item`,
  `test_a_tool_line_cannot_be_a_fixed_asset`, `test_approval_checks_the_tool_item_again`,
  `test_custody_refuses_a_non_stock_item`, `test_custody_stays_in_the_employees_company` (they fail on main and pass
  with the change) and `test_a_held_tool_can_still_be_transferred_after_its_item_changed`. Impact: validation only;
  no permission, workflow, schema, accounting or API change; existing submitted records are not checked again (only
  a new save, an amend or a new movement). Rollback: revert the commit; no data to restore.
- **CARD Mobile: the Part / Tool choice of a request line is shown (PR #112).** `NewRequest.vue` passed the two
  kinds to frappe-ui `TabButtons` as `buttons`; frappe-ui 1.0.2 reads `options`, so the choice rendered empty and
  every line was sent as "Part" — an operator could not ask for a tool from CARD Mobile (since the first CARD Mobile
  commit, 683bfc4). The prop is now `options`. Tests: vitest (the page gives the kinds Part / Tool to `TabButtons` as
  `options`; the request sent to `card.materials.submit_needs` carries the chosen kind); `test_v4_materials`:
  `test_operator_asks_for_a_tool` (the server stores Tool / Part), `test_a_tool_stays_a_tool_through_review_and_approval`
  (the review keeps the kind; approval makes a Material Transfer to the tool custody store) and
  `test_a_tool_needs_the_custody_store_before_approval`. Browser check on a local build with test data (no ERPNext) at
  8 widths from 320 to 1440 px, English and Arabic. No server, permission, data or API change; tool lines from CARD
  Mobile now reach review, so approving them needs the tool custody store in Card Settings (Materials), as for tool
  lines from Desk or the older worker page. Lines sent from CARD Mobile before this fix stay "Part"; the fix does not
  change them. Rollback: revert the PR #112 commits; tool lines and draft Material Requests made after the fix stay.
- **The report row of the Card Materials sidebar now reaches upgraded sites (FR-077).** PR #108 added the
  "Equipment Make Model Values" row but kept the file's `modified` time. Frappe imports a standard Sidebar on
  `migrate` only when the file is newer than the stored document, so a site that already had the three FR-077 rows
  kept them and never got the fourth (found on the dev site after the merge; a fresh install was not affected).
  The file's `modified` time is now later, and `test_v3_navigation` now says "bump it" when stored rows differ from
  a file that is not newer than the stored sidebar. Impact: the next `migrate` replaces the shipped Card Materials
  sidebar (14 rows); site and user customizations are kept (they are stored in `Custom Sidebar`); no permission,
  data, accounting or API change. Rollback: reverting the commit does not remove the row from migrated sites (the
  older file time is never imported again); a later sidebar change must set `modified` after 2026-10-23 13:00.
- **Two assignments of one machine at the same time no longer overlap (D4, FR-075).** The overlap check of a
  Card Equipment Assignment was a plain read. Under MariaDB REPEATABLE READ (Production: MariaDB 10.6) two
  requests for the same machine that ran at the same time both saw "no overlap" and both saved: two new
  assignments, or a new assignment while a transport cancel reopened the previous one. The check now locks the
  machine's Card Equipment row first, so a second writer of that machine waits, and then reads the machine's
  assignments with a locking read, which returns the latest committed rows. The second request is refused with
  the normal overlap message. On a MariaDB server with `innodb_snapshot_isolation` ON (the 11.8 default) the
  refused request can end with a "record has changed" deadlock error instead; nothing of it is written. The
  `equipment` field of Card Equipment Assignment gets a database index (`search_index`), so the locking read
  locks that machine's rows and the index gap next to them, not the whole table; `bench migrate` adds it
  (`ADD INDEX equipment_index`), no patch. Run the migrate before the new code serves requests: without the
  index the locking read locks every assignment row. Affected: `CardEquipmentAssignment.validate_no_overlap`
  (manual saves, Equipment Transport submit and cancel). Not changed: what counts as an overlap, transfer dates,
  permissions, company rules, cards, billing and accounting. Residual (no overlap, nothing written): a save of an
  existing assignment locks that row before the machine row (Frappe `check_if_latest`), and a new assignment
  locks the machine row first, so the two at the same moment, or two transports of several machines in
  opposite order, can deadlock; the database rolls one back (HTTP 508, "try again"). Branch
  `fix/assignment-overlap-lock`, pull request not opened yet. Impact: permissions none, accounting none, data
  none (existing rows unchanged), API none, schema one index. SemVer impact: PATCH. (Target: next release.
  Rollback: revert; the index is harmless if kept, and a later release without `search_index` drops it.)
- **Diesel fill for Card User (P0):** a user with only the Card User role could not finish a Project Diesel Fill
  in the Desk. The Project, Cost Center and Supplier lists failed with "Insufficient Permission" (the role has no
  permission on those ERPNext masters), and the mandatory Supplier stayed empty and hidden when the user may not
  change it. The form now searches through `fill_link_query` (GET): only users who may create or edit a fill; the
  fill's company, which the user must be allowed to see; enabled leaf cost centers; the user's User Permissions;
  the Settings supplier only for users who may not change it; names and titles only. The form fills in the Settings
  supplier. The save refuses a project or cost center of another company, a group or disabled cost center, and a
  newly chosen disabled supplier, also through REST. No DocPerm, role or User Permission was changed. Impact:
  permissions — a fill user now sees the names and titles of the projects, leaf cost centers and suppliers the
  query allows, through the fill form only (the method checks fill rights and company itself); API: one new GET
  method, `fill_link_query`; accounting none; data none. (#84, merge `85ad66d`; FR-001, FR-038 (diesel fills
  only). Target: next release. Rollback: revert the merge; no schema, migration or data change. A code revert does
  not remove or change diesel fills already saved.)
- **Arabic: CARD no longer overrides the ERPNext translations of "Model" and "Unallocated".** CARD loads
  last, so a generic word in `card/locale/ar.po` replaces the Frappe/ERPNext translation on the whole site, against
  the rule that the CARD locale carries CARD strings only. ERPNext `version-16` now translates both words
  («الطراز», «غير مخصص»), and the guard `test_no_generic_msgid_overrides` failed in CI. The two CARD entries are
  removed; the test is unchanged. Visible change in Arabic: the Card Equipment field "Model" shows
  «الطراز» (was «الموديل») and the diesel consumption report row without equipment shows «غير مخصص» (was «غير مخصّص»).
  Impact: permissions, accounting, data and API none. SemVer impact: PATCH. (Target: next release. Rollback: revert;
  locale only, no schema, data or migration change.)
- **Arabic: CARD no longer overrides the Frappe translation of "Owner".** Frappe `version-16` now translates
  "Owner" as «مالك» (crowdin sync, merged 2026-10-22), and the CARD entry «المالك» replaced it on the whole site, so
  `test_no_generic_msgid_overrides` failed in CI. The CARD entry in `card/locale/ar.po` is removed; the test is
  unchanged. Visible change in Arabic: the Card Monthly Card field "Owner" (the supplier link) shows «مالك» (was
  «المالك»). Feature Registry not changed: no registry row covers the translation layer (same as the "Model" entry).
  Impact: permissions, accounting, data and API none. SemVer impact: PATCH. (Branch `fix/i18n-owner-msgid`. Target:
  next release. Rollback: revert; locale only, no schema, data or migration change.)

### Security
- **The equipment Asset picker follows the ERPNext Asset permissions (FR-079).** The Asset field of Card Equipment
  (and "Create from Asset") now lists Assets through `frappe.get_list`: only for a user who may create or edit
  equipment and read Assets, with the Asset User Permissions and the Asset company scope applied, as the save of
  the link already required. When an Asset is already linked, the other equipment is named only to a user who may
  read that Asset. `card.api.available_assets_query` declares `methods=["GET"]`. No role, DocPerm or setting
  change: a user without Asset read sees no Asset list (such a user could not save a link before either).
  Accounting, data and the API shape are unchanged. (#117) Rollback: revert the merge.
- **The equipment needs stock hint follows the user's stock rights (F2).** The supervisor's review stored
  the stock on hand on every line, read without any permission check, so every reader of the review
  (Card User included) saw stock quantities in the form, REST, report view, export and print, and the
  Equipment Needs Summary report showed them to every report role, summed over every company's
  warehouses. Stock is now read with the user's own ERPNext rights and shown only to a user whose roles
  read Bin and Warehouse (a shared Bin or an if_owner read does not count): only the warehouses he may
  read (Company and Warehouse User Permissions apply), limited to the review's company on the form and to
  the report's companies in the report. A warehouse he may not read gives no figure, never a false 0. The
  form shows the figure live (`card.materials.review_stock`, GET, needs read on the review); the report
  removes the column for a user without stock rights. The review line no longer stores it (`stock_qty`
  stays as an empty, print-hidden column); patch `v4_0_0.clear_review_stock_qty` clears the stored
  figures. Affected: `card/materials.py`, Equipment Needs Review (controller, form script), Equipment
  Needs Review Item (`print_hide`), Equipment Needs Summary. Permissions: none widened; a supervisor or manager without an
  ERPNext stock role no longer sees the hint. Accounting: none. Data: derived hint figures cleared; quantities,
  requests and Material Requests untouched; old review Versions keep the figures they recorded (kept as audit
  history, counted by the patch). API: new GET `card.materials.review_stock`. Rollback: revert the commit;
  the cleared hints are not restored (the next review save would store them again on the old code). FR-074.
- **Equipment assignments follow the user's company.** A Card Equipment Assignment has no Company field,
  so a Company User Permission never reached it: a user limited to one company could list, open and
  search the assignments of another company, and a Card Manager limited to one company could create and
  change them through the API. An assignment now belongs to its equipment's company for lists, link
  search, single reads and saves (`has_permission` + `permission_query_conditions`); a saved row can
  neither be changed by another company's user nor moved between companies. Unrestricted users,
  System Manager and Administrator are unchanged; transports still open and close assignments; no
  role gains a permission. (#85, merge `735d126`; FR-070. Target: next release. Rollback: revert the merge;
  no schema or data change.)
- **Monthly cards follow the user's company (D2).** Frappe checks the create and write permission on the
  values the client sends and only then fills a card's company from its equipment, so a user limited to
  company A who left the company empty could create a Card Monthly Card for company-B equipment, move an
  own draft card to company-B equipment, or take over a company-B draft card (Desk, REST, `set_value`).
  A `has_permission` hook now denies any card whose sent company or new equipment, or whose saved company,
  belongs to a company the user may not see (the Company User Permissions that apply to cards); it covers
  read, create, save, submit and cancel. Users without a Company User Permission (System Manager included)
  and Administrator are unchanged; no role gains a permission; no schema or data change. (#90,
  merge `9aa9184`; FR-071. Target: next release. Rollback: revert the merge; no schema or data change.)
- **Equipment transports follow the user's company (D3).** A transport checked that each machine belongs
  to its company, but not the project it goes to: a company-A transport could name a company-B project
  and take that project's cost center (submit was already refused by the assignment company check), and a
  user limited to company A could take over a company-B draft transport by sending company A (REST save,
  `set_value`). The transport's project (destination, or the project left on a return to the supplier)
  must now belong to the transport's company, for every user. A `has_permission` hook denies a transport
  whose sent or saved company (or, with no company sent, whose machines or project) belongs to a company
  the user may not see (the Company User Permissions that apply to transports); it covers read, create,
  save, submit and cancel. Transport costs, splits, prices, postings and transfers are unchanged; users
  without a Company User Permission and Administrator are unchanged; no role gains a permission; no schema
  or data change. (FR-072. Target: next release. Rollback: revert the commit; no schema or data change.)
- **Period lock: request keys that are not date fields are ignored (partial fix).** The lock looked for
  `to_date`, then `date`, then `posting_date` on the document as sent. Project Diesel Fill and Equipment
  Transport have no `to_date` field, but Frappe keeps any extra key of a request (`frappe.client.save` and
  `submit`, REST `PUT`, Desk save, submit and cancel), so a request with `"to_date": "2999-01-01"` could save,
  submit or cancel a fill or transport dated inside the locked period. A date key is now read only when it is a
  field of the DocType. This closes only the bypass through keys that are not real date fields; a cancel
  request that changes a real date field is a separate fix. Card Monthly Card (its `to_date` is computed from
  the month), the override role and the lock date are unchanged; no role gains a permission. (#97, commit
  `bec863a`, merge `2b7debf`; not released or deployed; FR-050. Target: next release after v4.0.0. Rollback: code only, revert
  the merge commit; no schema, data, fixture or migration change.)
- **Period lock: changing a document's date cannot get round the lock.** A save or submit was judged by
  the new date only, so a draft dated inside the locked period could be moved to an open date (or submitted
  with one) in the same request. On cancel Frappe skips `validate` and stores the values the request sent
  before `on_cancel` runs, so a Desk cancel request (`savedocs`, action Cancel) that changed a real date field
  (`to_date` of a Card Monthly Card, `date` of a Project Diesel Fill or Equipment Transport) could cancel a
  document of a locked period and leave the sent date on it. Now: a save or submit is refused when the date
  stored before the request or the new date is in the locked period; a cancel is judged by the stored date,
  and a cancel request that changes a period-lock date field is refused in every period (also for the
  override role), so a cancelled document keeps its original date. The override role still allows saving,
  submitting, moving and cancelling inside the locked period; normal work in open periods, delete and
  update after submit are unchanged (Frappe already refuses date changes after submit); no role gains a
  permission. Functions: `card/period_lock.py` `enforce`, `on_validate`, `on_cancel`; 1 new Arabic message.
  (#97, commits `3fbed47` and `c3d143a`, merge `2b7debf`; not released or deployed; FR-050. Target: next
  release after v4.0.0. Rollback: code only, revert the merge commit; no schema, data, fixture or migration change.)
- **Equipment transport rows are written through the transport only.** `POST`, `PUT` and `DELETE`
  `/api/resource/Equipment Transport Item` and `frappe.client.save` of a row saved one row alone (also
  when sent with docstatus 2, which Frappe treats as a cancel without any validation): Frappe
  checked only the transport's permission and skipped the transport's checks (company, movement,
  duplicates, cost shares, assignment links). A user limited to company A could so add a row with a
  company-B machine and its assignment to a submitted company-A transport, and cancelling the transport
  then deleted or reopened company B's assignment. A row written alone (insert, save, update after
  submit, delete) is now refused; the transport's own save, submit, cancel and delete and the REST calls
  that go through the transport (`frappe.client.insert`, `set_value`, `delete` of a row) are unchanged.
  Cancel now undoes only the assignments the transport itself wrote: of the row's machine, of the
  transport's company, on its project and date, and claimed by no other submitted transport. When a row
  links an assignment that was changed after the transport or never written by it, the cancel is refused
  with a message (the transport stays submitted), so a move is never half undone; an assignment deleted
  since has nothing to undo and is passed over. A cancel is also refused while a later move of the same
  machine relies on it, including a second move on the same date (it closed the assignment this transport
  opened, or opened its own); cancel the later move first. An assignment the transport opened and someone
  closed since counts as changed. The cancel reads the machine's transport rows and the assignments with
  a row lock, so it sees a move of the same machine submitted meanwhile (`card/transfer.py` `_depends_on`,
  `_written_by`). A cancel request that
  changes the transport's details or rows (a save with docstatus 2 stores what the request sent) is
  refused; the transport is cancelled as approved. No change to transport cost, cost bearer, split, price, cost center or
  postings; no role gains a permission; no schema or data change. (Branch
  `fix/transport-item-standalone-rows`, commits `771aa63` and the same-date cancel fix; not pushed, merged, released or deployed;
  FR-073. Target: next release. Rollback: revert the commit; no schema or data change.)

### Migration
- From v1.0.1 (the version on the first production site) the upgrade runs, once each, the patches of v1.2.0,
  v1.2.1, v1.2.2, v3.0.0, v4.0.0 and this release (21 patches; 24 CARD patches in total). Rehearsed on frappe
  16.51.1 / ERPNext 16.50.0 with synthetic v1.0.1 data shaped like a site in use (workflow
  `upgrade-rehearsal.yml`): every machine, assignment, monthly card, day row and amount unchanged; no GL, payment,
  stock, invoice, journal or Material Request document created; no transport created for past months; no user
  given a Card role; a second migrate changes nothing.
- New in this release: `v4_0_0.clear_review_stock_qty` (empties the stored stock hint of reviews made before the F2
  fix) and `v4_1_0.backfill_equipment_identity_keys` (comparable chassis / plate keys; numbers already shared are
  listed in the Error Log and kept).
- New DocTypes since v4.0.0: Card Equipment Make, Card Equipment Model, Card Equipment Part; new Desk page
  `tool-custody`; new columns on Card Equipment, Employee Tool Custody and the needs request / review items.
- Old code cannot run on the migrated data: rollback = restore the pre-upgrade backup (only while no new business
  record was entered), otherwise fix forward.
- After an upgrade from v3.0.0 or older: record the first transport of every working machine before its next
  monthly card (a monthly card needs an approved transport for the month); past cards stay as they are. Set the
  ERPNext cost center of every project that receives equipment.

### Known limitations
- CARD Mobile (`/cdms`) is built and served, but not yet tested on real phones; it is not part of the first
  production go-live (P1–P3).
- Fitment phase 2b (PR #110) is not in this release.
- Material Requests, Stock Entries and invoices made by CARD stay drafts; ERPNext users submit them.
- Published ≠ deployed: this release is not yet deployed to any production site.

## [4.0.0] — 2026-10-19

Equipment materials (Owner plan `2026-10-19_card-equipment-materials-phase1-plan.md`): the operator
named on a machine asks for its needs, the supervisor reviews and consolidates them, management
approves, and the approved lines become standard ERPNext Material Requests. Requires v3.0.0.

### Added
- **Operator page `/equipment-needs`** (mobile-friendly, the user's own Frappe account, no Desk needed):
  the operator picks one of his machines (named on the equipment or on its monthly card this month)
  and asks for parts/consumables or tools with quantity and reason; he sees his recent requests and
  their status. Server-rendered and translated by Frappe (English source; Arabic, Bengali, Hindi,
  Urdu). New role **Card Operator** — operators see only their own requests; the page sends the
  session's CSRF token with every request.
- **Equipment Needs Request**: one request per machine; project from the machine's approved
  transport; the operator, the person who entered it and "on behalf" are kept; an item asked again
  for the same machine within the Settings window (default 30 days) is flagged for review only.
- **Equipment Needs Review** (new role **Card Supervisor**): pulls the project's submitted requests;
  keeps the requested quantity unchanged and records the quantity found on site, the approved
  quantity, the site inspection (or "not inspected"), the supply route (from store / buy for the
  project) and the warehouse; stock on hand shown per line.
- **Management approval** (Card Manager): creates draft ERPNext Material Requests — Purchase (buy
  for the project), Material Issue (from store) or Material Transfer to the tool custody store
  (tools) — each row with item, project, cost center and the Card Equipment dimension (parts).
  ERPNext's own "Make Stock Entry" keeps the equipment and project, so the cost reaches the machine
  only when stock is issued to it. CARD writes no GL entry.
- **Employee Tool Custody**: handover, return, transfer between workers, loss and damage of
  returnable tools, with one shared custody store (no warehouse per worker); handover/return create
  a draft Material Transfer, loss/damage a draft Material Issue and a review flag — never a salary
  deduction or HR violation. Fixed-asset tools stay on the ERPNext Asset (custodian / Asset Movement).
- **Reports**: Equipment Needs Summary (the consolidated list for management, with each machine's
  share), Equipment Consumption (issues + non-stock purchase lines, each counted once), Worker
  Custody (returnable tools + assets with a custodian), Repeat Equipment Requests.
- **Launcher**: a "Card Materials" entry with its sidebar; Card Settings gets a Materials tab (main
  store, tool custody store, repeat window).

### Security
- Operators reach only their own machines and requests (record rules on Desk, REST and the page);
  supervisors limited by a project User Permission see only those projects, in documents and in
  the Equipment Needs Summary / Repeat Equipment Requests reports.
- The operator page gives the session its CSRF token, so every request it sends is CSRF-checked.
- Approval creates the Material Requests with the approver's own ERPNext rights (no permission
  bypass); approval fields and requested quantities cannot be written by hand or through REST;
  a second approval is refused under a row lock, so Material Requests are never duplicated.
- A custody cancel removes only the draft Stock Entry that movement created.

### Migration
- Patch `v4_0_0.ensure_materials_roles` creates Card Supervisor and Card Operator and sets Card
  Operator to no Desk access once. New DocTypes only; nothing existing is changed or deleted.
- Before use on a site: link worker Users to their Employee records, give operators the Card
  Operator role, set the two stores in Card Settings → Materials, and make sure the Card Equipment
  accounting dimension exists (without it the requests work but rows carry no equipment).
- CARD roles add to ERPNext's own permissions; they do not replace them. Approvers (Card Manager) also
  need the right to create Material Requests (for example Stock User or Purchase User): the requests
  are made with the approver's own ERPNext rights. Supervisors working in Desk need read access to
  projects, warehouses and employees (for example Projects User + Stock User). Card Supervisor gets
  read-only access to Card Equipment; limit it per company with standard User Permissions.
- An operator linked to an Employee also gets ERPNext's standard Employee role, which opens Desk; the
  operator still sees only his own requests and no equipment, stock or custody records.

### Known limitations
- Material Requests and Stock Entries are created as drafts; the buying/stock team submits them.
- The Equipment Consumption report needs `report` access on Card Equipment, which Card Supervisor
  does not have: supervisors get "not permitted" there (management, Card User and stock roles run it).
- Custody movements create their draft Stock Entry for the stock team without the creator's own
  stock rights (drafts only; submitting needs the stock role).
- The DAWM worker spare-parts flow is not used for equipment needs (Owner decision) and is not
  changed by CARD.

## [3.0.0] — 2026-10-19

Major release: a unified navigation (CARD launcher) and the first data-flow changes of the
"CARD Unified UX" design — transports drive where a machine is, the monthly card follows the
approved transports, and an owned machine takes its details from its ERPNext Asset. Built and
verified on **frappe 16.51.1 / ERPNext 16.50.0 / HRMS 16.51.0**, which have `Dock` and app-shipped
`Sidebar` documents. The oldest frappe version with both has not been determined (**Unknown**), so
check the frappe version of a site before upgrading it. The version number jumps from 1.2.2 to
3.0.0 by owner decision; no 2.x release exists.

### Added
- **CARD launcher.** The app ships a `Dock` with nine entries — Dashboard, Equipment, Movement &
  Transport, Operating Units, Operation Cards, Expenses, Suppliers & Customers, Reports, Settings —
  each opening its own sidebar of existing documents and reports. The Dashboard sidebar is reduced to
  the home page, monthly cards and transports.
- **One transport, several machines.** An Equipment Transport lists the equipment it moves in an
  equipment table. The trip cost is split equally across the equipment; any share can be edited, and
  the shares must add up to the trip cost. Submitting moves every listed machine to the project, and
  cancelling reverses each one. The monthly supplier posting carries one transport line per machine, so
  each machine gets its own share on the equipment dimension (the total is unchanged).
- **Simplified transport entry.** Pick the equipment ownership and supplier to narrow the equipment
  list (all of the supplier's machines, however old), then the **destination**: a project, a
  workshop, storage (an ERPNext `Location`) or back to the supplier (rented equipment only). Each
  machine's current place ("From") is read from its open assignment or its last approved move,
  filled in as soon as the machine is picked; a machine never assigned to a project starts from
  storage (its first move). A move to where the machine already is (same project or same place) is
  refused. Moving to a workshop, storage or the supplier ends the project assignment on the
  transport date: no new card days after it, earlier cards stay. From and To are never typed: From
  is the machine's current place, To is an ERPNext project or a registered place (the old free-text
  From/To are kept hidden for older documents). The cost is always charged to where the equipment
  goes: the destination project's cost center, or the workshop/storage place's cost center set per
  company in Card Settings; a return to the supplier stays on the project it leaves. **Transport
  cost borne by**: Company (billed by the transport supplier, as before), Equipment Supplier (no
  cost, no invoice) or Customer (recorded for follow-up, not invoiced yet). Only Company-borne moves
  reach the supplier posting and the transport/operating cost reports.
- **Monthly card follows the approved transports.** Pick the equipment, month and year; the project
  is the one the equipment's approved transports put it on that month (Card Equipment Assignment),
  filled in and locked. A machine that stays on a project keeps an open assignment, so it gets a card
  every month and per shift (day and night). Moved during the month: one card per project (same shift
  allowed once per project), and only that project's days are offered. No transport covering the
  month: the card is refused with the reason. A project outside the assignments is refused, also
  through the API. Company operators are picked from Employee; a rented machine's operator is typed.
  The card's rate is unchanged (dated rate agreements are planned for a later release).
- **Equipment from its ERPNext Asset.** The Asset field sits next to ownership (owned and
  managed equipment); picking it fills the name, image, cost center, custodian as operator and the
  insurance details, keeping anything already typed. Owned equipment defaults to company operator
  and fuel. The Documents tab comes second and the form warns about documents that expired or
  expire within 30 days.
- **The Asset owns the equipment details.** With an Asset linked, the equipment name, brand
  (from the Asset item) and type (from the new *Asset category* on the equipment type, one
  category per type) come from the Asset and are read-only; brand, model, year, chassis and plate
  are hidden when empty. The values are re-applied on every save. A one-time patch
  (`sync_equipment_from_asset`) aligns equipment linked before this release.
- **Company filled automatically** on new equipment, transport and diesel forms when the user can
  see only one company; the field stays visible and editable.
- **Dated unit components.** A unit is still one equipment on its monthly card (billing unchanged).
  Each component now has From/To dates, and the unit form offers **Replace component** and **Move to
  another unit**. Both are refused inside an approved card period, and a piece must be on the unit's
  project. Card-day checks count a component only between its dates. Changing components needs
  write access to them (Card Manager); Card User does not get the actions.
- **Expenses sidebar** links the standard documents that carry equipment costs (Purchase Invoice,
  Asset Repair) next to diesel and transport. No CARD expense document is introduced.

### Changed
- The Equipment Transport header `equipment` is now derived from the first row of the equipment table
  and hidden; a patch gives every existing transport its single row (amount, assignments) unchanged.
  Each machine's Connections tab lists every trip it was on, and the transport print lists every
  machine with its share.

### Fixed
- **Unit component integrity on concurrent and direct-row writes** (#59): changing a
  component through the raw child-row endpoint (`PUT /api/resource/Card Equipment
  Component/<row>`, `frappe.client.save`) is refused with a pointer to edit the unit itself,
  whose save is serialized and recorded in its Version history (direct row updates left no
  Version entry); validation now takes locking reads (`for_update`) on the component's
  equipment row and on the membership rows, so two saves claiming the same component run one
  after the other against committed data (a crossed lock order can abort one save, never
  admit both). Role-only row edits still save. No schema or data change.

### Security
- An Equipment Transport now drops assignment links sent with its submit (they were cleared only
  for drafts); cancelling a transport only deletes or reopens assignments of its own machines. Found
  by the release security review in unreleased v3 code; no published version is affected.

### Template library
- Add a document-design library under `docs/templates/` and archive the monthly equipment
  operating card D0.6 (Arabic/English, landscape front, portrait reverse, 31 days, overtime,
  signatures and totals) with editable HTML/CSS sources, field mapping, font license and
  validation evidence. Proprietary SDCE assets (logo, branded PDF and previews) are not
  distributed, and the public template ships with a neutral placeholder identity
  (`company-logo.png`, «اسم المؤسسة / COMPANY NAME», `FORM-CODE`). Documents the required
  home for future printable designs — design assets never ship inside the installable `card/`
  package. No runtime Print Format, schema or deployment change.

### Breaking changes
- **A monthly card needs an approved transport.** The card's project comes only from the
  equipment's assignments in that month. Equipment with no assignment covering the month cannot
  save a card (new or re-saved draft) until an Equipment Transport records its move. Sites whose
  equipment never used transports/assignments must record them before the first v3 month closes.
- A card's project outside the equipment's assignments is refused, also through the API.
- With an ERPNext Asset linked, the equipment name, brand and (when mapped) type follow the Asset on
  every save and are read-only.
- A transport to the project the machine is already on is refused; From/To are no longer typed.

### Migration
- `bench migrate` runs two new post-model-sync patches, once each, idempotent:
  - `v3_0_0.backfill_transport_items` — gives every existing transport its single equipment row
    (amount and assignment links unchanged). Writes no GL entry, invoice or card amount.
  - `v3_0_0.sync_equipment_from_asset` — sets the name, brand and mapped type of every equipment
    linked to an Asset from that Asset (direct writes; documents that copied the old name keep it).
- New DocTypes: `Equipment Transport Item` (child), `Card Location Cost Center` (child of Card
  Settings). New fields on Equipment Transport, Card Monthly Card, Card Equipment Component and Card
  Equipment Type (`asset_category`). Nothing is deleted.
- After upgrading: set the workshop/storage cost centers in Card Settings, map Asset categories to
  equipment types, and make sure every working machine has an approved transport for the month.
- Rollback: no down-migrations; restore the pre-upgrade backup.

### Known limitations
- Requires the frappe Dock/Sidebar navigation: verified on 16.51.1 only; earlier 16.5x minors are
  **Unknown**; pre-16.50 sites stay on v1.0.1.
- ERPNext's Asset has no model, year, chassis or plate fields: on equipment linked to an Asset these
  are hidden unless already stored.
- Customer-borne transport is recorded for follow-up only, not invoiced.
- Dock entry tooltips stay in English (frappe core).
- Older CARD forms outside transport and equipment still show some field help texts.
- Published ≠ deployed: this version is not deployed to any production site.

## [1.2.2] — 2026-10-17

Patch release on top of 1.2.1: company isolation of the registries and the posting endpoints,
protected commercial terms and equipment fields, a permanent GL Posting Log, and posting, diesel,
report and reconciliation fixes. Merged through PRs #30, #39, #55, #58, #60 and #65; CI and test
maintenance in PRs #63, #66 and #67.

### Security
- **Monthly-posting endpoints are company-scoped** (#36). `post_month` / `rebuild_month` refuse,
  before any work, a company outside the caller's permitted companies (User Permission rule of the
  reports). On QA the case was already blocked late, and incidentally, by ERPNext's party-account
  permission check; the gate is now explicit.
- **Supplier/customer registries no longer expose other companies** (#23). Registry rows store no
  figures any more (the stored party-wide counts, hours and totals are cleared by a patch); the form
  shows figures per company the user may see. A user restricted to some companies lists and opens only
  parties with cards there (list, form and REST). The registries' earlier change history, which holds
  those figures, is **kept unchanged as audit history** and is not shown: the registries do not track
  changes (turning it on through Customize Form or a Property Setter is refused), and Version records
  are readable by System Manager only. A patch only counts that history; nothing is deleted.
- **The Monthly Card keeps its current default print format.** On upgrade, an existing print-format
  default (e.g. the legacy «كارت تشغيل شهري») is kept; the new "Card Monthly Card Print" stays
  available in the print menu, and new installs use it as the default.
- **Commercial terms of equipment are protected** (rates, rate basis, daily hours, direction, parties,
  contract, fuel): permission level 1 (Card Manager writes, Card User reads), a new reason is required
  for every change, and the change history is kept. Card User no longer creates equipment.
- **Equipment assignments** are written by Card Manager only and validated (dates, company, no overlap);
  transfers record their assignment changes in the history.
- **Card Settings**: Accounts Manager can now save the per-company accounting fields (the previous
  level-1 grant could not be used); policy fields moved to permission level 2 (System Manager writes).
- Change history on Project Diesel Fill and Equipment Transport.
- **Equipment fields that drive company, accounting and the assignment control are protected** (#56):
  company, the linked Asset, unit / components / unit-component and the diesel consumption baselines
  are written by Card Manager only (Card User reads them). Server-side checks:
  - the company cannot change once the equipment is used;
  - a linked Asset must be of the same company, not cancelled, and readable by the user;
  - components must be of the same company, not units and not in another unit, also when a
    component row is saved on its own (REST on the row).
- **Current project and assignment date are read-only.** They follow the assignment in force today
  (project and start date) and are re-synced whenever an assignment changes or a transfer is
  submitted or cancelled; an overwritten value leaves a comment. A future assignment does not move
  them; a transfer that ends a previous assignment takes effect the day after its date (a first
  assignment starts on the transfer date). The free-text location is never changed.
  Moves that only come into force with time (a future start, an end date passing) are applied by an
  optional daily job, **off by default** (Card Settings); without it they wait for the next
  assignment event.
- **A unit's card days are checked against the unit's own assignments too.** A component without
  assignment history no longer switches the check off.
- **The GL Posting Log is a permanent audit record** (#57): no role can create, edit, delete or share
  a log (System Manager keeps read, report and export), and the server refuses these operations even
  for Administrator, shared documents or a Custom DocPerm. Only CARD's monthly posting creates a log, for
  its own draft invoice; the lifecycle (submit, cancel, draft deletion, rebuild) is unchanged. Cancelled
  and stale logs are kept, so a cancelled Card invoice can no longer become amendable by deleting or
  rebinding its log. The source rows cannot be changed on their own. Delete Company Transactions and
  app uninstall keep working.

### Fixed
- **Project names in reports for operational roles** (#29, PR #30).
- **Diesel reports mark estimates** (#33): litres split from project-tank fills by operating hours are
  shown as *estimated*, direct fills as *recorded*; "Actual litres" is now "Allocated litres".
- **Monthly posting lines** (#34): fill/transport lines use the source's own cost center when set;
  split diesel lines state their own estimated litres share.
- **Reconciliation in three separate figures** (statements and summaries, net before VAT): **invoiced
  through Card** (from Card's own posting trail), **not invoiced through Card** (card net − invoiced through
  Card; cards in a Card draft invoice count here until it is submitted; under a project or equipment-type
  filter only the shown cards' share of a Card invoice counts) and **ERPNext invoices outside
  Card — to reconcile** (submitted invoices of the party in the period that Card did not create). Invoices
  outside Card are shown for manual reconciliation only: never matched to cards by party and month, and no
  existing invoice, GL entry or amount is relinked or changed. GL figures stay as the VAT-inclusive balance.
  A manual invoice that takes the number of a deleted Card draft (frappe reuses the last number) is still
  counted outside Card: only a **submitted** Card posting makes an invoice Card's.
- **Clear message when a poster cannot read Items.** Building a monthly invoice needs Item read access
  (ERPNext prices the lines with the caller's rights); a Card Manager without it (e.g. Accounts Manager
  only) is now refused up front with a message naming the needed role, instead of an empty permission
  error from inside ERPNext. No rights are granted automatically.
- **Manual invoices that reuse a deleted Card draft's number can be amended again.** frappe reuses the
  last number after a draft is deleted, and Card refused every amendment of such a manual invoice. An
  amendment is now refused only when a Card posting record was written at or after the amended invoice
  (Card creates its invoice and that record together), and the whole amendment chain is checked: amending
  a cancelled Card posting — directly or through an earlier amendment — is still refused. Equal or
  missing timestamps refuse.

### Migration
- Upgrading from 1.0.1 runs the `v1_2`, `v1_2_1` and `v1_2_2` patches once each (all post-model-sync,
  idempotent). None writes GL entries, invoices or card amounts. On existing cards:
  - **submitted cards** get their snapshot fields (`daily_hours_used`, `hourly_rate_used`,
    `diesel_policy_used`) from the card's rate and the equipment's **current** daily hours and fuel
    policy;
  - an empty card direction is derived, and adjustment rows get `side = Supplier`;
  - draft cards are re-derived from their equipment.
- The supplier/customer registries are created or recomputed, and their stored figures are cleared
  (#23). Their earlier change history is only counted: nothing is deleted. An existing default print
  format is kept.
- The roles **Card Manager** and **Card User** are created; assign them to the users who operate Card.
- Accounting stays off (`enable_accounting = 0`), the `card_equipment` Accounting Dimension is not
  created (separate manual step), and the daily location sync is off.
- Rehearse the upgrade on a copy of production before deploying it.

### Known limitations
- The diesel *cost* totals (Equipment Diesel Consumption, monthly card form) still add recorded and
  estimated amounts into one figure; only the litres are split (#33).
- Rebuilding a monthly posting deletes CARD's draft invoice and creates a new one, which may take the
  same number; edits made on the deleted draft are lost. Affects only sites with accounting enabled.

## [1.2.1] — 2026-10-16

Patch release on top of 1.2.0: operational roles can run filtered reports, monthly-card and
diesel/transport prints show the right money on the right side, and supplier/customer totals keep
each side's own additions and deductions. Merged through PRs #22, #26 and #27.

### Fixed
- **Filtered reports for operational roles** (#21, PR #22). A Card User could not run any CARD
  report filtered by supplier, customer or project: Frappe v16 validates report Link-filter values
  against the user's own read/select permission. Supplier and customer filters now link to the CARD
  registries (*Card Equipment Supplier* / *Customer*), Company and Project are CARD-scoped
  Autocomplete filters, and master Link columns the user cannot read are returned as plain text — no
  ERPNext permission is granted to any Card role. The registries follow ERPNext Supplier/Customer
  renames and merges, and a row now exists from a party's first draft card (backfilled on migrate).
- **Monthly card print** (#25, PR #26). Each billed side prints the figures of its invoice — gross,
  that side's additions, deductions, and the net before VAT (supplier: `amount → net_amount`;
  customer: `customer_amount → customer_net_amount`); sub-rental cards print both sides and name the
  customer. A rented-out card with a 1,200 customer deduction printed "net due 0.00"; it now prints
  6,000. The supplier "total" box printed the net under a gross label; it now prints the gross. The
  Arabic overlap of mixed bold/regular text on the adjustments line is gone. The legacy alternative
  format prints the customer amount on customer-only cards.
- **Diesel fill and transport prints** (#25, PR #26). The money field is labelled "Fill amount"
  («قيمة التعبئة») / "Transport cost" («تكلفة النقل») instead of "Amount", which core Arabic
  translates as a quantity («كمية»); the two report columns read "Diesel cost" / "Transport cost".
  The amount in words is labelled «المبلغ كتابةً» and, in Arabic, shows the currency symbol (ر.س)
  instead of the ISO code. No core translation is overridden.
- **Supplier and customer totals keep each side's adjustments** (#24, PR #27). The supplier
  registry, *Equipment Suppliers Summary* and *Equipment Supplier Statement* no longer fold
  customer-side rows of sub-rental cards into the supplier net; the customer registry, *Equipment
  Customers Summary* and *Equipment Customer Statement* now use the customer net (what the Sales
  Invoice bills) instead of the gross, and the customer statement gains Additions / Deductions / Net
  columns. The card form's displayed net counts supplier-side rows only.

### Migration
- `bench --site <site> migrate` runs three idempotent v1.2.1 patches, in order:
  `backfill_customer_net_amount` (fills `customer_net_amount` on customer-billing cards saved before
  that column was computed), `ensure_party_registries` (creates missing registry rows and realigns rows an earlier party
  rename left misnamed),
  `recompute_party_registries` (refreshes every stored registry total). They write only that derived
  card column and the CARD registry rows; no submitted accounting document (invoice, journal, GL
  entry) is touched. A party whose recompute fails is logged in Error Log and counted in the
  migrate output.
- New Arabic strings: compile translations (`bench build`, or
  `bench compile-po-to-mo --app card --force`) and `bench --site <site> clear-cache`, otherwise the
  new labels show in English.

### Compatibility
- Frappe / ERPNext v16 (16.5x), as 1.2.0. No field is removed or renamed; only the labels of
  `amount` on Project Diesel Fill / Equipment Transport change. The default monthly-card print format
  stays "Card Monthly Card Print"; an existing site-level default is not overwritten.
- The internal whitelisted Link-query endpoints `card.api.card_projects_query` and
  `card.api.card_companies_query` are replaced by `card.api.card_project_options` /
  `card.api.card_company_options` (Autocomplete contract). A custom client calling the old names
  must switch.

### Test evidence
- CI green on every merged head (unit tests on Frappe 16.5x, pre-commit, Semgrep, CodeQL).
- QA v16 bench, full suite on each final head: PR #22 259/259, PR #26 260/260, PR #27 268/268;
  integrated main + all three: 280/280.
- Real PDFs rendered with wkhtmltopdf 0.12.6 (Arabic, fictional data): customer-only card (6,000),
  supplier card with additions/deductions over 31 days, sub-rental with mixed sides
  (16,200→15,900 / 24,300→24,150), diesel fill, transport — all single page, no overlap.
- Independent review of every PR, findings resolved before merge.

### Known limitations
- **Multi-company registry isolation is not resolved (#23, open).** *Card Equipment Supplier* /
  *Customer* rows and their stored totals are per party across all companies. Reports and their
  filters are company-scoped, but the registry totals are not — do not rely on them on a
  multi-company site until #23 ships.
- The reconciliation difference compares card nets **before VAT** with party GL totals that include
  VAT, so it does not reach zero for VAT-registered parties (pre-existing; owner decision pending).
- The legacy alternative print format «كارت تشغيل شهري» keeps pre-existing wkhtmltopdf layout
  defects (overlapping header text); use the default "Card Monthly Card Print".
- Amount in words uses the company's default currency (single-currency sites).

> Published ≠ deployed: this release is not deployed to any production site.

## [1.2.0] — 2026-10-16

First release since v1.0.1. The v1.1 line was developed and merged but **never tagged**; its
content ships here. Merged through PRs #1–#5, #12, #14, #16 and #18.

### Added
- **English-source UI with a complete Arabic translation** (v1.1 line). The app/module name
  "Card" is never translated; `card/locale` carries CARD strings only (guard test).
- **Desk connections** between equipment, cards, suppliers, customers and projects; workspace and
  sidebar polish; per-shift hour heatmaps.
- **Card Settings** (single) with one **Card Company Settings** row per company; **Card Manager** /
  **Card User** roles; permission levels (accounting fields at level 1 for Accounts Manager).
- **Rental directions on the equipment** (rented-in, rented-out, sub-rental, owned) with hours-only
  monthly cards; **customer registry**, *Equipment Customer Statement* and *Equipment Customers
  Summary* on official receivables.
- **Three rate bases** (hourly, daily, monthly) — all bill operating hours (see README).
- **Diesel and transport:** *Project Diesel Fill* with project-tank allocation by operating hours
  (one shared rounding rule for display and posting), unallocated fills reported explicitly;
  *Equipment Transport* with per-project prices; diesel supplier policy; reports *Equipment Diesel
  Analysis*, *Equipment Diesel Consumption*, *Operating Cost by Project*, *Transport Cost by Project*.
- **Card Equipment accounting dimension** (manual one-time setup step, documented in the module),
  guard report *Equipment Expenses Without Equipment*, period lock, equipment transfers with
  assignment tracking, professional RTL print formats (monthly card, diesel fill, transport).
- **Monthly supplier/customer postings (opt-in per company):** draft Purchase/Sales Invoices built
  from submitted CARD documents — one line per source document with project, cost center and
  equipment dimension — tracked by **GL Posting Log** units with fail-closed preflights (settings,
  items, tax template shape, dimension, open period) and lifecycle guards (active-unit resolution,
  submit-time re-assertion of period, month anchor and source totals, type-free reservation keys,
  multi-rate tax templates refused). Documents are always created as drafts for accountant review.

### Fixed
- **Report access** (#13 / PR #14): all nine CARD reports now run for one validated company; card
  and GL reads are scoped to it; ledger figures are shown only to users whose roles read GL Entry
  (a shared document or an owner-only read does not count); link filters use CARD-owned queries, so
  no ERPNext permission grant is needed to filter by company, project, supplier or customer.
  Previously an operational user could see ledger balances, and a multi-company site mixed companies.
- **Diesel allocation** now requires a company and scopes both fills and hour weights to it — a
  project spanning companies no longer mixes them in reports or in posting lines (PR #14).
- **Workspace number cards** no longer pin SAR: counts and litres were rendered as SAR amounts and
  non-SAR companies saw SAR (#15 / PR #16).
- **Arabic labels** for GL Posting Log fields (#17 / PR #18).

### Changed
- Report filters: **Company is required** (defaults to the user's company). *Equipment Expenses
  Without Equipment* is limited to System Manager and Accounts Manager.
- Repository presentation, CI (clean-site tests, linters, CodeQL, Semgrep) and copyright headers.

### Upgrade notes (from v1.0.1)
- Tested on **Frappe/ERPNext v16.50+** (earlier v16 minors are not tested for this release). Back up,
  then `bench --site <site> migrate`.
- Patches run once: `ensure_card_roles`, `backfill_snapshot`, `init_card_settings_defaults`,
  `set_operator_fuel_defaults`, `init_shift_limits`, `backfill_card_direction`,
  `backfill_rental_direction`, `rederive_draft_cards`, `backfill_adjustment_side`,
  `ensure_print_defaults`, `recompute_posting_keys`.
- **Accounting stays off** after upgrade: no posting happens until accounting is enabled and a
  company row is configured in Card Settings. Assign **Card Manager / Card User** to operational users.
- Users who should see ledger columns in CARD reports need a role that reads GL Entry
  (e.g. Accounts User / Accounts Manager).
- Before upgrading a multi-company site, list projects whose cards or diesel fills span companies;
  their diesel allocation is now per company.

### Compatibility
- Frappe 16.51.1 / ERPNext 16.50.0 (clean-site CI on 16.5x); `required_apps = ["erpnext"]`.

### Test evidence
- 246 app tests green on a Frappe 16.51.1 bench; clean-site install + full suite in CI; independent
  security/accounting review of the report-access change (two rounds, approved).

### Known limitations
- **Not deployed to any production site by this release.** A rehearsal of v1.0.1 → v1.2.0 on a
  copy of production data is required before a production upgrade.
- The broader accounting phases (per-company activation workflow, tax classes, claims, allocation
  shares) are an approved design and are **not** in this release.
- Some Arabic labels come from Frappe/ERPNext core translations (e.g. the list "ID" column, "Amount",
  "Total"); they can be adjusted per site with Translation records.

## [1.0.1] — 2026-10-13
Hotfix for Frappe **16.51** compatibility (the production framework upgrade to frappe 16.51.1 /
erpnext 16.50.0 / hrms 16.50.0 exposed a fixture that older Frappe accepted). No functional change
to the monthly‑card workflow.

### Fixed
- **Workspace fixture `module`:** `card/fixtures/workspace.json` shipped the *Card* Workspace with an
  empty `module`. Frappe ≥16.51 makes `Workspace.module` mandatory, so `bench migrate` failed in
  `sync_fixtures` with `MandatoryError [Workspace, Card]: module`. The fixture now carries
  `module: "Card"`, and the 5 `Card Monthly Card *-in_list_view` Property Setters carry
  `module: "Card"` (were empty).
- **Legacy `Card (Custom)` Module Def:** the installer now retires the orphan Module Def left by the
  original in‑site customization — idempotently reassigns any doc still scoped to it to the canonical
  `Card` module, then deletes the Module Def only if nothing references it (otherwise logs and keeps
  it; never force‑deletes). Runs on both install and migrate via the shared `_reconcile()`.
- **frappe 16.50 `Sidebar` fold:** 16.50 added the `Sidebar` doctype and its `convert_sidebars` patch
  (running before this app's patch, while the module was still `Card (Custom)`) rebuilt the Card
  navigation as a `Sidebar` named/moduled `Card (Custom)`. Because the desk resolves a module's
  sidebar by `{name==module, module==module}` (frappe `sidebar.py` `get_module_shell`), the installer
  now folds that record into the canonical `Sidebar` **name `Card` / module `Card`** — renaming it
  (keeping all items, header icon and `merged_from`) when no `Card` sidebar exists, or appending only
  the missing items then deleting the legacy one (never deleting a sidebar whose items are not all
  present canonically). Guarded for pre‑16.50 sites (no `Sidebar` doctype). Validate‑free
  (`frappe.rename_doc` + DB‑level item ops), so frappe's app‑owned/developer‑mode `Sidebar.validate`
  guard is never tripped during migrate. Delivered via a **new** patch
  `card.patches.v1_0_1.fold_sidebar_and_retire_legacy_module` (the v1.0 reconcile patch is already in
  the Patch Log of installed sites, and there is no `after_migrate` hook, so a fresh entry is required
  to reach already‑installed sites on upgrade). The fold is **cosmetic (desk navigation) and never
  aborts `bench migrate`**: the patch runs it inside a DB savepoint and, on any error, rolls back to
  the savepoint, logs to Error Log, and returns normally — the Workspace `module` fix (fixture) and
  the `net_amount` backfill (separate patch) are independent and unaffected. All frappe APIs used are
  pinned to the real v16.51.1 signatures (the rename uses `frappe.model.rename_doc.rename_doc(…,
  validate=False)`, which does the rename mechanics without `before_rename`/`validate_rename` and
  never calls `Sidebar.validate`).
- **`net_amount` backfill:** cards submitted before v1.0 (under the legacy Server Script) kept
  `net_amount` at 0/NULL while `amount` was non‑zero. An idempotent patch sets
  `net_amount = amount + total_additions − total_deductions` for submitted rows (field‑only
  `db_set`, no re‑submit, no GL impact); genuinely‑zero cards are left untouched. New cards already
  compute `net_amount` on validate.

### Added
- Test `card/tests/test_fixtures.py`: asserts every fixture doc with a `module` key names a non‑empty
  Module Def owned by app `card` (prevents a recurrence of the empty‑module incident), and that the
  legacy‑module retirement is idempotent.
- Tests for the `net_amount` backfill (restores net; idempotent; owned/zero cards untouched).

### Changed
- Packaged `__version__` aligned to **`1.0.1`** (was `0.0.1`). This resolves the v1.0.0 known
  limitation; the About dialog now shows `Card card: 1.0.1`.

### Compatibility
- Frappe/ERPNext **v16** including **16.51.1 / 16.50.0** (validated on 16.33.0, 16.36.1, and the
  16.51 production upgrade). v1.0.1 is required for Frappe ≥16.51.

## [1.0.0] — 2026-10-13
First official release as a standalone Frappe v16 app, at **exact production parity** with the
pre‑existing production‑native CARD setup (equipment DocTypes + monthly‑card workflow + two script
reports + Card workspace), converted from client/server scripts into an app with controllers,
reports, fixtures, and an idempotent installer.

### Added
- 8 DocTypes under module *Card* (Card Equipment, Card Equipment Assignment, Card Equipment Category,
  Card Equipment Type, Card Equipment Supplier, Card Monthly Card, + child tables Card Monthly Card
  Adjustment and Card Monthly Card Day).
- Script reports *Equipment Suppliers Summary* and *Equipment Supplier Statement* with supplier GL
  reconciliation (accrual credits / payment debits, opening/closing, matching difference).
- *Card* workspace (number cards, dashboard chart, shortcuts) and a single app‑owned desktop icon
  with the Card logo; the Arabic monthly print format `كارت تشغيل شهري`.
- Idempotent installer: adopts a pre‑existing custom Module Def "Card" (never deletes it), flips the
  8 DocTypes to `custom=0 / module=Card`, creates the `default_print_format` Property Setter,
  disables (never deletes) the legacy server/client scripts, ensures exactly one desktop icon, and
  appends the Card launcher to each entitled user's desktop layout (append‑only).
- Report controllers derive the company prefix dynamically from the global default company (no
  hard‑coded company name).

### Compatibility
- Frappe/ERPNext **v16** (validated on 16.33.0 and 16.36.1); `required_apps = ["erpnext"]`; no
  dependency on any other custom app.

### Known limitations
- The packaged `__version__` is `0.0.1` (bench scaffold default) while this release is tagged
  `v1.0.0`; they differ intentionally for v1.0.0 and will be reconciled to `1.1.0` next release.

### Deployment notes
- Installs on a legacy site with `install-app card --force` (adopts the existing Module Def).
- When baked into a Docker image whose runtime `sites/assets` is a volume symlink, card's static
  files must be materialized into the image's bench‑root `assets/card` (see README → *Baked into a
  Docker image*).
