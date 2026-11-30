# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""Serve Card Mobile's service worker at /cdms/sw.js so its scope is /cdms/ and no wider.

A service worker controls only the paths under its own URL. Frappe HR registers
/assets/hrms/frontend/sw.js, whose scope is /assets/hrms/frontend/, so it never controls /hrms;
an app cannot add Service-Worker-Allowed to /assets. Frappe's static page renderer refuses .js
files from www, so this uses the official `page_renderer` hook. The file is the one
vite-plugin-pwa builds, as in Frappe HR.
"""

import os

import frappe
from frappe.website.page_renderers.base_renderer import BaseRenderer
from werkzeug.wrappers import Response

ENDPOINT = "cdms-sw"
# the one URL the worker may be served at: its allowed scope is then /cdms/ and no wider. The route
# endpoint is also reachable as /cdms-sw, whose scope could be the whole origin, so that is refused.
WORKER_URL = "/cdms/sw.js"


class ServiceWorkerRenderer(BaseRenderer):
	@staticmethod
	def file_path():
		return frappe.get_app_path("card", "public", "frontend", "sw.js")

	def can_render(self):
		request = getattr(frappe.local, "request", None)
		return (
			self.path == ENDPOINT
			and getattr(request, "path", None) == WORKER_URL
			and os.path.isfile(self.file_path())
		)

	def render(self):
		# a fixed file inside the app; no request input reaches the path
		with open(self.file_path(), "rb") as f:  # nosemgrep
			response = Response(f.read(), mimetype="application/javascript")
		# the browser re-checks the worker on every load, so a new build is picked up
		response.headers["Cache-Control"] = "no-cache"
		return response
