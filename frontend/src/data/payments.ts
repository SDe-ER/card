import { get } from './api'

// Card Mobile payments view, read only (issue #364, FR-212; card/mobile_payments.py). Two GET endpoints and no
// write path: the server lists only what the user reads in Desk and the Card amount rule allows; this file draws it.

export type PaymentKind = 'supplier' | 'customer' | 'cash'

export interface PaymentAccess {
  kinds: PaymentKind[]
  view_money: boolean
}

export interface PaymentCard {
  name: string
  equipment: string | null
  equipment_name: string | null
  project: string | null
  month: string | null
  year: number | null
}

export interface PaymentRow {
  doctype: 'Payment Entry' | 'Journal Entry'
  name: string
  posting_date: string
  company: string
  party: string | null
  party_name: string | null
  reference_no: string | null
  amount: number
  currency: string | null
  // Payment Entry: the part allocated to documents CARD recognised, and those documents
  allocated?: number
  invoices?: string[]
  // Journal Entry of a cash disbursement
  disbursement?: string
  status?: string
  project?: string | null
  equipment?: string | null
  cards: PaymentCard[]
  cards_total: number
}

export interface PaymentList {
  kind: PaymentKind
  rows: PaymentRow[]
  start: number
  page_length: number
  has_more: boolean
}

export interface PaymentFilters {
  kind: PaymentKind
  equipment?: string
  from_date?: string
  to_date?: string
  txt?: string
  start?: number
  page_length?: number
}

const M = 'card.mobile_payments.'

export const getPaymentAccess = () => get<PaymentAccess>(`${M}get_payments_access`)

export const listPayments = (filters: PaymentFilters) =>
  get<PaymentList>(
    `${M}list_payments`,
    Object.fromEntries(
      Object.entries(filters)
        .filter(([, value]) => value !== undefined && value !== null && value !== '')
        .map(([key, value]) => [key, String(value)]),
    ),
  )

// the equipment a row names: its cards' machines, or the cash row's own machine
export const rowEquipment = (row: PaymentRow): string[] => {
  const names = row.cards.map((c) => c.equipment_name || c.equipment || '').filter(Boolean)
  if (row.equipment && !names.length) names.push(row.equipment)
  return [...new Set(names)]
}
