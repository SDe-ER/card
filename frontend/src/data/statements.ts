import { ApiError, get, serverMessage } from './api'

// CARD Mobile statements (issues #365 and #369; card/mobile_statements.py). The server runs the Desk report and
// builds the Desk PDF; the client sends filters and draws the rows it receives. Nothing is calculated here.

export type StatementKind = 'customer' | 'supplier'
export const KINDS: StatementKind[] = ['customer', 'supplier']
const M = 'card.mobile_statements.'

export interface StatementAccess {
  customer: boolean
  supplier: boolean
  companies: string[]
  company: string | null
  include_draft: number
  statement_type: string | null
}

export interface PartyOption {
  value: string
  label: string
}

export interface StatementColumn {
  fieldname: string
  label: string
  fieldtype?: string
  hidden?: number
}

export type StatementRow = Record<string, unknown> & {
  row_id?: string
  parent_row?: string
  indent?: number
  label?: string
  bold?: number
}

export interface SummaryTile {
  label: string
  value: unknown
  datatype?: string
}

export interface Statement {
  kind: StatementKind
  report: string
  columns: StatementColumn[]
  rows: StatementRow[]
  summary: SummaryTile[]
  message: string | null
}

// the report's own filter names
export interface StatementFilters {
  company?: string
  customer?: string
  supplier?: string
  statement_type?: string
  from_month?: string
  from_year?: number
  to_month?: string
  to_year?: number
  from_date?: string
  to_date?: string
  include_draft?: number
}

// The stored Select values of the supplier statement type (the report compares these exact words)
export const SUPPLIER_TYPE = 'مورد'
export const OWNED_TYPE = 'معدات ملك'

// A user who may run neither statement has no menu entry
export const canOpen = (a: { customer: boolean; supplier: boolean } | null | undefined) =>
  !!a && (a.customer || a.supplier)

export const getAccess = () => get<StatementAccess>(`${M}get_statement_access`)

export const searchParties = (kind: StatementKind, txt: string, company: string, start = 0) =>
  get<{ rows: PartyOption[]; more: boolean }>(`${M}search_parties`, {
    kind,
    txt,
    company,
    start: String(start),
  })

export const getStatement = (kind: StatementKind, filters: StatementFilters) =>
  get<Statement>(`${M}get_statement`, { kind, filters: JSON.stringify(filters) })

// The month before today, the default period of the Desk statements
export function previousMonth(now = new Date()): { month: string; year: string } {
  const d = new Date(now.getFullYear(), now.getMonth() - 1, 1)
  return { month: String(d.getMonth() + 1).padStart(2, '0'), year: String(d.getFullYear()) }
}

// The filters the form sends. An empty party is not sent; a date range (supplier only, as in Desk) needs both dates.
export function buildFilters(form: {
  kind: StatementKind
  company: string
  party: string
  statementType: string
  fromMonth: string
  fromYear: string
  toMonth: string
  toYear: string
  fromDate: string
  toDate: string
  includeDraft: boolean
}): StatementFilters {
  const filters: StatementFilters = {
    company: form.company,
    from_month: form.fromMonth,
    from_year: Number(form.fromYear),
    to_month: form.toMonth,
    to_year: Number(form.toYear),
    include_draft: form.includeDraft ? 1 : 0,
  }
  if (form.kind === 'customer') {
    if (form.party) filters.customer = form.party
    return filters
  }
  filters.statement_type = form.statementType
  if (form.statementType === SUPPLIER_TYPE && form.party) filters.supplier = form.party
  if (form.fromDate || form.toDate) {
    filters.from_date = form.fromDate
    filters.to_date = form.toDate
  }
  return filters
}

const NUMERIC = new Set(['Currency', 'Float', 'Int', 'Percent'])
export const isNumeric = (c: StatementColumn) => NUMERIC.has(c.fieldtype ?? '')

// A report value as the screen shows it. Amounts keep every decimal the report returned (at least two).
export function formatCell(value: unknown, column: StatementColumn, locale?: string): string {
  if (value === null || value === undefined || value === '') return ''
  if (isNumeric(column) && typeof value === 'number')
    return new Intl.NumberFormat(locale, {
      minimumFractionDigits: column.fieldtype === 'Int' ? 0 : 2,
      maximumFractionDigits: column.fieldtype === 'Int' ? 0 : 9,
    }).format(value)
  return String(value)
}

// the columns the screen draws: hidden ones and the label column (drawn as the row's title) are left out
export const dataColumns = (columns: StatementColumn[]) =>
  columns.filter((c) => !c.hidden && c.fieldname !== 'label')

// A row title is indented by its depth in the report's tree
export const depth = (row: StatementRow) => Number(row.indent) || 0

// The PDF: the Desk PDF of the report, through the POST endpoint with the session's CSRF token
export async function downloadPdf(kind: StatementKind, filters: StatementFilters) {
  let res: Response
  try {
    res = await fetch(`/api/method/${M}download_statement_pdf`, {
      method: 'POST',
      headers: {
        Accept: 'application/pdf',
        'Content-Type': 'application/json',
        'X-Frappe-CSRF-Token': window.csrf_token || '',
      },
      body: JSON.stringify({ kind, filters: JSON.stringify(filters) }),
    })
  } catch {
    throw new TypeError('Network request failed')
  }
  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as Record<string, unknown> | null
    throw new ApiError(serverMessage(body) || `HTTP ${res.status}`, res.status)
  }
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `${kind}-statement.pdf`
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 10000)
}
