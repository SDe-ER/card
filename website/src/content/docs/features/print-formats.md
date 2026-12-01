---
title: Print Formats
description: Every print format Card ships — monthly card, transport, diesel fill, tool handover receipt and the A4 supplier statement — with their content, language, direction and letter head.
sidebar:
  order: 20
---

## Overview

Card ships its own print formats for the documents people sign or send: the monthly operation card, the equipment
transport, the diesel fill, the tool handover receipt and the A4 supplier statement. All of them follow the standard
Frappe print style — a white page with the Frappe print greys, the company name above the title, the details as a
label and value grid, a rows table, a totals table at the end side of the page and signature lines at the bottom.

Every print follows the **print language**: its fixed texts are translated, and the page is right to left for
Arabic and other right-to-left languages, left to right otherwise.

<!-- screenshot: print-formats-monthly-card -->
![Monthly card print format](../../../assets/screenshots/en/print-formats-monthly-card.webp)
*Monthly card print format*

## Key concepts

| Concept | Meaning |
|---|---|
| **Standard print format** | A print format shipped as a file of the app (module Card); updated by every migrate. |
| **Default print format** | The format used by the Print button unless the user picks another. Set by the installer for the three Card transactions. |
| **Print language** | The language chosen in the print dialog (or the user's language). It decides the texts and the page direction. |
| **Letter Head** | The standard ERPNext letter head with the company logo and details. |
| **Report print format** | A print format attached to a report, used by the report's Print and PDF actions. |

## Features

### Formats at a glance

| Print format | For | Default |
|---|---|---|
| **Card Monthly Card Print** | Card Monthly Card | Yes |
| «كارت تشغيل شهري» (legacy) | Card Monthly Card | Kept where it already was the default |
| **Equipment Transport Print** | Equipment Transport | Yes |
| **Project Diesel Fill Print** | Project Diesel Fill | Yes |
| **Tool Handover Receipt** | Employee Tool Custody | — |
| **Equipment Supplier Statement A4** | Equipment Supplier Statement report | Report print (A4 portrait) |
| **Equipment Customer Statement A4** | Equipment Customer Statement report | Report print (A4 portrait) |

Draft documents print with *(Draft)* after the title and cancelled documents with *(Cancelled)*.

### Card Monthly Card Print

The monthly operation card of one machine, shift and month.

- **Header** — the selected Letter Head, the company name and the title *Equipment Monthly Operation Card*.
- **Details** — card no., month, shift type, equipment name and code, equipment type, ownership and card direction,
  project name, location, driver / operator, the owner (supplier, or the company for an owned machine) or the
  customer, and the period. The equipment image prints beside the details when set.
- **Days grid** — the days of the month in two side-by-side halves: #, date, day (printed from the date in the print
  language), status, hours, idle reason and notes. Fridays and non-working days are shaded.
- **Additions and deductions** — side (supplier or customer), type, description and amount, when the card has any.
- **Card totals** — total operating hours, working days, the rate with its basis and the total amount; for a card
  with a customer side also the customer rate and amount. Every amount shows the currency: amounts with two decimals, rates with the site's currency precision. A card with
  neither side prints *Internal operation — Not billed*.
- **Settlement** — for each billed side, a *Supplier settlement (before VAT)* or *Customer settlement (before VAT)*
  table with four rows: *Total before additions and deductions*, *Total additions*, *Total deductions* and *Net after
  additions and deductions*. The net is the amount saved on the card (before VAT) and the amount Card puts on that side's invoice
  line before VAT; it is the large bold line. Amounts show two decimals and the currency. Cash paid rows are not
  counted in these totals.
- **Signatures** — driver / operator (with his name), site supervisor approval, project manager approval.

**Review copy.** A card that is not approved yet (not submitted, including any workflow state before approval) prints as a review copy: a banner *Review Copy — Not Approved* under the title, the workflow state, the name of the person who printed it (the session user; a background-job print shows the system user) and the time (site time zone), and a light *REVIEW COPY* watermark on every page. A submitted card prints without them. All card data prints as before; the amounts follow the money permission as before.

The legacy Arabic format «كارت تشغيل شهري» ships as a fixture and stays available as an alternative with the same
style and the same print-language behaviour.

### Equipment Transport Print

- Document no., date, project, transport supplier, from (source project or place), to (destination project or
  place), transport method and remarks.
- A row per machine moved, with its **cost share**.
- **Amount summary** with the transport amount, and the **amount in words** in the company currency.
- Signatures: *Prepared By*, *Received By*, *Approved By*.

### Project Diesel Fill Print

- Document no., date, project, supplier, the equipment (when the fill is for one machine) and remarks.
- **Amount summary**: litres, unit price and amount, and the amount in words.
- Signatures: *Prepared By*, *Received By*, *Approved By*.

### Tool Handover Receipt

For an **Employee Tool Custody** movement (Handover, Return, Transfer, Loss or Damage).

- Title with the movement type; document no. and date.
- The employee, and the receiving employee (Transfer) or the warehouse; the equipment and the project; notes.
- The tool: item, quantity and serial number.
- The statement *The receiver confirms receiving the tool above in good condition and is responsible for it until
  it is returned or handed over.*
- Two signatures, *Handed over by* and *Received by*, with the names of the giver and the taker of that movement
  (for a Return the worker gives and the store receives).

### Statement prints (customer and supplier)

**Equipment Customer Statement A4** and **Equipment Supplier Statement A4** are the print and PDF of the
[Equipment Customer Statement and Equipment Supplier Statement](/card/reports/parties-statements/) reports. Both use
one layout on A4 portrait and are built on the server.

- **Letter Head and page numbers** — the Letter Head chosen on the print page (the company default when none is
  chosen) prints at the top and the bottom of every page, with *Page n of N*.
- **Print language** — the report filter **Print language** sets the language of the whole page: direction, titles,
  labels, shift values, document types, month names, the amount in words and the signature labels. A small line
  under the title and the last column of each totals table repeat the text in the other language. A customer,
  project or equipment name prints as it is stored, unless the site holds a translation of that name.
- **Customer statement** — a header grid (customer, customer VAT number, project, contract number, statement number,
  issue date, period, balance due); **1.** the approved cards of the period with subtotal, VAT and total;
  **2.** the account movements with a running balance, and the dues of the period that no submitted Sales Invoice
  covers yet; **3.** the aging of the balance due (0–30, 31–60, 61–90, over 90 days); the amount in words; a review
  note; three signature lines. Draft cards never print.
- **Supplier statement** — the same layout around the supplier's own rows (project, equipment, card), totals and,
  for a date range, the balance lines and the payments of the range.
- **Attachments (customer statement)** — with **Attach the reference timesheets** on, each approved card that has an
  image attached adds one page with its newest image. A card you may not read adds no page.
- **Company stamp** — the filter **Company stamp** shows only to the user that Card Settings names for the company
  (*User allowed to stamp statements*). The server refuses the stamp for every other user. The stamp sits in the
  signature area; its place and angle differ a little from one statement to the next and between the two languages.
- **VAT** — the rate comes from the company's sales tax template in Card Settings. Card posts no accounting entry
  when a statement prints.

### Language and direction

- Fixed texts are translated into the print language.
- The page is right to left for Arabic, Hebrew, Persian and Pashto, and — in Card — Urdu.
- Values stored in Arabic (ownership, shift, day status, rate basis, direction, adjustment type) print translated
  through Card's translation files; names in the data print as stored.
- Numbers read left to right and are right-aligned; dates and counts are centred.
- **Amount in words** uses the company currency. In Arabic, when the currency code has no Arabic translation, the
  currency symbol replaces the code.

See [Languages](/card/features/languages/).

### Letter head and fonts

- At install, when the site has **no** Letter Head at all, Card creates a Letter Head named **Card** from the default
  company (name, tax ID, phone, logo). An existing Letter Head is never changed.
- The monthly card print places the selected Letter Head at the top; the transport, diesel fill and tool handover
  prints start with the company name.
- The four document formats render their PDF with the Chrome PDF generator.
- Card bundles the Noto Sans and Noto Sans Arabic fonts and installs them for the bench user on every migrate, so the
  server PDF shapes Arabic correctly. If that fails, the PDF falls back to the system font.

## Permissions

| Action | Who |
|---|---|
| Print a document | Users with print rights on the document (its DocType permissions and company) |
| Print or download the supplier statement PDF | Users who may run the report and print Card Monthly Card, for a permitted company |
| Change the default print format | System Manager (Customize Form) |

## Related

- [Monthly cards](/card/features/monthly-cards/)
- [Transport](/card/features/transport/)
- [Diesel](/card/features/diesel/)
- [Tool custody](/card/features/tool-custody/)
- [Parties & statements reports](/card/reports/parties-statements/)
- [Languages](/card/features/languages/)
