---
title: Card Mobile
description: The Card phone web app at /cdms — who can open it, its screens, the operator request flow, the catalog and installation on a phone.
sidebar:
  order: 17
---

## Overview

**Card Mobile** is the phone interface of Card. It is a Progressive Web App (PWA) served by the Card app itself at
`/cdms`, built the same way as the Frappe HR mobile app. Card Desk stays the full management system; Card Mobile
covers the actions people need on site, with the same accounts, the same data and the same server checks.

The current release covers the operator side of [equipment needs](/card/features/equipment-needs/): an operator
sees his machines, asks for parts, consumables and tools, and follows his requests. Card Users can also open a
read-only parts catalog. Operators can also record their [daily logs](/card/features/daily-logs/) on the phone
(see [Daily logs on the phone](#daily-logs-on-the-phone)). Supervisor and manager approvals, custody and
notifications arrive in the app (see [Notifications and system states](#notifications-and-system-states)).

:::caution[Device support]
Installation on real iPhone and Android phones has not been tested yet. Device support will be stated only after
those tests on an HTTPS site.
:::

*Card Mobile home screen*

## Key concepts

| Concept | Meaning |
|---|---|
| **Phone only** | One interface designed for phones. On a computer the same interface is shown in a centred column up to 480 px wide; there is no separate desktop layout. |
| **Same account** | Users sign in inside the app with their ERPNext user. Sessions, CSRF protection and permissions are Frappe's own. |
| **Portal role** | Card Operator, Card Supervisor, Card Manager or System Manager. Needed to open the request screens. |
| **Active Employee** | An ERPNext Employee with status Active whose **User ID** is the user. Needed for the request screens. |
| **Catalog viewer** | A Card User without a portal role. He opens only the catalog and his profile. |
| **No duplicate logic** | Card Mobile calls Card's existing server methods; every call is checked again on the server. |

## Features

### Access

- A guest sees the in-app sign-in screen.
- A signed-in user with a portal role and an Active Employee opens the full app.
- A signed-in user with a portal role but no Active Employee sees a "not set up" screen: *Your account is not set up
  to ask for equipment needs. Ask your supervisor.*
- A Card User without a portal role is a catalog viewer: only **Catalog** and **Profile** are available.
- When the server cannot be reached, the app says so and offers **Try again**.
- An expired session returns the user to the sign-in screen.

### Bottom navigation

| User | Tabs |
|---|---|
| Operator, supervisor, manager | Home, New request, My requests, Profile |
| Catalog viewer | Catalog, Profile |

### Home

- The employee's name.
- **New request** button (shown when the user has at least one machine).
- **Equipment** — the machines the operator works on: those where he is the equipment's operator (unless the
  equipment status is «منتهية» Ended), and those on whose monthly card (draft or submitted) he is the operator for
  the current month. Each machine shows its current project. When there is none: *No equipment is assigned to you this month.*
- **My requests** — the number of requests, with a *Pending* badge while some are not yet approved or rejected.
- **Equipment Needs Review** — for supervisors and managers, a link to the review in Card Desk.

### New request

1. Choose the **Equipment** (pre-selected when the operator has one machine).
2. For each line choose the kind — **Part or consumable** or **Tool** — and the item. The item field searches by item
   code, name, barcode or OEM part number; **Browse catalog** opens the catalog for the chosen machine.
3. Enter the **Quantity** and, when needed, the **Reason**.
4. Add more lines with **Add a line**, and optional **Notes**.
5. Tap **Send to supervisor**.

The app checks each line before sending: every line needs an item and a quantity, at least one line must have a
quantity, and an item without a confirmed fit for the machine needs a reason (*Why this item without a confirmed
fit?*). After sending, the app opens **My requests** with the message *Your request was sent to the supervisor.*

<!-- screenshot: card-mobile-new-request -->
![Card Mobile requests](../../../assets/screenshots/en/card-mobile-new-request.webp)
*Card Mobile requests*

### My requests

The operator's last 20 requests (not cancelled), newest first. Each shows the equipment, the request number and
date, its lines with quantities, and the review status:

| Status | Badge |
|---|---|
| Pending | Amber |
| In review | Blue |
| Approved | Green |
| Rejected | Red |

### Catalog

The catalog searches the standard ERPNext item catalogue by name, code, barcode or OEM number, with **Item group**
(including sub-groups) and **Brand** filters, images, OEM numbers and alternatives, and **Load more** for long
results. With a machine chosen, each item shows its fit for that machine:

| Fit | Meaning |
|---|---|
| Confirmed for this machine | A fitment record confirms the part for this machine |
| Confirmed for model *X* | A fitment record confirms it for the machine's model |
| Not compatible with this machine | A warning: the part is recorded as not fitting |
| Fit pending technical review | A fitment record exists but is not reviewed yet |
| No fitment record | Nothing is recorded |

**Fits this machine** limits the list to confirmed parts. Only confirmed fits count as a fit. See
[Maintenance & parts](/card/features/maintenance-parts/) for the fitment records.

### Profile

The user's **Employee**, **Company** and **User**, the install hint (see below) and **Logout**.

### Languages and direction

Translations come from Frappe's translation system in the page boot. Arabic and Urdu are shown right to left;
English, Bengali and Hindi left to right. Generic words (Home, Quantity, Logout…) use the translation context
*Card Mobile*, so Card never overrides Frappe's or ERPNext's own translations. The app name is Card in every
language. See [Languages](/card/features/languages/).

### Install on a phone or a Windows computer

- **Android (Chrome) and Windows (Edge or Chrome)** — when the browser offers it, the Profile screen shows
  **Install the app**. On Windows the browser also shows its own *Install app* icon in the address bar.
- **iPhone (Safari)** — the Profile screen shows the hint *On iPhone, tap Share, then Add to Home Screen.*
- Once installed, the app opens standalone with the name **Card** and the Card icon. The install button is hidden
  when the app already runs installed or the browser cannot install it.

The web app manifest (name Card, icons from 144 to 512 px and a maskable icon, standalone, start page and scope
`/cdms/`, Arabic right to left by default) and the iPhone home-screen settings are included. The app itself switches
to English left to right for an English user. The service worker is served at `/cdms/sw.js`, so it controls `/cdms`
and nothing wider. It keeps only the built app files (scripts, styles, fonts and icons, all from `/assets/card/frontend/`) so the app opens fast; it never keeps a copy of a page, and it deletes any older copy it finds. It
never stores a server answer: amounts, personal data and every other record always come live from the server, and
the app does not work offline. The sign-in is the normal Frappe session; installing adds no other way to sign in.

When a new version of Card Mobile is ready, a banner says *A new version of Card is available* with an **Update**
button. Only the tab where **Update** is pressed reloads, once. Other open tabs keep working, nothing changes under a form that is
being filled, and they keep showing the banner until the user presses **Update** there too.

### Amounts on Card Mobile

Owner decision DEC-20261130-002 replaces the earlier rule that Card Mobile shows no money (DEC-20261128-004). The
rule from now on:

- An amount shows in Card Mobile exactly when the same user could read it on Card Desk. The server applies the same
  permission levels, the same card-amount read rules and the same report access as on Desk. A user who cannot read an
  amount on Desk does not get it in the app.
- A **Card Operator never sees an amount**, on any screen.
- Each phase of the Card Mobile program applies the rule to its own screens when it builds them.

This rule is documentation only so far. The screens that exist today show no amount, and this change adds none.

### Layout rules

- Safe areas for the notch, Dynamic Island and home indicator.
- Touch targets of at least 48 px and one main action per screen.
- Zoom is allowed.

### Daily logs on the phone

Added after release v4.7.0. An operator opens **Daily logs** from the bottom bar:

| Screen | What it does |
|---|---|
| My daily logs (`/cdms/daily-logs`) | The operator's own logs, newest first, each with its state |
| New daily log / Edit daily log | Date, project and one row per machine of the operator on that project, with day, night and stopped hours and notes; machines can be added or removed. Saves a draft only |
| Daily log | The log as stored, with its state: Draft, Pending, Verified by supervisor, Approved, or Returned for correction with the reason |

- **Send to supervisor** submits a draft.
- **Correct this daily log** on a returned log cancels it and creates a corrected draft with the same header and
  rows. If the second step fails (for example the network drops), the log shows "Corrected draft missing" and offers
  **Create corrected draft**, which repeats only that step. The server refuses a second correction of the same log.
- If someone else changed the log in the meantime, the screen shows a short message and asks to reload.

#### Supervisors and managers

A Card Supervisor, Card Manager or System Manager (a review role) can register a daily log for **any** machine and
project of the companies and projects the user may see, whoever operates the machine, and does not need to operate a
machine. On **New daily log** the user picks the project, then Card lists the machines now on it; **Find equipment**
searches any other machine by name or code. The server checks the company, the assignment on that day and the hours
as for any log.

A user who is only a Card Operator keeps the single-machine rule: the server refuses a log for a machine he does not
operate, also outside Card Mobile.

On **My daily logs** a review role also has a **To review** tab: the submitted logs that wait for the user's own
action. Open a log to see the buttons the server offers for it:

| Button | Who | What it does |
|---|---|---|
| **Approve** | Card Manager, System Manager | Approves the log (when the company asks for supervisor verification, only after it was verified) |
| **Verify** | Card Supervisor | Verifies a Pending log, only when the company asks for it, and never a log the user prepared |
| **Return for correction** | Card Manager, System Manager (and a Card Supervisor, when the company asks for verification) | Opens a sheet that asks for the reason, then returns the log to the operator |

A return needs a reason. The operator sees the log as **Returned for correction** with the reason, and corrects it
as described above. The server checks every action again when it is saved, including the company's rule for a user
who prepared the log and approves it too (see [Daily logs](/card/features/daily-logs/)). Card Mobile shows no amount.

### Notifications and system states

Added in release v4.18.0. A bell with the number of unread notifications sits on the top bar of every screen
(a Card User who can only open the catalog has no bell). It opens **Notifications** (`/cdms/notifications`), the
user's own notifications, newest first:

| Element | What it does |
|---|---|
| **All** / **Unread** | Filters the list; the server pages it, **Load more** asks for the next page |
| A notification | Shows what happened, the project and date, and the reason; tapping it marks it read on the server and opens the daily log |
| **Mark all as read** | Marks every unread Card notification of the user as read |

Today one event makes a notification: a daily log is **returned for correction**. Every user who prepared the log
(created, saved, submitted or verified it) gets one, except the user who returned it. It is written in the user's own
language, and a second return of the same log makes no second notification. Only a user who may read the log is told. Notifications are in the app only: Card
sends **no email** for them, whatever the user's notification settings say. A user reads and marks only their own
notifications; the server refuses any other. Card Mobile shows no amount.

Every list page shows the same messages for the same situation: **Nothing here yet** (empty), **You are offline**
(no connection, with **Try again**), **Something went wrong** (the server refused or failed, with the server's own
words) and **This period is locked** (a closed accounting period; ready as a component, no page shows it yet).
Grey placeholders show while a list loads. They follow the reduced-motion setting of the phone.

Not built: notifications for approval requests (a reviewer opens the **To review** tab), push notifications to the
phone, and the optional period-lock alerts of Card Settings.

### My monthly cards

Added after release v4.17.0. An operator opens **My monthly cards** from the home screen (`/cdms/my-cards`):

| Screen | What it does |
|---|---|
| My monthly cards | The operator's own cards of a year (the current year by default), newest month first; a year and a month filter; **Show more** loads the next page |
| Monthly card | The period, machine, project, shift, working days, total hours and the hours of each day |

- Read only and hours only. The screens show no rate, amount, invoice, customer or supplier.
- The operator sees only the cards that name him as the operator, in his own company and projects. Another
  operator's card is refused by the server.
- No permission was added on the Card Monthly Card itself: a Card Operator still cannot open it in Desk, in reports or
  through the REST API.
- A card holds one shift and one total of working hours. The split into day and night hours exists only on the
  [daily log](/card/features/daily-logs/).

### Monthly cards (full editor)

Added in release v4.19.0. A user who can work on monthly cards in Card Desk can do the same in Card Mobile, with the
same permissions. Open **Monthly cards** from the home screen or from the bottom bar (`/cdms/monthly-cards`).

| Screen | What it does |
|---|---|
| Monthly cards | The list with the Desk filters: year, month, state and a search by card number or equipment. A phone shows one row per card; a wide screen (1024 px and up) shows a table |
| Monthly card | The machine, period, project, shift, location and operator; the **days** grid (day status, hours, stopped hours, stop reason, notes); the **additions and deductions**; the state and totals in a side panel on a wide screen |

What each button does follows the card's state and the user's roles, exactly as in Desk:

| Action | Who and when |
|---|---|
| New card, Save | A user with the create and write rights (Card User, Card Manager, System Manager). A new card lists the days the machine was on its project in that month; the server calculates every total on save |
| Submit | A draft card, a user with the submit right (Card Manager, System Manager). Submitting is the approval. It is refused before the card's month has ended, and when the user prepared the card and the company rule is **Refuse** |
| Workflow actions | When a workflow is active for monthly cards, its actions replace Submit; **Return for Correction** asks for a reason |
| Approve | An open-month card (reopened for its month) after the month has ended |
| Reopen for open month | System Manager, a card of a month that has not ended |
| Cancel the card | A submitted card; the reason is required |
| Amend | A cancelled card that was not amended yet: a new draft that copies it |
| Delete | A draft card, System Manager only |
| Print | The standard PDF of the card print format |

Amounts follow the Desk permissions exactly. The amount, additions, deductions and net amount of a card are shown only
to a user whose roles read the money fields of the card in Desk (Card User, Card Manager, Accounts Manager and System
Manager). A Card Operator never sees an amount, and a Card Supervisor keeps the read-only hours list. The server removes
a field the user cannot read before it answers; the screen does not hide it. An Accounts Manager can read and print a
card but not change it. Cash payments of a row are shown, and are handled in a later phase.

### Diesel of one machine

Open a machine from **Fleet** (review roles) or from your own machine list on the home screen to see its **Diesel**
screen. Choose the last 7, 30 or 90 days.

| Item | Meaning |
|---|---|
| Machine tank | The tank capacity of the machine |
| Actual burn | Litres of submitted direct fills divided by the operating hours: the engine hours of the meter readings when they cover the period, otherwise the hours of the submitted monthly cards (card hours, an estimate). The screen names the basis. This is the basis of the Diesel Variance Anomaly report |
| Standard burn, difference, warning | Card Manager and System Manager only: the standard litres per hour of the machine, the difference in percent and the warning state when it is beyond the company threshold |
| Fill log | Date, litres, project and **Draft** or **Submitted**. A draft is waiting for approval in Desk and does not count in the actual burn |

A fill that goes to a project tank is never split across machines, so it is not part of any machine's burn. When the
period has fewer than 20 operating hours or no direct fill, the screen says there is not enough data instead of
showing a difference.

The warning uses the company threshold of **Card Settings > Diesel variance anomaly thresholds**. A company with no row
there uses the default of **10 %**, in the Diesel Variance Anomaly report as well. Only a System Manager can change
that table.

A Card Manager or System Manager can **Record a fill**: litres and date (not in the future). The fill is saved as a
**draft** Project Diesel Fill for the machine's project, with the diesel supplier and the price that Card sets. It is
never submitted from the phone: the operations review and the submit stay in Card Desk. The diesel supplier must be
set in Card Settings. A Card Supervisor sees the log and the measured figures of any machine of his scope, and a Card
Operator only those of a machine he operates, without the standard, the difference or the warning. No role sees a
price, an amount or a supplier here.

Every figure and every fill in the log respects the user's Project User Permissions. An operator sees a machine from the day he was put on it (the assignment date of the machine, or the first day of the earliest month whose monthly card names him), never its earlier history. Each time the form opens it makes a key, so a double tap or a retry saves one draft and says it was already saved (a retry with other litres or another date is refused), while a second fill of the same litres from a new form is saved. One fill is at most 5000 litres. A fill dated in the past goes to the project the machine was on that day, and a notice appears when the machine had no assignment on that project.

### Maintenance reports

Added with issue #362. Card Mobile opens **Maintenance** from the home screen (from the management links for a
supervisor or manager). It lists the machines the user may open: an operator gets his own machines, a review role the
machines of the companies and projects the user may see. A machine shows:

| Part | What it shows |
|---|---|
| Next service | The hours left to the next service, the meter value it is due at, and the service interval. A warning shows when 50 hours or fewer remain, and **Service overdue** below zero. When the interval or the last service is not recorded, or the meter data is not enough, it says so instead of showing a number |
| History | The reports of the machine, newest first, with a **Preventive** and **Corrective** filter and **Show more** |
| Report a problem | Type, what happened, and whether the machine stopped. Card fills the company, project, reporter, time and engine hours |

A report moves in one order, and the server checks the role of each step again:

| Step | Who | Result |
|---|---|---|
| Reported | Card Operator (own machine), Card Supervisor, Card Manager | The report exists with the reporter and the time |
| Under repair | Card Supervisor, Card Manager | Who started the repair and when are recorded |
| Closed | Card Manager, System Manager, but never the person who reported it | Who closed it and when are recorded, with optional closing notes; a closed report cannot be changed or reopened |

**How the next service is worked out.** The service interval and the last service are read from the machine (**Maintenance
every (hour)**, **Last maintenance date**, **Meter reading at last maintenance**), or from the latest closed
**Preventive** report when that is newer. The current value is the latest submitted meter reading plus the submitted
card hours after it (shown as an estimate); a machine with no reading counts the card hours since the last service
instead. A plain meter reading never counts as a service. Nothing is stored and no notification is sent.

Maintenance reports hold no cost and no amount. A Card Manager can link an ERPNext **Asset Repair** to a report in
Desk; Card only reads that link and never creates, changes or submits an Asset or an Asset Repair. Costs, parts and
completion stay in ERPNext. 

### Customer and supplier statements

Added with issues #365 and #369. **Statements** opens from the home screen (and from the bottom bar of a Card User
who has no portal role). It shows the **Equipment Customer Statement** and the **Equipment Supplier Statement** with
the same server logic and the same server PDF as Card Desk: the phone sends the filters, and the server runs the
report and returns its rows. Nothing is calculated again on the phone.

| Part | What it does |
|---|---|
| Party | A search box with paging. It offers the customers or suppliers the Desk filter of the report offers, for the company you pick |
| Period | From and to month and year, as in Desk. The supplier statement also takes a date range (both dates, or none) and the statement type |
| Include drafts | The same option as in Desk; it starts from the Card Settings default |
| Result | The rows as the report returns them, with the report's summary figures. A wide screen shows a table; a phone shows one block per row. Amounts keep every decimal the report returned |
| PDF | Downloads the same PDF as the **PDF** button of the report in Desk |

Access is the Desk rule. A user who may run a statement report in Desk (Card User, Card Manager, Accounts Manager or
System Manager) sees the entry for it; a Card Operator, a Card Supervisor and an Accounts User get no entry and the
server refuses them. The report still decides the company and the amounts the user may see. The screen only reads: it
posts nothing and changes no record; the PDF adds the one access-log row that Desk also writes.

### Reports

Added with issue #369. **Reports** opens from the home screen. Pick a report, set its filters and press **Show report**.
The phone shows what the report in Card Desk shows: it sends the filters, the server runs the report with the user's
own permissions and returns its rows. Nothing is calculated again on the phone.

| Part | What it does |
|---|---|
| Report picker | Lists only the Card reports you may run in Desk (the report roles, any "Role Permission for Page and Report" setting and the report right on the report's DocType). A report you cannot run in Desk is not listed and the server refuses it |
| Filters | The form is drawn from the filters of the chosen report, with the same names and the same starting values as Desk: company, project, equipment and other searches, choices, dates, numbers and tick boxes |
| Result | The Desk summary figures, a table on a wide screen and one block per row on a phone, and the Desk total row when the report has one. A note says "Showing N of M rows"; the phone asks the server for 300 rows at a time and **Show more** loads the next block. The Desk total row is shown as "Total of all N rows" (the total of the whole report, not of the rows on the screen) |
| CSV | The same CSV export as the Export button of the report in Desk, with all the rows of the report. The server first makes the same checks as for the screen, then asks Desk for the file. It shows only for a user who holds the export right on the report's DocType. There is no PDF: Desk has none for these reports (the two statements keep theirs) |

Amounts follow Desk exactly, because the rows are the Desk run: a user who may not read the money level of a card gets
the reduced columns Desk gives him, and a Card Operator never gets an amount. A company outside your permissions is
refused. A request the report cannot run (a period longer than 732 days or 24 months, a start after the end, a year outside
2000-2100, a missing required filter) is refused with "Invalid filters". When a report has optional dates and you give none, the phone shows the last 732 days up to today; giving only one of the two dates is refused. The screen only reads: it posts nothing and changes no record.

Reports offered: Equipment Diesel Consumption, Operating Cost by Project, Transport Cost by Project, Equipment Meter
Reconciliation, Equipment Downtime, Unbilled Card Work, Asset Mapping Review, Diesel Group Analysis, Diesel Variance
Anomaly, Equipment Consumption, Equipment Customers Summary, Equipment Diesel Analysis, Equipment Expenses Without
Equipment, Equipment Location History, Equipment Maintenance Cost, Equipment Make Model Values, Equipment Needs
Summary, Equipment Partial Margin, Equipment Suppliers Summary, Posting Source Integrity, Project Invoice
Profitability, Repeat Equipment Requests, Transport Accounting Review and Worker Custody. The two statements stay on
the Statements screen. Diesel Invoice Reconciliation (its supplier filter is a multi-choice list) and Card Settlement
Status (its party filter depends on the party type) are not offered on the phone yet; use Desk.
### Planned screens

Planned, not implemented:

| Screen | For |
|---|---|
| Supervisor review, request on behalf of an operator, custody | Supervisors |
| Manager approvals | Managers |
| My tools in custody | Operators |
| Equipment, projects, assignment and transport views | By role |
| Monthly cards for reviewers, and diesel | By role |
| Suppliers, costs, reports and notifications | By role |

:::note[Operator web page]
Before Card Mobile, operators used the server-rendered page `/equipment-needs` ("My equipment needs"). It is still
available and uses the same request logic.
:::

## Permissions

| Role | Card Mobile access |
|---|---|
| Card Operator | Full app with an Active Employee: his machines, new requests, his requests, and the maintenance reports of his machines |
| Card Supervisor, Card Manager, System Manager | Full app, plus a link to the review in Desk; daily logs for any machine, with review and approval of every operator's logs, and maintenance of every machine they may see. An Active Employee is not needed for the daily log and maintenance screens |
| Card User (without a portal role) | Catalog and Profile only; no Employee needed |
| Other users | No access |

Every request is checked again on the server: an operator sees only his own requests, and only items he may pick.

## Related

- [Equipment needs](/card/features/equipment-needs/)
- [Tool custody](/card/features/tool-custody/)
- [Roles & permissions](/card/features/roles-permissions/)
- [Installation — build Card Mobile](/card/getting-started/installation/#build-card-mobile)
