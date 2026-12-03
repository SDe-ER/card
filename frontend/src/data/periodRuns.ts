import { get, post } from './api'

// Card Mobile period close with Desk parity (issue #367, FR-210; card/mobile_period_runs.py). The server returns what
// Desk shows the signed-in user (the totals only to a role that reads permlevel 1) and checks every action again,
// the month-end rule included. The client draws what it receives and shows no rule of its own.

export interface RunAccess {
  prepare: boolean
  submit: boolean
  approve: boolean
  cancel: boolean
  amend: boolean
  delete: boolean
  view_money: boolean
  companies: string[]
}

export interface RunListRow {
  name: string
  company: string
  month: string
  year: number
  version: number
  docstatus: number
  approval_status: string
  source_count: number
  supplier_source_count: number
  customer_source_count: number
  self_approved: number
  built_on: string | null
  supplier_total?: number
  customer_total?: number
  currency?: string
}

export interface RunList {
  rows: RunListRow[]
  start: number
  page_length: number
  has_more: boolean
}

export interface RunSource {
  source_doctype: string
  source_name: string
  equipment?: string | null
  project?: string | null
  supplier?: string | null
  customer?: string | null
  supplier_side: number
  customer_side: number
  supplier_posted: number
  customer_posted: number
  supplier_amount?: number
  customer_amount?: number
}

export interface RunDoc extends Omit<RunListRow, 'built_on'> {
  modified: string
  built_on?: string | null
  self_approval_rule?: string
  submitted_by?: string | null
  approved_by?: string | null
  approved_on?: string | null
  return_reason?: string | null
  returned_by?: string | null
  amended_from?: string | null
  sources_total: number
  sources: RunSource[]
}

export interface RunState {
  current: boolean
  approval_valid: boolean
  added: string[]
  removed: string[]
  changed: string[]
}

export interface RunActions {
  rebuild: boolean
  submit: boolean
  approve: boolean
  return: boolean
  cancel: boolean
  amend: boolean
  delete: boolean
  eligibility: { eligible: boolean; earliest_approval_date: string; message: string }
}

export interface RunView {
  doc: RunDoc
  state: RunState
  actions: RunActions
}

export interface RunResult {
  name: string
  modified: string
  docstatus: number
  approval_status: string
  messages: string[]
}

const query = (params: Record<string, string | number | undefined | null>) =>
  Object.fromEntries(
    Object.entries(params)
      .filter(([, value]) => value !== undefined && value !== null && value !== '')
      .map(([key, value]) => [key, String(value)]),
  )

const M = 'card.mobile_period_runs.'

export const getRunAccess = () => get<RunAccess>(`${M}get_run_access`)
export const listRuns = (filters: Record<string, string | number | undefined | null>) =>
  get<RunList>(`${M}list_runs`, query(filters))
export const getRun = (name: string) => get<RunView>(`${M}get_run`, { name })
export const prepareRun = (company: string, month: string, year: string | number) =>
  post<RunResult>(`${M}prepare_run`, { company, month, year: String(year) })
export const submitRun = (name: string, modified: string) =>
  post<RunResult>(`${M}submit_run`, { name, modified })
export const approveRun = (name: string, modified: string) =>
  post<RunResult>(`${M}approve_run`, { name, modified })
export const returnRun = (name: string, reason: string, modified: string) =>
  post<RunResult>(`${M}return_run`, { name, reason, modified })
export const cancelRun = (name: string, modified: string) =>
  post<RunResult>(`${M}cancel_run`, { name, modified })
export const amendRun = (name: string) => post<RunResult>(`${M}amend_run`, { name })
export const deleteRun = (name: string, modified: string) =>
  post<{ name: string }>(`${M}delete_run`, { name, modified })

export const MONTHS = ['01', '02', '03', '04', '05', '06', '07', '08', '09', '10', '11', '12']

// The badge of a run: a draft, a cancelled run, or the approval state of a submitted run
export function runState(row: Pick<RunListRow, 'docstatus' | 'approval_status'>): string {
  if (row.docstatus === 0) return 'Draft'
  if (row.docstatus === 2) return 'Cancelled'
  if (row.approval_status === 'Approved') return 'Approved'
  if (row.approval_status === 'Returned for correction') return 'Returned'
  return 'Pending'
}

// the company-month the "prepare" form starts with: last month, the newest month that can be closed
export function lastMonth(now = new Date()): { year: number; month: string } {
  const d = new Date(now.getFullYear(), now.getMonth() - 1, 1)
  return { year: d.getFullYear(), month: String(d.getMonth() + 1).padStart(2, '0') }
}
