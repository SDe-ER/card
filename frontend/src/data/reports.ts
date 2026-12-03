import { ApiError, get, serverMessage } from './api'
import type { StatementColumn, SummaryTile } from './statements'

// CARD Mobile reports (issue #369, FR-213; card/mobile_reports.py). The server decides which reports the user may
// run (the Desk rule), describes the filter form of each, and runs the Desk report. The client sends filters and
// draws the rows it receives. Nothing is calculated here.

const M = 'card.mobile_reports.'

export type FilterType =
  | 'Company'
  | 'Project'
  | 'Link'
  | 'Select'
  | 'Date'
  | 'Int'
  | 'Float'
  | 'Check'

export interface SelectOption {
  value: string
  label: string
}

export interface ReportFilter {
  fieldname: string
  label: string
  fieldtype: FilterType
  reqd: number
  default: string | number | null
  // a Link: the DocType searched; a Select: its options
  options: string | SelectOption[] | null
}

export interface ReportInfo {
  name: string
  label: string
  ref_doctype: string
  can_export: boolean
  filters: ReportFilter[]
}

export interface ReportCatalog {
  reports: ReportInfo[]
  companies: string[]
  company: string | null
}

export type ReportRow = Record<string, unknown>

export interface ReportResult {
  report: string
  label: string
  columns: StatementColumn[]
  rows: ReportRow[]
  // the rows of the whole report, the first row of this page, and whether rows follow it
  total: number
  start: number
  more: boolean
  row_cap: number
  total_row: ReportRow | null
  summary: SummaryTile[]
  message: string | null
}

export interface ValueOption {
  value: string
  label: string
  description?: string
}

// the form values by field name: text for most fields, a flag for a Check
export type FormValues = Record<string, string | number | boolean>

// The menu entry follows the server flag (the user may run at least one report on Desk)
export const canOpen = (flag: boolean | null | undefined) => !!flag

export const getCatalog = () => get<ReportCatalog>(`${M}list_reports`)

export const searchValues = (
  report: string,
  fieldname: string,
  txt: string,
  company: string,
  start = 0,
) =>
  get<{ rows: ValueOption[]; more: boolean }>(`${M}search_filter_values`, {
    report,
    fieldname,
    txt,
    company,
    start: String(start),
  })

export const getReport = (report: string, filters: Record<string, unknown>, start = 0) =>
  get<ReportResult>(`${M}get_report`, {
    report,
    filters: JSON.stringify(filters),
    start: String(start),
  })

// The form values a report starts with: the server's Desk defaults; a company the server names, else the only one
export function initialValues(info: ReportInfo, company: string | null): FormValues {
  const values: FormValues = {}
  for (const f of info.filters) {
    if (f.fieldtype === 'Check') values[f.fieldname] = !!f.default
    else if (f.fieldtype === 'Company') values[f.fieldname] = company ?? ''
    else values[f.fieldname] = f.default ?? ''
  }
  return values
}

// The filters sent to the report: an empty value is left out (as the Desk filter bar does); a Check is 0 or 1; a
// number field is sent as a number.
export function buildFilters(info: ReportInfo, values: FormValues): Record<string, unknown> {
  const out: Record<string, unknown> = {}
  for (const f of info.filters) {
    const v = values[f.fieldname]
    if (f.fieldtype === 'Check') out[f.fieldname] = v ? 1 : 0
    else if (v === '' || v === undefined || v === null) continue
    else if (f.fieldtype === 'Int' || f.fieldtype === 'Float') out[f.fieldname] = Number(v)
    else out[f.fieldname] = v
  }
  return out
}

// The first required field that has no value (the form is not sent before it is filled)
export function missingRequired(info: ReportInfo, values: FormValues): ReportFilter | null {
  return (
    info.filters.find((f) => {
      if (!f.reqd || f.fieldtype === 'Check') return false
      const v = values[f.fieldname]
      return v === '' || v === undefined || v === null
    }) ?? null
  )
}

// The Project and Link filters are searched on the server (narrowed by the company chosen in the form)
export const isSearch = (f: ReportFilter) => f.fieldtype === 'Link' || f.fieldtype === 'Project'

// the columns the screen draws: hidden ones are left out
export const visibleColumns = (columns: StatementColumn[]) => columns.filter((c) => !c.hidden)

// A report message is Desk HTML (line breaks as <br>). It is shown as plain text lines: breaks become lines and every
// other tag is dropped, repeated until nothing is left (Vue escapes the rest).
export function messageLines(message: string | null | undefined): string[] {
  let text = String(message ?? '').replace(/<br\s*\/?>/gi, '\n')
  let previous
  do {
    previous = text
    text = text.replace(/<[^>]*>/g, '')
  } while (text !== previous)
  return text
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)
}

// How many rows the screen shows: a page at a time of the rows the server sent
export const PAGE = 50
export const shownCount = (page: number, sent: number) => Math.min(page * PAGE, sent)

// The CSV: card.mobile_reports.export_report (the checks of the screen, then the Desk export of the report), posted
// with the session's CSRF token; the response is the file.
export async function downloadCsv(report: string, filters: Record<string, unknown>) {
  let res: Response
  try {
    res = await fetch('/api/method/card.mobile_reports.export_report', {
      method: 'POST',
      headers: {
        Accept: 'text/csv',
        'Content-Type': 'application/x-www-form-urlencoded',
        'X-Frappe-CSRF-Token': window.csrf_token || '',
      },
      body: new URLSearchParams({ report, filters: JSON.stringify(filters) }),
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
  link.download = `${report}.csv`
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 10000)
}
