# Copyright (c) 2026, SDCE and contributors
# For license information, please see LICENSE
"""The HTTP methods a whitelisted function declares, for the tests that pin them."""

import frappe


def declared_methods(fn):
	"""Sorted list of the methods in the function's ``@frappe.whitelist(methods=...)``.

	Frappe 16.63 stores the methods as a tuple and adds QUERY to every function that allows GET (a read with
	a request body; Frappe rolls back any write made in a QUERY request). That implied QUERY is left out here,
	so the tests state what the decorator declares on every supported Frappe version. A QUERY on a function
	that does not allow GET was declared in the decorator and stays in the answer."""
	methods = frappe.allowed_http_methods_for_whitelisted_func[fn]
	return sorted(m for m in methods if m != "QUERY" or "GET" not in methods)
