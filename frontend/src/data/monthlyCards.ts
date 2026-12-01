import { get, post } from './api'

// Card Mobile monthly cards with Desk parity (DEC-20261130-002, phase a; card/mobile_monthly_cards.py).
// The server returns exactly what Desk shows the signed-in user: an amount field is present only for a user whose
// roles read permlevel 1, and every action is checked again on the server. The client draws what it receives.

export type CardMode = 'full' | 'review' | 'operator' | 'none'

export interface CardAccess {
  mode: CardMode
  create: boolean
  write: boolean
  submit: boolean
  cancel: boolean
  amend: boolean
  delete: boolean
  print: boolean
  view_money: boolean
  write_money: boolean
  reopen: boolean
  options: Record<string, string[]>
}

export interface CardListRow {
  name: string
  equipment: string
  equipment_name: string | null
  project: string | null
  company: string
  year: number
  month: string
  shift: string
  docstatus: number
  workflow_state: string | null
  operator_name: string | null
  working_days: number
  total_working_hours: number
  net_amount?: number
  customer_net_amount?: number
}

export interface CardList {
  rows: CardListRow[]
  start: number
  page_length: number
  has_more: boolean
}

export interface DayRow {
  name?: string
  operation_date: string
  day_name?: string | null
  day_status: string
  working_hours: number | null
  loads_count?: number | null
  idle_reason?: string | null
  stop_reason?: string | null
  stopped_hours?: number | null
  reason_billable?: number
  responsible_party_type?: string | null
  responsible_party?: string | null
  responsible_party_name?: string | null
  notes?: string | null
}

export interface AdjustmentRow {
  name?: string
  adjustment_date: string
  adjustment_type: string
  description: string
  // present only for a user who reads permlevel 1
  amount?: number | null
  adjustment_type_ref?: string | null
  side?: string | null
  stop_reason?: string | null
  agreement_reference?: string | null
  is_cash_disbursement?: number
  cash_status?: string | null
  cash_account?: string | null
}

export interface CardHeader {
  equipment: string
  equipment_name?: string | null
  project: string | null
  company?: string | null
  month: string
  year: number
  shift: string
  operator: string | null
  operator_name?: string | null
  site_location: string | null
}

// The stored card as Desk's form shows it to this user (fields above the user's read level are absent).
export interface CardDoc extends CardHeader {
  name: string
  modified: string
  owner: string
  docstatus: number
  workflow_state?: string | null
  return_reason?: string | null
  cancel_reason?: string | null
  amended_from?: string | null
  card_direction?: string | null
  working_days?: number
  total_working_hours?: number
  billable_stopped_hours?: number
  approval_tier_name?: string | null
  approved_by?: string | null
  approved_on?: string | null
  self_approved?: number
  purchase_invoice?: string | null
  sales_invoice?: string | null
  rate?: number
  rate_type?: string | null
  amount?: number
  total_additions?: number
  total_deductions?: number
  net_amount?: number
  customer_amount?: number
  customer_net_amount?: number
  days: DayRow[]
  adjustments: AdjustmentRow[]
}

export interface Eligibility {
  eligible: boolean
  earliest_approval_date: string
  message: string
}

export interface WorkflowAction {
  action: string
  next_state: string
}

export interface CardActions {
  edit: boolean
  edit_state: 'draft' | 'open_month' | null
  submit: boolean
  approve_open_month: boolean
  cancel: boolean
  amend: boolean
  delete: boolean
  reopen: boolean
  print: boolean
  eligibility: Eligibility
  workflow: { active: boolean; state: string | null; actions: WorkflowAction[] }
}

export interface StopReason {
  name: string
  reason_name: string
  billable: number
  default_responsible_party_type: string | null
}

export interface CardView {
  doc: CardDoc
  actions: CardActions
  adjustment_types: string[]
  stop_reasons: StopReason[] | null
}

export interface NewCardDefaults {
  projects: string[]
  project: string | null
  days: string[]
  equipment: {
    name: string
    equipment_name: string | null
    company: string
    site_location: string | null
    operator: string | null
    operator_on: string | null
    ownership: string | null
  }
  existing: { name: string; shift: string; project: string | null; docstatus: number }[]
  adjustment_types: string[]
  stop_reasons: StopReason[] | null
}

export interface SaveResult {
  name: string
  modified: string
  docstatus: number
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

const M = 'card.mobile_monthly_cards.'

export const getCardAccess = () => get<CardAccess>(`${M}get_card_access`)
export const listCards = (filters: Record<string, string | number | undefined | null>) =>
  get<CardList>(`${M}list_cards`, query(filters))
export const getCard = (name: string) => get<CardView>(`${M}get_card`, { name })
export const getNewCardDefaults = (
  equipment: string,
  month: string,
  year: number,
  project?: string | null,
) => get<NewCardDefaults>(`${M}get_new_card_defaults`, query({ equipment, month, year, project }))
export const searchOptions = (doctype: 'Card Equipment' | 'Employee', txt: string) =>
  get<Option[]>(`${M}search_options`, query({ doctype, txt }))

export interface SavePayload {
  name?: string
  modified?: string
  header?: Partial<CardHeader>
  days?: DayRow[]
  adjustments?: AdjustmentRow[]
}
export const saveCard = (payload: SavePayload) =>
  post<SaveResult>(`${M}save_card`, { data: JSON.stringify(payload) })
export const submitCard = (name: string, modified: string) =>
  post<SaveResult>(`${M}submit_card`, { name, modified })
export const amendCard = (name: string) => post<SaveResult>(`${M}amend_card`, { name })
export const deleteCard = (name: string) => post<{ name: string }>(`${M}delete_card`, { name })
export const runWorkflowAction = (
  name: string,
  action: string,
  modified: string,
  reason?: string,
) => post<SaveResult>(`${M}run_workflow_action`, { name, action, modified, reason })

// The methods Desk's own buttons call (the same code paths and checks)
export const cancelCard = (name: string, reason: string) =>
  post('card.cancel_reason.cancel_with_reason', {
    doctype: 'Card Monthly Card',
    name,
    reason,
  })
export const approveOpenMonthCard = (name: string) =>
  post('card.open_month.approve_open_month_card', { name })
export const reopenCard = (name: string, reason: string) =>
  post('card.open_month.reopen_card', { name, reason })

export const RETURN_ACTION = 'Return for Correction'

// ---------- pure helpers (no server rule here: the server decides, these only draw and shape) ----------
const pad = (n: number) => String(n).padStart(2, '0')

export const today = () => {
  const d = new Date()
  return { year: d.getFullYear(), month: pad(d.getMonth() + 1) }
}

export const dateOf = (year: number, month: string, day: number) =>
  `${year}-${pad(Number(month))}-${pad(day)}`

// A new day row for a date the server said the machine was on the project
export const newDay = (date: string, workStatus: string): DayRow => ({
  operation_date: date,
  day_status: workStatus,
  working_hours: 0,
})

// The totals the form shows while typing (display only; the server recalculates on save)
export function hoursOf(days: DayRow[], workStatus: string): { hours: number; days: number } {
  let hours = 0
  let worked = 0
  for (const d of days) {
    const h = d.day_status === workStatus ? Number(d.working_hours) || 0 : 0
    hours += h
    if (h > 0) worked += 1
  }
  return { hours: Math.round(hours * 100) / 100, days: worked }
}

// Friday (the weekly day off) of an ISO date, for the row tint
export const isFriday = (date: string) => new Date(`${date}T00:00:00`).getDay() === 5

const DAY_FIELDS: (keyof DayRow)[] = [
  'name',
  'operation_date',
  'day_status',
  'working_hours',
  'loads_count',
  'idle_reason',
  'stop_reason',
  'stopped_hours',
  'responsible_party_type',
  'responsible_party',
  'responsible_party_name',
  'notes',
]
const ADJUSTMENT_FIELDS: (keyof AdjustmentRow)[] = [
  'name',
  'adjustment_date',
  'adjustment_type',
  'description',
  'amount',
  'adjustment_type_ref',
  'side',
  'stop_reason',
  'agreement_reference',
]

const pick = <T extends object>(row: T, fields: (keyof T)[]): Partial<T> => {
  const out: Partial<T> = {}
  for (const f of fields) if (row[f] !== undefined) out[f] = row[f]
  return out
}

// What a save sends: only the typed fields. A cash row (a later phase) is sent by its name only, so the server
// keeps it exactly as stored; an amount is sent only when the user may write one.
export function savePayload(
  doc: { name?: string; modified?: string },
  header: Partial<CardHeader>,
  days: DayRow[],
  adjustments: AdjustmentRow[],
  allowMoney: boolean,
  state: 'draft' | 'open_month',
): SavePayload {
  const rows = adjustments.map((r) =>
    r.is_cash_disbursement
      ? ({ name: r.name } as AdjustmentRow)
      : (pick(r, ADJUSTMENT_FIELDS) as AdjustmentRow),
  )
  if (!allowMoney) for (const r of rows) delete r.amount
  return {
    name: doc.name,
    modified: doc.modified,
    header:
      state === 'open_month'
        ? { site_location: header.site_location }
        : {
            equipment: header.equipment,
            project: header.project,
            month: header.month,
            year: header.year,
            shift: header.shift,
            operator: header.operator,
            site_location: header.site_location,
          },
    days: days.map((d) => pick(d, DAY_FIELDS) as DayRow),
    adjustments: rows,
  }
}

export const isDraft = (doc: { docstatus: number }) => doc.docstatus === 0

// the badge state of a card: Draft, Submitted (approved), Cancelled
export const stateOf = (docstatus: number) =>
  docstatus === 1 ? 'Submitted' : docstatus === 2 ? 'Cancelled' : 'Draft'

export function printUrl(name: string) {
  const params = new URLSearchParams({
    doctype: 'Card Monthly Card',
    name,
    format: 'Card Monthly Card Print',
    no_letterhead: '0',
  })
  return `/api/method/frappe.utils.print_format.download_pdf?${params}`
}

// an amount with at most two decimals and thousands separators of the page language
export const formatAmount = (value: number | null | undefined) =>
  new Intl.NumberFormat(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(
    Number(value) || 0,
  )

// a project or a stop reason name's readable part: "<name> - <abbr>" -> "<name>"
export const readable = (name: string | null | undefined) => {
  if (!name) return ''
  const cut = name.lastIndexOf(' - ')
  return cut > 0 ? name.slice(0, cut) : name
}
