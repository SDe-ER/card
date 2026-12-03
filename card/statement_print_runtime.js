// Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
// For license information, please see LICENSE
//
// Runs inside the page that card.statement_print gives to the Chrome PDF generator. A report print format of type
// "JS" is a template the browser renders; the server cannot. This file gives the template the small part of the
// Desk it uses, then renders it into the page with Frappe's own template engine (the installed microtemplate.js
// is placed after this file). The data comes from the server (the report run), never from the browser.
(function () {
	var payload = JSON.parse(document.getElementById("card-statement-data").textContent);
	var messages = payload.messages || {};

	var escape_html = function (txt) {
		return String(txt === undefined || txt === null ? "" : txt)
			.replace(/&/g, "&amp;")
			.replace(/</g, "&lt;")
			.replace(/>/g, "&gt;")
			.replace(/"/g, "&quot;")
			.replace(/'/g, "&#39;")
			.replace(/`/g, "&#x60;");
	};
	var cint = function (v) {
		var n = parseInt(v, 10);
		return isNaN(n) ? 0 : n;
	};
	var flt = function (v, decimals) {
		var n = parseFloat(String(v === undefined || v === null ? "" : v).replace(/,/g, ""));
		if (isNaN(n)) n = 0;
		return decimals === undefined || decimals === null ? n : Number(n.toFixed(decimals));
	};
	// the number format of the site, for example "#,###.##": the last separator before the decimals is the
	// decimal mark, the one before it the group mark
	var number_info = function (format) {
		var marks = String(format || "#,###.##").replace(/#/g, "");
		var decimal = marks.length > 1 ? marks.charAt(marks.length - 1) : marks === "." ? "." : "";
		var group = marks.length > 1 ? marks.charAt(0) : marks === "." ? "" : marks;
		var precision = decimal ? String(format).split(decimal).pop().length : 0;
		return { decimal: decimal || ".", group: group, precision: precision };
	};
	var format_number = function (v, format, decimals) {
		var info = number_info(format || payload.number_format);
		if (decimals === undefined || decimals === null) {
			decimals = format ? info.precision : cint(payload.float_precision) || 3;
		}
		var n = flt(v, decimals);
		var parts = Math.abs(n).toFixed(decimals).split(".");
		var whole = info.group ? parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, info.group) : parts[0];
		return (n < 0 ? "-" : "") + whole + (parts[1] ? info.decimal + parts[1] : "");
	};
	var str_to_user = function (value) {
		var m = /^(\d{4})-(\d{2})-(\d{2})(.*)$/.exec(String(value || ""));
		if (!m) return value ? String(value) : "";
		return (
			String(payload.date_format || "yyyy-mm-dd")
				.replace("yyyy", m[1])
				.replace("mm", m[2])
				.replace("dd", m[3]) + m[4]
		);
	};
	var translate = function (txt, replace, context) {
		var key = context ? txt + ":" + context : txt;
		var out = messages[key] || messages[txt] || txt;
		if (replace && typeof replace === "object") {
			out = String(out).replace(/\{(\d+)\}/g, function (match, i) {
				return replace[i] === undefined ? match : replace[i];
			});
		}
		return out;
	};

	window.__ = translate;
	window.cint = cint;
	window.flt = flt;
	window.cstr = function (v) {
		return v === undefined || v === null ? "" : String(v);
	};
	window.in_list = function (list, item) {
		return (list || []).indexOf(item) !== -1;
	};
	window.format_number = format_number;
	// as Desk's format_currency: the symbol of the given currency (the company's currency without one) on the
	// side the currency says, unless the site hides currency symbols
	window.format_currency = function (v, currency, decimals) {
		if (decimals === undefined || decimals === null)
			decimals = cint(payload.currency_precision) || 2;
		var number = format_number(v, null, decimals);
		var code = currency || payload.currency;
		var info = (payload.currencies || {})[code] || {};
		var symbol = info.symbol || code;
		if (!symbol || cint(payload.hide_currency_symbol)) return number;
		return info.symbol_on_right
			? number + " " + translate(symbol)
			: translate(symbol) + " " + number;
	};
	window.frappe = {
		_messages: messages,
		templates: {},
		boot: { lang: payload.lang, sysdefaults: { number_format: payload.number_format } },
		provide: function () {},
		throw: function (message) {
			throw new Error(message);
		},
		utils: {
			escape_html: escape_html,
			is_rtl: function () {
				return !!payload.rtl;
			},
			get_random: function (length) {
				var out = "";
				while (out.length < length)
					out += "abcdefghijklmnopqrstuvwxyz".charAt(Math.floor(Math.random() * 26));
				return out;
			},
		},
		datetime: {
			str_to_user: str_to_user,
			get_today: function () {
				return payload.today;
			},
			now_date: function () {
				return payload.today;
			},
		},
		defaults: {
			get_default: function (key) {
				return (payload.defaults || {})[key];
			},
		},
		format: function (value) {
			return value === undefined || value === null ? "" : String(value);
		},
	};

	window.card_statement_render = function () {
		var target = document.getElementById("card-statement-body");
		var report = {
			report_name: payload.report_name,
			raw_data: {
				columns: payload.columns,
				result: payload.rows,
				report_summary: payload.summary,
			},
			columns: payload.columns,
			data: payload.rows,
			get_filter_values: function () {
				return payload.filters;
			},
		};
		try {
			target.innerHTML = frappe.render(payload.template, {
				title: payload.title,
				subtitle: null,
				print_settings: payload.print_settings,
				landscape: !!payload.landscape,
				filters: payload.filters,
				data: payload.rows,
				original_data: payload.rows,
				columns: payload.columns,
				report: report,
				can_use_smaller_font: 0,
			});
		} catch (e) {
			// the PDF then says what failed, in place of an empty page
			target.innerHTML =
				'<p id="card-statement-error" style="color:#b91c1c;font-weight:700">' +
				escape_html(payload.error_title) +
				"</p><pre>" +
				escape_html(e && e.message ? e.message : e) +
				"</pre>";
		}
	};
})();
