# Copyright (c) 2026, Shams Dubai Contracting Est. (SDCE) and contributors
# For license information, please see LICENSE
"""CARD Mobile parity phase (b): Equipment and its assignments (Owner decision DEC-20261130-002, FR-208).

A user who can work on Card Equipment or Card Equipment Assignment in Desk can do the same in Card Mobile, under
that user's own roles, and sees exactly what Desk shows: no more, no less. The screens are driven by the DocType
itself, so nothing here has a field list or a rule of its own:

- the form is the DocType's own meta, cut to what the user's roles may read (permlevel 0, 1, 2 ...). A field above
  the user's read level is never described and never returned; ``Currency`` fields at level 1 or 2 (rates, values)
  therefore reach only the roles Desk shows them to. A field is typable only when it is not read only and the user's
  roles write its level;
- reads go through ``frappe.get_list`` / ``frappe.get_doc`` + ``check_permission("read")`` (DocPerm, Company and
  Project User Permissions, the DocType's ``has_permission`` and ``permission_query_conditions`` hooks);
- writes load the stored document, set only the typed fields and call its own ``insert`` / ``save`` / ``delete``, so
  every controller rule (identity keys, commercial-change reason, unit components, assignment overlap, company
  isolation) runs unchanged. A save of an existing record carries the ``modified`` the user saw;
- the unit actions of the Desk form (replace or move a component) are the existing methods of
  ``card.card.doctype.card_equipment.card_equipment``; the app calls them as they are.

No ``ignore_permissions`` anywhere. A Card Operator has no DocPerm on these DocTypes and gets nothing here (the
operator's own machines stay on the home screen). Files (registration, inspection, insurance and TUV attachments),
the activity heatmap and Desk's connections panel are not part of this phase."""

import json

import frappe
from frappe import _
from frappe.model import no_value_fields, table_fields
from frappe.utils import cint, cstr, strip_html_tags

from card.mobile import has_app_permission
from card.report_access import permitted_companies, role_reads

# DocType -> what its list shows and filters on. Every name is checked against the DocType's meta and the user's
# read levels before it is used; the registry only picks among fields Desk's list view has too.
CONFIG = {
	"Card Equipment": {
		"list_fields": (
			"name",
			"equipment_name",
			"equipment_type",
			"company",
			"ownership",
			"status",
			"current_project",
			"operator_name",
			"plate_no",
			"rental_direction",
		),
		"filter_fields": (
			"company",
			"status",
			"equipment_type",
			"current_project",
			"ownership",
			"rental_direction",
		),
		"search_fields": ("name", "equipment_name", "plate_no", "serial_no"),
		"order_by": "equipment_name asc, name asc",
	},
	# phase (c), FR-207: the transport list (the amount is permlevel 0 on this DocType, so every reader sees it, as on
	# Desk; the financial decision fields are permlevel 1 and read only)
	"Equipment Transport": {
		"list_fields": (
			"name",
			"date",
			"project",
			"company",
			"transport_supplier",
			"destination_type",
			"responsibility",
			"amount",
			"docstatus",
			"workflow_state",
		),
		"filter_fields": (
			"company",
			"project",
			"transport_supplier",
			"destination_type",
			"responsibility",
			"docstatus",
		),
		"search_fields": ("name", "project", "transport_supplier", "remarks"),
		"order_by": "date desc, name desc",
	},
	"Card Equipment Assignment": {
		"list_fields": (
			"name",
			"equipment",
			"equipment_name",
			"project",
			"from_date",
			"to_date",
			"status",
			"site_location",
		),
		"filter_fields": ("equipment", "project", "status"),
		"search_fields": ("name", "equipment_name"),
		"order_by": "from_date desc, name desc",
	},
}

# the value types the app can type into; anything else (files, HTML, buttons, dynamic links) is left to Desk
TYPED = frozenset(
	{
		"Data",
		"Small Text",
		"Text",
		"Int",
		"Float",
		"Currency",
		"Percent",
		"Date",
		"Datetime",
		"Select",
		"Check",
		"Link",
		"Phone",
	}
)
LAYOUT = ("Section Break", "Tab Break")
DEFAULT_PAGE = 20
MAX_PAGE = 100
MAX_ROWS = 200
SEARCH_PAGE = 20


# ---------- who is asking ----------
def _config(doctype):
	if not isinstance(doctype, str) or doctype not in CONFIG:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return CONFIG[doctype]


def _require(doctype):
	"""The app gate, the DocType in the registry and a role read on it without an owner restriction."""
	config = _config(doctype)
	if not has_app_permission(require_employee=False) or not role_reads(doctype):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return config


def _levels(doctype, ptype):
	"""The permlevels the user's ROLES grant ``ptype`` on at the DocType's own permissions table (level 0 only when
	the DocType has no row for the user's roles: the caller checked the right itself)."""
	if frappe.session.user == "Administrator":
		return {0, 1, 2, 3, 4, 5, 6, 7, 8, 9}
	roles = set(frappe.get_roles())
	levels = {
		cint(p.permlevel) for p in frappe.get_meta(doctype).permissions if p.get(ptype) and p.role in roles
	}
	# level 0 is always readable here: every caller passed the read check of the DocType or of the record first (the
	# meta permissions table already carries a Custom DocPerm, as Frappe's own get_permlevel_access reads it)
	return {0, *levels} if ptype == "read" else levels


def _role_can(doctype, ptype):
	if frappe.session.user == "Administrator":
		return True
	perms = frappe.permissions.get_role_permissions(frappe.get_meta(doctype))
	return bool(perms.get(ptype))


def _readable(doctype, df):
	return cint(df.permlevel) in _levels(doctype, "read")


def _typed_fields(meta):
	"""The fields the app can describe: not hidden, of a typed kind, or a table, or a section. A hidden Section or
	Tab Break hides the fields up to the next break, as in Desk."""
	hidden_region = False
	for df in meta.fields:
		if df.fieldtype in LAYOUT:
			hidden_region = bool(df.hidden)
			if hidden_region:
				continue
		elif hidden_region or df.hidden:
			continue
		if df.fieldtype in LAYOUT or df.fieldtype in TYPED or df.fieldtype in table_fields:
			yield df


def _column(parent, df, write_levels):
	out = {
		"fieldname": df.fieldname,
		"label": _(df.label or df.fieldname, context=parent),
		"fieldtype": df.fieldtype,
		"reqd": cint(df.reqd),
		"read_only": cint(df.read_only),
		"permlevel": cint(df.permlevel),
		"write": bool(
			not cint(df.read_only) and df.fieldtype in TYPED and cint(df.permlevel) in write_levels
		),
	}
	if df.fieldtype == "Select":
		out["options"] = [o for o in cstr(df.options).split("\n")]
	elif df.fieldtype == "Link":
		out["options"] = df.options
	return out


def _form(doctype):
	"""The DocType's fields as the user may see them: sections, fields and tables above the user's read level are
	left out; every field says whether the user may type into it."""
	meta = frappe.get_meta(doctype)
	read = _levels(doctype, "read")
	write = _levels(doctype, "write")
	sections = []
	current = {"label": "", "fields": []}
	for df in _typed_fields(meta):
		if df.fieldtype in LAYOUT:
			if current["fields"]:
				sections.append(current)
			current = {"label": _(df.label, context=doctype) if df.label else "", "fields": []}
			continue
		if cint(df.permlevel) not in read:
			continue
		column = _column(doctype, df, write)
		if df.fieldtype in table_fields:
			child = frappe.get_meta(df.options)
			column["write"] = bool(not cint(df.read_only) and cint(df.permlevel) in write)
			column["columns"] = [
				_column(doctype, c, write)
				for c in child.fields
				if c.fieldtype in TYPED and not c.hidden and cint(c.permlevel) in read
			]
			column["columns"] = [dict(c, write=c["write"] and column["write"]) for c in column["columns"]]
		current["fields"].append(column)
	if current["fields"]:
		sections.append(current)
	return sections


def _access(doctype):
	return {
		"doctype": doctype,
		"create": _role_can(doctype, "create"),
		"write": _role_can(doctype, "write"),
		"delete": _role_can(doctype, "delete"),
		"print": _role_can(doctype, "print"),
		"read_levels": sorted(_levels(doctype, "read")),
		"write_levels": sorted(_levels(doctype, "write")),
	}


@frappe.whitelist(methods=["GET"])
def get_doc_form(doctype: str):
	"""The DocType's form for the signed-in user (see the module docstring) and the user's rights on it. For a new
	record the company is preset when the user may use exactly one. Reads only."""
	_require(doctype)
	companies = permitted_companies(doctype)
	meta = frappe.get_meta(doctype)
	return {
		**_access(doctype),
		"title_field": meta.title_field,
		"sections": _form(doctype),
		# what a new record starts with, resolved by Frappe ("Today", "Now", a Check's 0 or 1, user defaults), for
		# the fields this user reads; the app never sees an unresolved default
		"defaults": _defaults(doctype),
		# only for a user who reads the company field (Card Supervisor does not; the assignment has none)
		"default_company": companies[0]
		if len(companies) == 1 and _field_readable(doctype, "company")
		else None,
		"filters": [f for f in CONFIG[doctype]["filter_fields"] if _field_readable(doctype, f)],
	}


def _defaults(doctype):
	meta = frappe.get_meta(doctype)
	new = frappe.new_doc(doctype)
	out = {}
	for df in meta.fields:
		if df.fieldtype not in TYPED or df.hidden or not _readable(doctype, df):
			continue
		if df.default in (None, "") and not df.fieldtype == "Check":
			continue
		value = _value(new, df.fieldname)
		if df.fieldtype == "Check":
			value = cint(value)
		if value not in (None, ""):
			out[df.fieldname] = value
	return out


def _field_readable(doctype, fieldname):
	if fieldname == "docstatus":  # a standard column, not a DocField: filterable on a submittable DocType
		return bool(frappe.get_meta(doctype).is_submittable)
	df = frappe.get_meta(doctype).get_field(fieldname)
	return bool(df) and _readable(doctype, df)


# ---------- reading ----------
def _bounded(value, default, low, high):
	try:
		number = default if value in (None, "") else int(value)
	except (TypeError, ValueError):
		frappe.throw(_("Invalid page"), frappe.ValidationError)
	if not low <= number <= high:
		frappe.throw(_("Invalid page"), frappe.ValidationError)
	return number


def _like(text):
	"""``text`` as a LIKE pattern that matches it literally: a percent sign, an underscore or a backslash typed in a
	search box is text."""
	escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
	return f"%{escaped}%"


def _parse(filters):
	if filters in (None, ""):
		return {}
	try:
		parsed = json.loads(filters) if isinstance(filters, str) else filters
	except ValueError:
		parsed = None
	if not isinstance(parsed, dict):
		frappe.throw(_("Unsupported filter value"), frappe.ValidationError)
	return parsed


@frappe.whitelist(methods=["GET"])
def list_docs(
	doctype: str,
	filters: str | None = None,
	txt: str | None = None,
	start: int | None = None,
	page_length: int | None = None,
):
	"""The records the user may read, as Desk's list shows them (``{"rows", "start", "page_length", "has_more"}``).
	``filters`` is JSON over the DocType's filter fields only; a field the user cannot read is refused, a column the
	user cannot read is not returned. Reads only."""
	config = _require(doctype)
	given = _parse(filters)
	where = {}
	for key, value in given.items():
		if key not in config["filter_fields"] or not _field_readable(doctype, key):
			frappe.throw(_("Unsupported filter value"), frappe.ValidationError)
		if value in (None, ""):
			continue
		if not isinstance(value, str | int):
			frappe.throw(_("Unsupported filter value"), frappe.ValidationError)
		if key == "docstatus":
			if str(value) not in ("0", "1", "2"):
				frappe.throw(_("Unsupported filter value"), frappe.ValidationError)
			value = int(value)
		where[key] = value
	text = cstr(txt).strip()
	or_filters = None
	if text:
		searchable = [f for f in config["search_fields"] if f == "name" or _field_readable(doctype, f)]
		or_filters = [[doctype, f, "like", _like(text)] for f in searchable]
	size = _bounded(page_length, DEFAULT_PAGE, 1, MAX_PAGE)
	offset = _bounded(start, 0, 0, 1_000_000)
	fields = [f for f in config["list_fields"] if f == "name" or _field_readable(doctype, f)]
	rows = frappe.get_list(
		doctype,
		fields=fields,
		filters=where,
		or_filters=or_filters,
		order_by=config["order_by"],
		limit_start=offset,
		limit_page_length=size + 1,
	)
	return {"rows": rows[:size], "start": offset, "page_length": size, "has_more": len(rows) > size}


def _value(doc, fieldname):
	value = doc.get(fieldname)
	return frappe.as_unicode(value) if hasattr(value, "isoformat") else value


def _row_payload(row, child_meta, read):
	out = {"name": row.name}
	for df in child_meta.fields:
		if df.fieldtype in TYPED and not df.hidden and cint(df.permlevel) in read:
			out[df.fieldname] = _value(row, df.fieldname)
	return out


def _payload(doc):
	"""The stored document as Desk shows it to this user: values above the user's read levels are dropped."""
	doctype = doc.doctype
	doc.apply_fieldlevel_read_permissions()
	read = _levels(doctype, "read")
	meta = frappe.get_meta(doctype)
	out = {}
	for df in meta.fields:
		if cint(df.permlevel) not in read or df.hidden:
			continue
		if df.fieldtype in TYPED:
			out[df.fieldname] = _value(doc, df.fieldname)
		elif df.fieldtype in table_fields:
			child = frappe.get_meta(df.options)
			out[df.fieldname] = [_row_payload(r, child, read) for r in doc.get(df.fieldname) or []]
	out["name"] = doc.name
	out["modified"] = cstr(doc.modified)
	out["docstatus"] = cint(doc.docstatus)
	return out


def _load(doctype, name):
	if not isinstance(name, str) or not name:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return frappe.get_doc(doctype, name)


def workflow_allows_edit(doc):
	"""Desk makes a record read only unless one of the user's roles may edit in its current Workflow state
	(``allow_edit`` of the Workflow Document State). Without an active Workflow nothing is added to the permission
	check. The state is read from the Workflow's own state field; a record without a state takes the first state of
	its docstatus, as Desk does. Administrator edits, as in Desk."""
	from frappe.model.workflow import get_workflow_name

	name = get_workflow_name(doc.doctype)
	if not name or frappe.session.user == "Administrator":
		return True
	workflow = frappe.get_cached_doc("Workflow", name)
	state = doc.get(workflow.workflow_state_field or "workflow_state")
	if not state:
		state = next(
			(row.state for row in workflow.states if cint(row.doc_status) == cint(doc.docstatus)), None
		)
	if not state:
		return True
	roles = set(frappe.get_roles())
	return any(row.state == state and row.allow_edit in roles for row in workflow.states)


def _has(ptype, doc):
	return bool(frappe.has_permission(doc.doctype, ptype, doc=doc))


@frappe.whitelist(methods=["GET"])
def get_doc(doctype: str, name: str):
	"""One record as Desk's form loads it for this user, and what the user may do with it. Reads only."""
	_require(doctype)
	doc = _load(doctype, name)
	doc.check_permission("read")
	# the flags first: the payload strips the values the user may not read, in place
	actions = {
		"edit": _has("write", doc) and workflow_allows_edit(doc),
		"delete": _has("delete", doc),
	}
	return {"doc": _payload(doc), "actions": actions}


@frappe.whitelist(methods=["GET"])
def search_link(doctype: str, fieldname: str, txt: str | None = None, table: str | None = None):
	"""Desk's link search of one Link field of the DocType (or of one of its tables), under the user's own read
	right on the field's DocType and on the field itself. The target comes from the field, never from the caller.
	``[{"value", "label"}]``. Reads only."""
	_require(doctype)
	meta = frappe.get_meta(doctype)
	if table:
		parent_df = meta.get_field(table)
		if not parent_df or parent_df.fieldtype not in table_fields or not _readable(doctype, parent_df):
			frappe.throw(_("Not permitted"), frappe.PermissionError)
		meta = frappe.get_meta(parent_df.options)
	df = meta.get_field(fieldname)
	if not df or df.fieldtype != "Link" or df.hidden or not _readable(doctype, df):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	target = df.options
	text = cstr(txt).strip()
	if target == "Company":
		# the companies the user's User Permissions allow for this DocType (all of them when the user has none, the
		# rule of every CARD report), and only for a user who may read or select Company, as Desk's link search
		if not (frappe.has_permission("Company", "read") or frappe.has_permission("Company", "select")):
			frappe.throw(_("Not permitted"), frappe.PermissionError)
		names = [c for c in permitted_companies(doctype) if text.lower() in c.lower()]
		return [{"value": c, "label": c} for c in names[:SEARCH_PAGE]]
	# Desk's link search (frappe.desk.search.search_link) needs the read or the select right on the target; with neither
	# the call fails closed. get_list itself handles a user with select only (User Permissions and the target's
	# permission hooks still apply), so no ignore_permissions here, as in Desk.
	if not (frappe.has_permission(target, "read") or frappe.has_permission(target, "select")):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	target_meta = frappe.get_meta(target)
	title = target_meta.title_field if target_meta.title_field and target_meta.title_field != "name" else None
	or_filters = None
	if text:
		or_filters = [["name", "like", _like(text)], *([[title, "like", _like(text)]] if title else [])]
	rows = frappe.get_list(
		target,
		fields=["name", *([title] if title else [])],
		or_filters=or_filters,
		order_by="modified desc",
		limit_page_length=SEARCH_PAGE,
		# as Desk's picker: a User Permission "applicable for" this form's DocType (the child DocType for a table
		# column) limits the list too
		reference_doctype=meta.name if table else doctype,
	)
	return [{"value": r.name, "label": (title and r.get(title)) or r.name} for r in rows]


# ---------- writing ----------
def _payload_dict(data):
	try:
		payload = json.loads(data) if isinstance(data, str) else data
	except ValueError:
		payload = None
	if not isinstance(payload, dict):
		frappe.throw(_("Invalid data"), frappe.ValidationError)
	return payload


def _scalar(value):
	"""A typed value of a form field: text, number or empty. Anything else is refused."""
	if value is None or isinstance(value, bool | int | float):
		return value
	if isinstance(value, str):
		return value.strip() if value.strip() else None
	frappe.throw(_("Invalid data"), frappe.ValidationError)


def _typable(doctype, df):
	return (
		df is not None
		and not cint(df.read_only)
		and not df.hidden
		and df.fieldtype in TYPED
		and cint(df.permlevel) in _levels(doctype, "write")
	)


def _merged_rows(doc, table_df, rows):
	"""The rows a save sends: a stored row keeps every stored value and takes only the typable fields that arrived;
	a new row carries only the typable fields; a name sent twice is refused (it would count twice)."""
	doctype = doc.doctype
	child = frappe.get_meta(table_df.options)
	stored = {r.name: r for r in doc.get(table_df.fieldname) or []}
	merged, seen = [], set()
	for sent in rows:
		name = sent.get("name")
		if name is not None:
			if not isinstance(name, str) or name in seen:
				frappe.throw(_("Invalid data"), frappe.ValidationError)
			seen.add(name)
		values = {k: _scalar(v) for k, v in sent.items() if _typable(doctype, child.get_field(k))}
		row = stored.get(name)
		if row is not None:
			base = row.as_dict()
			base.pop("idx", None)  # the rows renumber in the order sent
			base.update(values)
			merged.append(base)
		else:
			merged.append(values)
	return merged


def _apply(doc, payload):
	"""Set the typed values on the document: only fields the user's roles write; the table only when its level is
	writable too. The document's own validation and permission checks run on the save that follows."""
	doctype = doc.doctype
	meta = frappe.get_meta(doctype)
	values = payload.get("values")
	if values is not None:
		if not isinstance(values, dict):
			frappe.throw(_("Invalid data"), frappe.ValidationError)
		for key, value in values.items():
			if _typable(doctype, meta.get_field(key)):
				doc.set(key, _scalar(value))
	tables = payload.get("tables")
	if tables is not None:
		if not isinstance(tables, dict):
			frappe.throw(_("Invalid data"), frappe.ValidationError)
		for key, rows in tables.items():
			df = meta.get_field(key)
			if not df or df.fieldtype not in table_fields or cint(df.read_only):
				continue
			if cint(df.permlevel) not in _levels(doctype, "write"):
				continue
			if (
				not isinstance(rows, list)
				or len(rows) > MAX_ROWS
				or any(not isinstance(r, dict) for r in rows)
			):
				frappe.throw(_("Invalid data"), frappe.ValidationError)
			doc.set(key, _merged_rows(doc, df, rows))


def _check_modified(doc, modified):
	"""The version the user saw is required, and must still be the stored one (``TimestampMismatchError``): a request
	without it could overwrite a newer version unseen."""
	if not modified or cstr(modified) != cstr(doc.modified):
		frappe.throw(
			_("Document has been modified after you have opened it. Please refresh and try again."),
			frappe.TimestampMismatchError,
		)


def _messages():
	out = []
	for entry in frappe.local.message_log or []:
		raw = entry
		if isinstance(entry, str):
			try:
				raw = json.loads(entry)
			except ValueError:
				raw = {"message": entry}
		message = strip_html_tags(cstr((raw or {}).get("message"))).strip()
		if message:
			out.append(message)
	return out


@frappe.whitelist(methods=["POST"])
def save_doc(doctype: str, data: str):
	"""Create a record (create right), or save one (write right on that record, and the write right of every level
	of a field that changes). ``data`` is JSON ``{"name"?, "modified"?, "values": {...}, "tables": {...}}``. A save of
	an existing record needs the ``modified`` the user saw."""
	_require(doctype)
	payload = _payload_dict(data)
	name = payload.get("name")
	if name:
		doc = _load(doctype, name)
		doc.check_permission("write")
		_check_modified(doc, payload.get("modified"))
		if cint(doc.docstatus) != 0:
			# a submitted or cancelled record changes only through its own actions (cancel, amend)
			frappe.throw(_("Only a draft can be edited here."), frappe.ValidationError)
		if not workflow_allows_edit(doc):
			frappe.throw(
				_("Your roles may not edit this record in its current workflow state."),
				frappe.PermissionError,
			)
		_apply(doc, payload)
		doc.save()
	else:
		doc = frappe.new_doc(doctype)
		_apply(doc, payload)
		doc.insert()
	doc.reload()
	return {"name": doc.name, "modified": cstr(doc.modified), "messages": _messages()}


@frappe.whitelist(methods=["POST"])
def delete_doc(doctype: str, name: str):
	"""Desk's Delete (the right is the DocType's: System Manager)."""
	_require(doctype)
	doc = _load(doctype, name)
	doc.check_permission("delete")
	frappe.delete_doc(doctype, name)
	return {"name": name, "deleted": True}
