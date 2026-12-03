# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""The print choices of the statement PDF (Owner 2026-12-02): the print format, the letter
head and the orientation that the user picked on the report print page reach the server
PDF of the Equipment Customer Statement and the Equipment Supplier Statement.

The server still runs the report itself and never takes HTML from the browser. A report
print format of type "JS" is a template the browser renders, so for a format other than
the standard one the page given to the Chrome generator carries the template, the rows of
the report run and a small runtime (``statement_print_runtime.js`` and Frappe's installed
``microtemplate.js``); Chrome renders the template before it prints. The author of a print
format or of a letter head can already run script in that Chrome (document prints, letter
head scripts), so this opens no new door. The standard format keeps its Python page."""

import json
from urllib.parse import urlsplit

import frappe
from frappe import _
from frappe.utils import cint, get_url, today

LANDSCAPE = "Landscape"
PORTRAIT = "Portrait"
RUNTIME = "statement_print_runtime.js"


def print_choices(print_format=None, letter_head=None, orientation=None):
	"""The three choices as plain values. An orientation other than the two names is refused."""
	for value in (print_format, letter_head, orientation):
		if value is not None and not isinstance(value, str):
			frappe.throw(_("Invalid print settings"))
	if orientation and orientation not in (PORTRAIT, LANDSCAPE):
		frappe.throw(_("Invalid print settings"))
	return frappe._dict(
		print_format=(print_format or "").strip() or None,
		letter_head=(letter_head or "").strip() or None,
		orientation=orientation or None,
	)


def chosen_format(report_name, standard_format, print_format):
	"""The template of the chosen print format, or None for the standard format (no choice is
	the standard format). The format must be an enabled Report print format of this report;
	the caller has checked that the user may print the report, which is the rule of
	``frappe.desk.query_report.get_print_format_data`` for reading a report print format."""
	if not print_format or print_format == standard_format:
		return None
	fmt = frappe.db.get_value(
		"Print Format",
		{"name": print_format, "disabled": 0, "print_format_for": "Report"},
		["name", "report", "html", "css", "print_format_type"],
		as_dict=True,
	)
	if not fmt or fmt.report != report_name:
		frappe.throw(
			_("Print Format {0} is not an enabled print format of the report {1}.").format(
				frappe.bold(frappe.utils.escape_html(print_format)), frappe.bold(_(report_name))
			)
		)
	if fmt.print_format_type == "Jinja" or not fmt.html:
		frappe.throw(
			_("Print Format {0} cannot be used for the PDF of this statement: it is not a JS format.").format(
				frappe.bold(frappe.utils.escape_html(print_format))
			)
		)
	return fmt


def letter_head_parts(letter_head, filters):
	"""{"header": html, "footer": html} of the chosen letter head, rendered by Frappe as for the
	report print page (the user needs to read Letter Head, as there). Empty without a choice."""
	if not letter_head:
		return {}
	if not frappe.db.exists("Letter Head", {"name": letter_head, "disabled": 0}):
		frappe.throw(
			_("Letter Head {0} was not found or is disabled.").format(
				frappe.bold(frappe.utils.escape_html(letter_head))
			)
		)
	try:
		from frappe.utils.print_format import render_letterhead_for_print
	except ImportError:
		frappe.throw(_("This Frappe version cannot add a letter head to the PDF of a report."))
	# the letter head template is not escaped by Frappe and its result runs in the server's Chrome, so a
	# filter value (the user's own text) is escaped before the template sees it
	doc = {
		key: frappe.utils.escape_html(value) if isinstance(value, str) else value
		for key, value in dict(filters or {}).items()
		if not isinstance(value, list | dict)
	}
	return render_letterhead_for_print(letterhead=letter_head, doc=doc) or {}


def header_footer(parts):
	"""The letter head as the two blocks the Chrome generator repeats on every page."""
	header = footer = ""
	if parts.get("header"):
		header = f'<div id="header-html"><div class="letter-head">{parts["header"]}</div></div>'
	if parts.get("footer"):
		footer = f'<div id="footer-html"><div class="letter-head-footer">{parts["footer"]}</div></div>'
	return header, footer


def with_letter_head(html, parts):
	"""The page of the standard format with the letter head blocks placed in its body."""
	header, footer = header_footer(parts or {})
	if header:
		html = html.replace("<body>", "<body>" + header, 1)
	if footer:
		head, sep, tail = html.rpartition("</body>")
		html = head + footer + sep + tail
	return html


def pdf_options(margins, orientation):
	"""The options of the Chrome generator. It sets the paper itself and ignores the page size
	of the CSS, so the orientation goes here."""
	options = dict(margins)
	if orientation == LANDSCAPE:
		options["orientation"] = LANDSCAPE
	return options


def _script_json(value):
	"""JSON that is safe inside a <script> element."""
	text = json.dumps(value, default=str, ensure_ascii=False)
	return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _script_text(path):
	# a fixed app file, never user input
	with open(path, encoding="utf-8") as f:  # nosemgrep
		return f.read().replace("</script", "<\\/script")


def _currency_payload(filters):
	"""What ``format_currency`` of the print runtime needs: the currency of the statement's company, its
	symbol and side, and the site's currency precision (the same inputs as Desk's ``format_currency``)."""
	company = (filters or {}).get("company")
	code = (
		company
		and isinstance(company, str)
		and frappe.get_cached_value("Company", company, "default_currency")
	)
	info = (code and frappe.db.get_value("Currency", code, ["symbol", "symbol_on_right"], as_dict=True)) or {}
	return {
		"currency": code or None,
		"currencies": {
			code: {"symbol": info.get("symbol"), "symbol_on_right": cint(info.get("symbol_on_right"))}
		}
		if code
		else {},
		"currency_precision": cint(frappe.db.get_default("currency_precision")) or None,
		"hide_currency_symbol": cint(frappe.db.get_default("hide_currency_symbol")),
	}


def content_security_policy(origin=None):
	"""The policy of the page that renders a print format in the server's Chrome (security review S1).
	A format that prints a row value without escaping must not make that Chrome fetch an address or send data:
	nothing loads except the site's own print styles, fonts and images (and data: images); the format's inline
	script and the runtime stay allowed."""
	if origin is None:
		parts = urlsplit(get_url())
		origin = f"{parts.scheme}://{parts.netloc}"
	return "; ".join(
		(
			"default-src 'none'",
			"script-src 'unsafe-inline' 'unsafe-eval'",
			f"style-src 'unsafe-inline' {origin}",
			f"img-src {origin} data:",
			f"font-src {origin} data:",
			"connect-src 'none'",
			"form-action 'none'",
			"base-uri 'none'",
		)
	)


def template_page(report_name, fmt, filters, columns, rows, summary, parts, orientation):
	"""The page for the Chrome generator when a JS print format other than the standard one
	was chosen: the layout of Frappe's report print page (print styles, letter head, the
	format's own CSS) around the template, which Chrome renders from the rows given here."""
	import frappe.www.printview
	from frappe.translate import get_all_translations
	from frappe.utils.jinja_globals import bundled_asset, is_rtl

	esc = frappe.utils.escape_html
	lang = frappe.local.lang or "en"
	rtl = bool(is_rtl())
	landscape = orientation == LANDSCAPE
	payload = {
		"template": fmt.html,
		"report_name": report_name,
		"title": _(report_name),
		"filters": dict(filters or {}),
		"columns": columns or [],
		"rows": [row for row in (rows or []) if isinstance(row, dict)],
		"summary": summary or [],
		"print_settings": {
			"print_format": fmt.name,
			"orientation": orientation or PORTRAIT,
			"with_letter_head": 1 if parts else 0,
		},
		"landscape": landscape,
		"lang": lang,
		"rtl": rtl,
		"today": today(),
		"date_format": frappe.db.get_default("date_format") or "yyyy-mm-dd",
		"number_format": frappe.db.get_default("number_format") or "#,###.##",
		"float_precision": cint(frappe.db.get_default("float_precision")) or 3,
		**_currency_payload(filters),
		"messages": get_all_translations(lang),
		"error_title": _("The print format could not be rendered."),
	}
	print_style = frappe.db.get_single_value("Print Settings", "print_style") or "Redesign"
	print_css = frappe.www.printview.get_print_style(print_style, for_legacy=True)
	bundle = get_url(bundled_asset("print.bundle.css", rtl))
	header, footer = header_footer(parts or {})
	engine = frappe.get_app_path("frappe", "public", "js", "frappe", "microtemplate.js")
	return (
		f'<!DOCTYPE html><html lang="{esc(lang)}" dir="{"rtl" if rtl else "ltr"}"><head><meta charset="utf-8">'
		f'<meta http-equiv="Content-Security-Policy" content="{esc(content_security_policy())}">'
		f"<title>{esc(_(report_name))}</title>"
		f'<link href="{esc(bundle)}" rel="stylesheet">'
		f"<style>{print_css}</style><style>{fmt.css or ''}</style></head><body>"
		f'<div class="print-format-gutter"><div class="print-format{" landscape" if landscape else ""}">'
		f'{header}<div id="card-statement-body"></div>{footer}</div></div>'
		f'<script type="application/json" id="card-statement-data">{_script_json(payload)}</script>'
		f"<script>{_script_text(frappe.get_app_path('card', RUNTIME))}</script>"
		f"<script>{_script_text(engine)}</script>"
		"<script>card_statement_render();</script>"
		"</body></html>"
	)
