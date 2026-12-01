import { get, post } from './api'

// Card Mobile equipment transport with Desk parity (DEC-20261130-002, phase c; card/mobile_transport.py). The list,
// the form and the draft go through the generic DocType endpoints (data/docs.ts); this file adds the transitions.
// The server decides what a user may do; every flag below is checked again on its own call. Nothing here posts an
// accounting entry: approving or submitting is the user's own action through the permission checks.

export interface WorkflowAction {
  action: string
  next_state: string
}

export interface FinancialOffer {
  available: boolean
  // the user created, edited or submitted the transport: the server refuses a decision by that person
  author_blocked: boolean
  decisions: string[]
}

export interface TransportActions {
  docstatus: number
  modified: string
  edit: boolean
  submit: boolean
  cancel: boolean
  amend: boolean
  delete: boolean
  print: boolean
  workflow: { active: boolean; state: string | null; actions: WorkflowAction[] }
  financial: FinancialOffer
  financial_status: string | null
  cost_bearer: string | null
  return_reason: string | null
}

export interface TransitionResult {
  name: string
  modified: string
  docstatus: number
  messages: string[]
}

const T = 'card.mobile_transport.'
const DOCTYPE = 'Equipment Transport'

export const RETURN_ACTION = 'Return for Correction'

export const getTransportActions = (name: string) =>
  get<TransportActions>(`${T}get_transport_actions`, { name })
export const submitTransport = (name: string, modified: string) =>
  post<TransitionResult>(`${T}submit_transport`, { name, modified })
export const runTransportAction = (
  name: string,
  action: string,
  modified: string,
  reason?: string,
) =>
  post<TransitionResult>(`${T}run_transport_workflow_action`, { name, action, modified, reason })
export const amendTransport = (name: string) =>
  post<TransitionResult>(`${T}amend_transport`, { name })

// the methods Desk's own buttons call (the same code paths and checks)
export const cancelTransport = (name: string, reason: string) =>
  post('card.cancel_reason.cancel_with_reason', { doctype: DOCTYPE, name, reason })

const D = 'card.card.doctype.equipment_transport.equipment_transport.'
export const billingCustomer = (transport: string, project?: string) =>
  get<{ project?: string; customer?: string }>(
    `${D}billing_customer`,
    project ? { transport, project } : { transport },
  )

export interface DecisionInput {
  decision: string
  note?: string
  customer?: string
  billing_project?: string
  billing_amount?: number
  billing_mode?: string
  billing_reference?: string
  absorption_reason?: string
  recovery_mode?: string
  recovery_amount?: number
  confirmed?: number
}
export const recordFinancialDecision = (transport: string, input: DecisionInput) =>
  post<{ financial_status: string; financial_decision: string }>(`${D}record_financial_decision`, {
    transport,
    ...input,
  })

// the standard print endpoint with the transport print format (Desk's Print)
export function printUrl(name: string) {
  const params = new URLSearchParams({
    doctype: DOCTYPE,
    name,
    format: 'Equipment Transport Print',
    no_letterhead: '0',
  })
  return `/api/method/frappe.utils.print_format.download_pdf?${params}`
}

// the badge state of a transport: Draft, Submitted (approved), Cancelled
export const stateOf = (docstatus: number) =>
  docstatus === 1 ? 'Submitted' : docstatus === 2 ? 'Cancelled' : 'Draft'

// what a decision needs besides the note (the server checks every rule; this only draws the right inputs)
export const needs = (decision: string) => ({
  billing: decision === 'Bill customer',
  absorption: decision === 'Company absorbs',
  recovery: decision === 'Recover from equipment supplier',
})
