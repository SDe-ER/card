---
title: "Card Maintenance Report"
description: "Fields, layout and permissions of the Card Maintenance Report DocType."
editUrl: false
sidebar:
  label: "Card Maintenance Report"
---

:::note
This page is generated from the CARD source code on every build. Edit the code, not this page. It follows the main branch, so it can describe changes that are merged but not released yet; see What's new.
:::

| | |
|---|---|
| Kind | Document |
| Module | Card |
| Open in Desk | `/app/card-maintenance-report` |


## Fields

| Label | Field name | Type | Options / link | Required |
|---|---|---|---|---|
| Equipment | `equipment` | Link | [Card Equipment](/card/reference/doctypes/card-equipment/) | Yes |
| Equipment name <small>(read only)</small> | `equipment_name` | Data |  |  |
| Company <small>(read only)</small> | `company` | Link | Company | Yes |
| Project <small>(read only)</small> | `project` | Link | Project |  |
| Maintenance type | `maintenance_type` | Select | Preventive · Corrective | Yes |
| Status | `status` | Select | Reported · Under repair · Closed |  |
| Machine stopped | `machine_stopped` | Check |  |  |


**Problem**

| Label | Field name | Type | Options / link | Required |
|---|---|---|---|---|
| What happened | `description` | Small Text |  | Yes |
| Closing notes | `closing_notes` | Small Text |  |  |


**Engine hours**

| Label | Field name | Type | Options / link | Required |
|---|---|---|---|---|
| Hours at report <small>(read only)</small> | `hours_at_report` | Float |  |  |
| Hours at close <small>(read only)</small> | `hours_at_close` | Float |  |  |


**Who and when**

| Label | Field name | Type | Options / link | Required |
|---|---|---|---|---|
| Reported by <small>(read only)</small> | `reported_by` | Link | User |  |
| Reported on <small>(read only)</small> | `reported_on` | Datetime |  |  |
| Repair started by <small>(read only)</small> | `repair_started_by` | Link | User |  |
| Repair started on <small>(read only)</small> | `repair_started_on` | Datetime |  |  |
| Closed by <small>(read only)</small> | `closed_by` | Link | User |  |
| Closed on <small>(read only)</small> | `closed_on` | Datetime |  |  |


**Linked repair**

| Label | Field name | Type | Options / link | Required |
|---|---|---|---|---|
| Asset Repair | `asset_repair` | Link | Asset Repair |  |


## Permissions

| Role | Rights |
|---|---|
| Card Operator | read, create |
| Card Supervisor | read, write, create |
| Card Manager | read, write, create, report |
| System Manager | read, write, create, delete, report |
| Card Manager (permlevel 1) | read, write |
| System Manager (permlevel 1) | read, write |
