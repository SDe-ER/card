---
title: "WhatsApp Intake Sender"
description: "Fields, layout and permissions of the WhatsApp Intake Sender DocType."
editUrl: false
sidebar:
  label: "WhatsApp Intake Sender"
---

:::note
This page is generated from the CARD source code on every build. Edit the code, not this page. It follows the main branch, so it can describe changes that are merged but not released yet; see What's new.
:::

| | |
|---|---|
| Kind | Document |
| Module | Card |
| Open in Desk | `/app/whatsapp-intake-sender` |


## Fields

| Label | Field name | Type | Options / link | Required |
|---|---|---|---|---|
| Phone | `phone` | Data |  | Yes |
| Person name | `person_name` | Data |  | Yes |
| Enabled | `enabled` | Check |  |  |
| Company | `company` | Link | Company | Yes |
| Intake role | `intake_role` | Select | Diesel · Crusher Transport · Generator & Room Transport | Yes |


**Draft values**

| Label | Field name | Type | Options / link | Required |
|---|---|---|---|---|
| Supplier | `supplier` | Link | Supplier |  |
| Transport method | `transport_method` | Select | Truck Head · Winch · Low-bed · Self-driven · Other |  |
| Company bears the cost on the destination project | `charge_destination_project` | Check |  |  |
| Review note | `review_note` | Small Text |  |  |
| Review user | `review_user` | Link | User |  |


**Transport amounts**

| Label | Field name | Type | Options / link | Required |
|---|---|---|---|---|
| Rates | `rates` | Table | [WhatsApp Intake Rate](/card/reference/doctypes/whatsapp-intake-rate/) |  |


## Child tables

- [WhatsApp Intake Rate](/card/reference/doctypes/whatsapp-intake-rate/)


## Permissions

| Role | Rights |
|---|---|
| System Manager | read, write, create, delete, report, export, print |
