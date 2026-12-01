# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Page model of the printed customer statement.

Standard library only. ``build`` takes the facts of one statement (``data``: numbers, dates and names
read by ``card.statement_print``), the texts of the print language (``labels``) and the same texts in
the other language (``second``), and returns the model that ``card.statement_render.render`` prints.
No amount is decided here beyond adding up what ``data`` holds."""

from datetime import date

from card.statement_math import BUCKETS, aging_rows, money, running_balance, vat_amount
from card.statement_render import CENTER, DASH, NUM, TEXT, TEXT_CENTER, amount, whole

# with more rows than this the statement runs over its first page, so the attachments line names no pages
ONE_PAGE_ROWS = 18


def iso(day: date) -> str:
	"""A date as 2026-11-30, kept left to right inside a right-to-left line (isolated)."""
	return "⁦" + day.isoformat() + "⁩"


def month_name(labels, year, month) -> str:
	return f"{labels['month_' + str(int(month))]} {int(year)}"


def period_name(labels, start: date, end: date) -> str:
	first = month_name(labels, start.year, start.month)
	if (start.year, start.month) == (end.year, end.month):
		return first
	return labels["month_range"].format(first, month_name(labels, end.year, end.month))


def build(data, labels, second) -> dict:
	start, end = data["start"], data["end"]
	show_money = bool(data.get("show_money"))
	show_ledger = show_money and bool(data.get("show_ledger"))
	cards = data.get("cards") or []
	single_month = (start.year, start.month) == (end.year, end.month)

	subtotal = money(sum(c.get("net") or 0 for c in cards))
	vat = vat_amount(subtotal, data.get("vat_rate"))
	period_total = money(subtotal + vat)

	sections = [
		_cards_section(data, labels, second, cards, show_money, subtotal, vat, period_total, single_month)
	]
	closing = None
	if show_ledger:
		movements, dues = _movements(data, labels)
		rows, totals = running_balance(data.get("opening"), movements)
		closing = totals["closing"]
		sections.append(_movements_section(data, labels, second, rows, totals))
		sections.append(_aging_section(data, labels, dues, closing))

	model = {
		"lang": data["lang"],
		"title": labels["title"].format(period_name(labels, start, end)),
		"subtitle": second["title"].format(period_name(second, start, end)),
		"grid": _grid(data, labels, closing),
		"sections": sections,
		"notes": _notes(data, labels, cards, closing, sections),
		"signs": [labels["sign_accountant"], labels["sign_finance"], labels["sign_customer"]],
	}
	return model


def _grid(data, labels, closing):
	left = [
		(labels["customer"], data.get("customer_name") or ""),
		(labels["customer_vat"], data.get("customer_tax_id") or ""),
		(labels["project"], data.get("project_name") or ""),
		(labels["contract"], data.get("contract_no") or ""),
	]
	right = [
		(labels["statement_no"], data.get("statement_no") or ""),
		(labels["issue_date"], iso(data["issue_date"])),
		(labels["period"], labels["date_range"].format(iso(data["start"]), iso(data["end"]))),
	]
	due_row = None
	if closing is not None:
		due_row = len(right)
		right.append((labels["balance_due"].format(data.get("currency") or ""), amount(closing)))
	# a value the statement has no source for (VAT number, project, contract) leaves no empty line
	left = [pair for pair in left if pair[1]]
	rows = []
	for index in range(max(len(left), len(right))):
		first = left[index] if index < len(left) else ("", "")
		other = right[index] if index < len(right) else ("", "")
		rows.append((*first, *other, 2 if index == due_row else 0))
	return rows


def _cards_section(data, labels, second, cards, show_money, subtotal, vat, period_total, single_month):
	def used(key):
		return any(c.get(key) for c in cards)

	per_day = bool(cards) and all(c.get("per_day") for c in cards)
	columns = [
		("#", CENTER, 4),
		(labels["card_no"], CENTER, 19),
		(labels["equipment"], TEXT_CENTER, 21),
		(labels["shift"], TEXT_CENTER, 9),
		(labels["work_days"], CENTER, 10),
		(labels["work_hours"], CENTER, 11),
	]
	keys = ["#", "name", "equipment_name", "shift", "days", "hours"]
	# the same optional columns as the report: each prints only when a card has a value for it
	for key, label, kind, width in (
		("stopped", labels["stopped_hours"], NUM, 9),
		("loads", labels["loads"], CENTER, 7),
		("volume", labels["volume"], NUM, 9),
	):
		if used(key):
			columns.append((label, kind, width))
			keys.append(key)
	if show_money:
		columns.append((labels["daily_rate"] if per_day else labels["rate"], NUM, 12))
		keys.append("rate")
		adjusted = used("additions") or used("deductions")
		if adjusted:
			columns.append((labels["card_amount"], NUM, 12))
			keys.append("amount")
			for key in ("additions", "deductions"):
				if used(key):
					columns.append((labels[key], NUM, 9))
					keys.append(key)
		columns.append((labels["net"] if adjusted else labels["amount"], NUM, 14))
		keys.append("net")
	columns = _spread(columns)

	rows = []
	for number, card in enumerate(cards, start=1):
		cells = []
		for key in keys:
			if key == "#":
				cells.append(number)
			elif key in ("days", "loads"):
				cells.append(whole(card.get(key)))
			elif key in ("name", "equipment_name", "shift"):
				cells.append(card.get(key) or "")
			else:
				cells.append(amount(card.get(key)))
		rows.append({"cells": cells})
	if cards:
		total = {
			"days": whole(sum(c.get("days") or 0 for c in cards)),
			"loads": whole(sum(c.get("loads") or 0 for c in cards)),
			"rate": "",
		}
		cells = [(labels["total"], 4)]
		for key in keys[4:]:
			cells.append(total[key] if key in total else amount(money(sum(c.get(key) or 0 for c in cards))))
		rows.append({"kind": "total", "cells": cells})
	totals = []
	if show_money and cards:
		rate = f"{float(data.get('vat_rate') or 0):g}"
		if single_month:
			due_label = labels["month_dues_incl_vat"].format(labels["month_" + str(data["start"].month)])
			due_second = second["month_dues_incl_vat"].format(second["month_" + str(data["start"].month)])
		else:
			due_label, due_second = labels["period_dues_incl_vat"], second["period_dues_incl_vat"]
		totals = [
			(labels["subtotal"], amount(subtotal), second["subtotal"], False),
			(labels["vat"].format(rate), amount(vat), second["vat"].format(rate), False),
			(due_label, amount(period_total), due_second, True),
		]
		if data.get("vat_rate") is None:
			# no sales tax template for the company: the cards total prints alone
			totals = [(labels["total"], amount(subtotal), second["total"], True)]
	period = period_name(labels, data["start"], data["end"])
	return {
		"heading": labels["section_cards"].format(period),
		"columns": columns,
		"rows": rows,
		"totals": totals,
		"notes": [] if cards else [labels["no_cards"]],
	}


def _spread(columns):
	"""The shown columns share the full width in proportion to their own."""
	total = sum(width for _label, _kind, width in columns)
	return [(label, kind, round(width * 100 / total, 2)) for label, kind, width in columns]


def _movements(data, labels):
	"""The ledger movements of the period in date order, then one row per month of dues not yet invoiced."""
	movements = []
	for entry in data.get("movements") or []:
		period = entry.get("period")
		movements.append(
			{
				"date": entry["date"],
				"type": labels["doc_" + entry["type"]],
				"doc_no": entry.get("doc_no") or "",
				"text": _movement_text(entry, labels, period),
				"debit": entry.get("debit") or 0,
				"credit": entry.get("credit") or 0,
			}
		)
	dues = []
	for due in data.get("dues") or []:
		net = money(due.get("net"))
		if net <= 0:
			continue
		total = money(net + vat_amount(net, data.get("vat_rate")))
		name = month_name(labels, due["year"], due["month"])
		dues.append({"year": due["year"], "month": due["month"], "end": due["end"], "total": total})
		movements.append(
			{
				"date": due["end"],
				"type": labels["doc_dues"],
				"doc_no": labels["cards_of"].format(labels["month_" + str(int(due["month"]))]),
				"text": labels["text_dues"].format(name),
				"debit": total,
				"credit": 0,
			}
		)
	return movements, dues


def _movement_text(entry, labels, period):
	kind = entry["type"]
	if kind == "invoice" and period:
		return labels["text_invoice_period"].format(month_name(labels, *period))
	if kind == "credit_note" and entry.get("against"):
		return labels["text_credit_note"].format(entry["against"])
	return labels["text_" + kind]


def _movements_section(data, labels, second, rows, totals):
	columns = [
		("#", CENTER, 4),
		(labels["date"], CENTER, 10),
		(labels["doc_type"], TEXT_CENTER, 13),
		(labels["doc_no"], CENTER, 17),
		(labels["description"], TEXT, 22),
		(labels["debit"], NUM, 11),
		(labels["credit"], NUM, 11),
		(labels["balance"], NUM, 12),
	]
	body = [
		{
			"cells": [
				"–",
				data["start"].isoformat(),
				DASH,
				DASH,
				labels["opening_row"],
				"",
				"",
				amount(totals["opening"]),
			]
		}
	]
	for number, row in enumerate(rows, start=1):
		body.append(
			{
				"cells": [
					number,
					row["date"].isoformat(),
					row["type"],
					row["doc_no"],
					row["text"],
					amount(row["debit"]) if row["debit"] else "",
					amount(row["credit"]) if row["credit"] else "",
					amount(row["balance"]),
				]
			}
		)
	return {
		"heading": labels["section_movements"],
		"columns": columns,
		"rows": body,
		"totals": [
			(labels["opening_balance"], amount(totals["opening"]), second["opening_balance"], False),
			(labels["total_debit"], amount(totals["debit"]), second["total_debit"], False),
			(labels["total_credit"], amount(totals["credit"]), second["total_credit"], False),
			(labels["closing_balance"], amount(totals["closing"]), second["closing_balance"], True),
		],
	}


def _aging_section(data, labels, dues, closing):
	items = []
	for item in data.get("open_items") or []:
		period = item.get("period")
		items.append(
			{
				"document": item.get("doc_no") or "",
				"period": month_name(labels, *period) if period else "",
				"base_date": item["base_date"],
				"amount": item.get("amount") or 0,
			}
		)
	for due in dues:
		items.append(
			{
				"document": labels["dues_of_cards"].format(labels["month_" + str(int(due["month"]))]),
				"period": month_name(labels, due["year"], due["month"]),
				"base_date": due["end"],
				"amount": due["total"],
			}
		)
	# the aging always adds up to the closing balance: what no open document explains prints on its own line
	rest = money((closing or 0) - sum(money(i["amount"]) for i in items))
	if rest:
		items.append(
			{"document": labels["unallocated"], "period": "", "base_date": data["end"], "amount": rest}
		)
	rows, total = aging_rows(items, data["issue_date"])
	columns = [
		(labels["document"], CENTER, 24),
		(labels["period_column"], TEXT_CENTER, 15),
		(labels["age_0_30"], CENTER, 12),
		(labels["age_31_60"], CENTER, 12.5),
		(labels["age_61_90"], CENTER, 12.5),
		(labels["age_over_90"], CENTER, 12.5),
		(labels["total"], CENTER, 11.5),
	]
	body = [
		{
			"cells": [
				row["document"],
				row["period"],
				*[amount(b) for b in row["buckets"]],
				amount(row["total"]),
			]
		}
		for row in rows
	]
	body.append(
		{
			"kind": "total",
			"cells": [
				(labels["total"], 2),
				*[amount(b) for b in total["buckets"][:BUCKETS]],
				amount(total["total"]),
			],
		}
	)
	return {
		"heading": labels["section_aging"].format(iso(data["issue_date"])),
		"columns": columns,
		"rows": body,
	}


def _notes(data, labels, cards, closing, sections):
	notes = []
	words = data.get("words")
	if closing is not None and words:
		notes.append(labels["amount_in_words"].format(words(closing) if callable(words) else words))
	notes.append(labels["review_note"])
	count = int(data.get("attachments") or 0)
	if count:
		printed_rows = sum(len(section.get("rows") or []) for section in sections)
		if printed_rows <= ONE_PAGE_ROWS:
			notes.append(labels["attachments_pages"].format(count, 2, count + 1))
		else:
			notes.append(labels["attachments"].format(count))
	return notes


def attachment_caption(labels, number, card) -> str:
	return labels["attachment_caption"].format(
		number, card.get("name") or "", card.get("equipment_name") or "", card.get("shift") or ""
	)
