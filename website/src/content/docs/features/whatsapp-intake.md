---
title: WhatsApp Intake
description: How messages of registered WhatsApp senders are queued and become draft diesel fills and equipment transports, what the server decides itself, and what always waits for a person.
sidebar:
  order: 23
---

## Overview

Site data often arrives as WhatsApp messages: two meter photos from the diesel supplier, a short message from the
transporter. On a site that has a WhatsApp integration, Card can queue these messages and turn them into **drafts**
of documents it already has: **Project Diesel Fill** and **Equipment Transport**.

:::note
This is an optional integration. Card depends on Frappe and ERPNext only. It needs a DocType named "WhatsApp Message"
from the WhatsApp integration of the site; without it nothing here is active.
:::

Card never submits, approves or posts a draft made this way, and it never creates a supplier, a project or an
equipment.

## Key concepts

| Concept | Meaning |
|---|---|
| **WhatsApp Intake Sender** | One row per phone number: the person, the company, the intake role, the supplier, the transport method and fixed amounts. Only a System Manager reads or changes it. |
| Intake role | What the sender reports: Diesel, Crusher Transport, or Generator & Room Transport. |
| Intake status | A read-only field on each message: Pending, Processed, Needs Review or Ignored. |
| Source key | The identity of one event: the message names with the SHA-256 of each file. One draft per key. |
| Processor | A separate client that reads the queue, reads each photo, and sends what it read. Card does not trust it. |

## How it works

1. **Queue.** A native Automation Flow runs when a message is created. A message of a registered sender becomes
   *Pending*. A file from an unknown sender becomes *Needs Review*. Everything else is *Ignored*.
2. **Read.** The processor asks for the pending messages and downloads each original file.
3. **Send.** The processor sends the message names, the kind (diesel or transport) and the values it read.
4. **Draft.** Card checks everything again and creates one draft, with the original files attached. The messages
   become *Processed* and name the draft.

### What the server decides itself

- The sender, the company and the supplier come from the sender row, not from the processor.
- The date and the photo times come from the messages.
- The litres are the closing reading minus the opening reading.
- Messages more than 20 minutes apart are not one event.
- A project or an equipment is used only when its name matches exactly one record of the company.
- The files are the stored originals: Card adds a link to the same file and checks its SHA-256. It never writes the
  bytes again.
- The same messages sent twice give the same draft.

### Transport amounts

A transport is costed only when the sender row has **Company bears the cost on the destination project** checked, a
supplier, and a fixed amount for every item kind. Otherwise the draft has the responsibility "Responsibility needs
review" and the configured amount is written in the remarks.

An item kind that has no rate row on the sender is never priced from another kind. Card creates the draft with no
amount, marks the messages **Needs Review** with the reason "New item kind - price not set" and the name of the
kind, and gives the **Review user** of the sender row a ToDo that links to the draft. Card sends no email and no
message for it. A rate row needs an item kind and an amount above zero. After you add a row for the kind, later
messages get that amount. Drafts made before are not changed.

### What waits for a person

- A message whose project or equipment (for a transport) is not matched.
- A diesel message without the closing meter photo or without readings.
- Supplier invoices. When the processor sends the QR text, Card compares the read values with it and names every
  difference; it books no invoice.
- Voice messages.

The reason is written on the message (**Intake review reason**).

## Permissions

| Action | Who |
|---|---|
| Read or change sender rows | System Manager |
| Read the queue, download a file, send read values | A user who may write WhatsApp Message **and** create the target document |
| Review, approve and submit the drafts | The same roles as for a fill or a transport entered by hand |

A user who can read a draft can open the files attached to it.

## Setup

1. Add one **WhatsApp Intake Sender** per phone number (digits only, with the country code).
2. A System Manager runs `card.whatsapp_intake.install_queue_flow` once and enables the flow
   "WhatsApp Intake Queue".

## Related

- [Diesel](../diesel/)
- [Transport](../transport/)
