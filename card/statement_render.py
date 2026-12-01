# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""HTML of a printed statement (customer and supplier): one visual system for both.

Standard library only. The caller gives a ready model: every text is already in the print language
and every number is final. This module escapes each value and builds the markup; it reads no data,
so the same model always gives the same page.

Model keys (all optional except ``lang``):

- ``lang``: "ar" or "en" (sets the direction of the whole page)
- ``title``, ``subtitle``: the title and its small line in the other language
- ``grid``: rows of ``(label, value, label, value)``; a 5th item names the highlighted value (1 or 2)
- ``notes_top``: short notes under the grid
- ``sections``: ``heading``, ``columns`` (label, kind, width), ``rows`` (``cells``, ``kind``),
  ``totals`` (label, value, second-language label, strong) and ``notes``
- ``notes``: the lines above the signatures
- ``signs``: the signature labels
- ``stamp``: ``src``, ``placement`` (see ``statement_math.stamp_placement``) and ``signature_src``
- ``attachments``: ``caption`` and ``src``, one page each
"""

from html import escape

# cell kinds: number (left to right, right aligned), centred value, text at the start side, centred text
NUM, CENTER, TEXT, TEXT_CENTER = "num", "c", "t", "tc"
CELL_CLASS = {NUM: "cst-num", CENTER: "cst-c", TEXT: "cst-t", TEXT_CENTER: "cst-tc"}
ROW_CLASS = {"total": "cst-total", "group": "cst-group", "sub": "cst-subgroup", "plain": ""}
DASH = "—"


def amount(value) -> str:
	"""1234.5 -> "1,234.50"; a negative balance prints as -n; an empty value prints nothing."""
	if value is None or value == "":
		return ""
	return f"{float(value):,.2f}"


def whole(value) -> str:
	return "" if value is None or value == "" else f"{int(value):,}"


def direction(lang) -> str:
	return "rtl" if (lang or "").startswith(("ar", "ur", "fa", "he")) else "ltr"


def render(model) -> str:
	lang = model.get("lang") or "en"
	side = direction(lang)
	out = [f'<div class="cst" dir="{side}" lang="{escape(lang)}">']
	out.append(_title(model, side))
	out.append(_grid(model.get("grid") or []))
	for note in model.get("notes_top") or []:
		out.append(f'<p class="cst-flag">{escape(note)}</p>')
	for section in model.get("sections") or []:
		out.append(_section(section))
	out.append('<div class="cst-end">')
	for note in model.get("notes") or []:
		out.append(f'<p class="cst-note">{escape(note)}</p>')
	out.append(_signs(model.get("signs") or [], model.get("stamp")))
	out.append("</div>")
	for attachment in model.get("attachments") or []:
		out.append(_attachment(attachment))
	out.append("</div>")
	return "".join(out)


def _title(model, side) -> str:
	other = "ltr" if side == "rtl" else "rtl"
	subtitle = model.get("subtitle")
	sub = f'<div class="cst-sub" dir="{other}">{escape(subtitle)}</div>' if subtitle else ""
	return f'<div class="cst-title"><h1>{escape(model.get("title") or "")}</h1>{sub}</div>'


def _grid(rows) -> str:
	if not rows:
		return ""
	out = ['<table class="cst-grid">']
	for row in rows:
		highlighted = row[4] if len(row) > 4 else 0
		out.append("<tr>")
		for index in (0, 1):
			label, value = row[index * 2], row[index * 2 + 1]
			css = "cst-gv cst-due" if highlighted == index + 1 else "cst-gv"
			if index:
				out.append('<td class="cst-gap"></td>')
			if label:
				out.append(
					f'<td class="cst-gl">{escape(label)}</td><td class="{css}">{escape(str(value))}</td>'
				)
			else:
				out.append('<td class="cst-ge" colspan="2"></td>')
		out.append("</tr>")
	out.append("</table>")
	return "".join(out)


def _section(section) -> str:
	out = [f'<h3 class="cst-h">{escape(section.get("heading") or "")}</h3>']
	columns = section.get("columns") or []
	if columns:
		out.append('<table class="cst-rows"><thead><tr>')
		for label, _kind, width in columns:
			out.append(f'<th style="width: {width:g}%">{escape(label)}</th>')
		out.append("</tr></thead><tbody>")
		for row in section.get("rows") or []:
			out.append(_row(row, columns))
		out.append("</tbody></table>")
	totals = section.get("totals") or []
	if totals:
		out.append('<table class="cst-totals">')
		for label, value, second, strong in totals:
			css = ' class="cst-strong"' if strong else ""
			out.append(
				f'<tr{css}><td class="cst-k">{escape(label)}</td><td class="cst-v">{escape(value)}</td>'
				f'<td class="cst-k2">{escape(second)}</td></tr>'
			)
		out.append("</table>")
	for note in section.get("notes") or []:
		out.append(f'<p class="cst-flag">{escape(note)}</p>')
	return "".join(out)


def _row(row, columns) -> str:
	css = ROW_CLASS.get(row.get("kind") or "plain", "")
	out = [f'<tr class="{css}">' if css else "<tr>"]
	cells = row.get("cells") or []
	index = 0
	for cell in cells:
		# a cell is a value, or (value, span) to cover several columns (the label of a total row)
		value, span = cell if isinstance(cell, tuple) else (cell, 1)
		kind = TEXT_CENTER if span > 1 else columns[index][1]
		attr = f' colspan="{span}"' if span > 1 else ""
		out.append(f'<td class="{CELL_CLASS[kind]}"{attr}>{escape("" if value is None else str(value))}</td>')
		index += span
	out.append("</tr>")
	return "".join(out)


def _signs(labels, stamp) -> str:
	if not labels:
		return ""
	# the free area over the signature lines; its lower edge is the line itself, so the stamp is placed
	# from the line whatever the height of the labels under it
	out = ['<div class="cst-signs"><div class="cst-zone">']
	if stamp and stamp.get("src"):
		place = stamp.get("placement") or {}
		style = (
			f"left: {float(place.get('left', 50)):g}%; bottom: {float(place.get('lift', 0)):g}mm; "
			f"transform: translateX(-50%) rotate({float(place.get('angle', 0)):g}deg);"
		)
		out.append(f'<img class="cst-stamp" alt="" src="{escape(stamp["src"])}" style="{style}">')
		if stamp.get("signature_src"):
			# the signature sits on the stamp, a little to its side, and keeps its own small tilt
			sign_style = (
				f"left: {float(place.get('left', 50)):g}%; bottom: {float(place.get('lift', 0)) + 7:g}mm; "
				f"transform: translateX(-50%) rotate({float(place.get('angle', 0)) / 4:g}deg);"
			)
			out.append(
				f'<img class="cst-signature" alt="" src="{escape(stamp["signature_src"])}" style="{sign_style}">'
			)
	out.append('</div><table class="cst-lines"><tr>')
	for _label in labels:
		out.append('<td><span class="cst-line"></span></td>')
	out.append('</tr><tr class="cst-names">')
	for label in labels:
		out.append(f"<td>{escape(label)}</td>")
	out.append("</tr></table></div>")
	return "".join(out)


def _attachment(attachment) -> str:
	return (
		'<div class="cst-att"><p class="cst-cap">'
		f"{escape(attachment.get('caption') or '')}</p>"
		f'<div class="cst-img"><img alt="" src="{escape(attachment.get("src") or "")}"></div></div>'
	)
