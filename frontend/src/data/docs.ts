import { get, post } from './api'

// Card Mobile equipment and assignments with Desk parity (DEC-20261130-002, phase b; card/mobile_docs.py). The
// form is the DocType's own meta cut to what the signed-in user's roles may read; a field the user cannot read is
// not described and not returned, so nothing here decides who sees an amount. The client draws what it receives.

export type DocType = 'Card Equipment' | 'Card Equipment Assignment' | 'Equipment Transport'

export interface FieldMeta {
  fieldname: string
  label: string
  fieldtype: string
  reqd: number
  read_only: number
  permlevel: number
  write: boolean
  options?: string | string[]
  // a table: its columns
  columns?: FieldMeta[]
}

export interface Section {
  label: string
  fields: FieldMeta[]
}

export interface DocForm {
  doctype: DocType
  create: boolean
  write: boolean
  delete: boolean
  print: boolean
  read_levels: number[]
  write_levels: number[]
  title_field: string | null
  sections: Section[]
  default_company: string | null
  // what a new record starts with, resolved by the server
  defaults: Record<string, unknown>
  filters: string[]
}

export type RowValues = Record<string, string | number | null | undefined> & { name?: string }
export type DocValues = Record<string, unknown> & {
  name?: string
  modified?: string
  docstatus?: number
}

export interface DocView {
  doc: DocValues
  actions: { edit: boolean; delete: boolean }
}

export interface ListRow {
  name: string
  [field: string]: string | number | null | undefined
}

export interface ListResult {
  rows: ListRow[]
  start: number
  page_length: number
  has_more: boolean
}

export interface SaveResult {
  name: string
  modified: string
  messages: string[]
}

export interface Option {
  value: string
  label: string
}

const query = (params: Record<string, string | number | undefined | null>) =>
  Object.fromEntries(
    Object.entries(params)
      .filter(([, value]) => value !== undefined && value !== null && value !== '')
      .map(([key, value]) => [key, String(value)]),
  )

const M = 'card.mobile_docs.'

export const getDocForm = (doctype: DocType) => get<DocForm>(`${M}get_doc_form`, { doctype })
export const listDocs = (
  doctype: DocType,
  filters: Record<string, string | number | undefined>,
  txt = '',
  start = 0,
  pageLength = 20,
) =>
  get<ListResult>(
    `${M}list_docs`,
    query({
      doctype,
      filters: JSON.stringify(
        Object.fromEntries(Object.entries(filters).filter(([, v]) => v !== undefined && v !== '')),
      ),
      txt,
      start,
      page_length: pageLength,
    }),
  )
export const getDoc = (doctype: DocType, name: string) =>
  get<DocView>(`${M}get_doc`, { doctype, name })
export const searchLink = (doctype: DocType, fieldname: string, txt: string, table?: string) =>
  get<Option[]>(`${M}search_link`, query({ doctype, fieldname, txt, table }))

export interface SavePayload {
  name?: string
  modified?: string
  values: Record<string, unknown>
  tables: Record<string, RowValues[]>
}
export const saveDoc = (doctype: DocType, payload: SavePayload) =>
  post<SaveResult>(`${M}save_doc`, { doctype, data: JSON.stringify(payload) })
export const deleteDoc = (doctype: DocType, name: string) =>
  post<{ name: string }>(`${M}delete_doc`, { doctype, name })

// The Desk unit actions (replace or move a component of a unit): the same methods as the Desk buttons
export const replaceComponent = (
  unit: string,
  component: string,
  newComponent: string,
  date: string,
  reason: string,
) =>
  post('card.card.doctype.card_equipment.card_equipment.replace_component', {
    unit,
    component,
    new_component: newComponent,
    date,
    reason,
  })
export const moveComponent = (
  unit: string,
  component: string,
  targetUnit: string,
  date: string,
  reason: string,
) =>
  post('card.card.doctype.card_equipment.card_equipment.move_component', {
    unit,
    component,
    target_unit: targetUnit,
    date,
    reason,
  })

// ---------- pure helpers (no server rule here: the server decides, these only draw and shape) ----------
export const allFields = (form: DocForm): FieldMeta[] => form.sections.flatMap((s) => s.fields)
export const fieldOf = (form: DocForm, fieldname: string) =>
  allFields(form).find((f) => f.fieldname === fieldname)
export const tablesOf = (form: DocForm) => allFields(form).filter((f) => f.fieldtype === 'Table')

// the values a new record starts with: the DocType defaults and the company when the user may use only one
export function newValues(form: DocForm, presets: Record<string, unknown> = {}): DocValues {
  const out: DocValues = {}
  for (const f of allFields(form)) {
    if (f.fieldtype === 'Table') out[f.fieldname] = []
  }
  Object.assign(out, form.defaults)
  if (form.default_company && fieldOf(form, 'company')) out.company = form.default_company
  return { ...out, ...presets }
}

const isNumeric = (t: string) => ['Int', 'Float', 'Currency', 'Percent'].includes(t)

// What a save sends: the typable fields only (the server drops the rest and checks every level again), numbers
// as numbers and an empty box as empty.
export function savePayload(
  form: DocForm,
  doc: DocValues,
  stored: { name?: string; modified?: string },
): SavePayload {
  const values: Record<string, unknown> = {}
  const tables: Record<string, RowValues[]> = {}
  for (const f of allFields(form)) {
    if (f.fieldtype === 'Table') {
      if (!f.write) continue
      const cols = (f.columns ?? []).filter((c) => c.write).map((c) => c.fieldname)
      tables[f.fieldname] = ((doc[f.fieldname] as RowValues[]) ?? []).map((row) => {
        const out: RowValues = {}
        if (row.name) out.name = row.name
        for (const c of f.columns ?? [])
          if (cols.includes(c.fieldname)) out[c.fieldname] = clean(c, row[c.fieldname])
        return out
      })
    } else if (f.write) {
      values[f.fieldname] = clean(f, doc[f.fieldname])
    }
  }
  return { name: stored.name, modified: stored.modified, values, tables }
}

function clean(f: FieldMeta, value: unknown) {
  if (value === '' || value === undefined) return null
  if (isNumeric(f.fieldtype)) return value === null ? null : Number(value)
  if (f.fieldtype === 'Check') return value ? 1 : 0
  return value as string | number | null
}

// a record that is a copy for editing: nothing typed changes the loaded one
export const copyDoc = (doc: DocValues): DocValues => JSON.parse(JSON.stringify(doc))

// today as the user's own calendar says (not UTC: after midnight in Riyadh UTC is still yesterday)
export function todayLocal(now = new Date()): string {
  const p = (n: number) => String(n).padStart(2, '0')
  return `${now.getFullYear()}-${p(now.getMonth() + 1)}-${p(now.getDate())}`
}

// a Datetime as Frappe stores it ("2026-12-01 10:30:00") and as a datetime-local input shows it ("2026-12-01T10:30")
export const toLocalInput = (value: unknown): string =>
  typeof value === 'string' && value ? value.replace(' ', 'T').slice(0, 16) : ''
export const fromLocalInput = (value: string): string | null =>
  value ? `${value.replace('T', ' ')}${value.length === 16 ? ':00' : ''}` : null

// the days left to an expiry date: negative when it has passed; null when there is no date
export function daysTo(date: unknown, today = new Date()): number | null {
  if (typeof date !== 'string' || !date) return null
  const end = new Date(`${date}T00:00:00`)
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate())
  return Math.round((end.getTime() - start.getTime()) / 86400000)
}

export const EXPIRY_FIELDS = [
  'registration_expiry',
  'inspection_expiry',
  'insurance_expiry',
  'tuv_expiry',
] as const

// the expiry dates that passed or fall within 30 days (what Desk's form alerts on)
export function expiryAlerts(doc: DocValues, form: DocForm, today = new Date()) {
  return EXPIRY_FIELDS.filter((f) => fieldOf(form, f))
    .map((f) => ({ field: f, days: daysTo(doc[f], today) }))
    .filter(
      (a): a is { field: (typeof EXPIRY_FIELDS)[number]; days: number } =>
        a.days !== null && a.days <= 30,
    )
}

// a money-like field: the Currency fields the user may read
export const isMoney = (f: FieldMeta) => f.fieldtype === 'Currency'
