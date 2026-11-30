import { get, post } from './api'

// CARD Mobile per-equipment diesel screen (issue #361; card/mobile_diesel.py). The server decides what a
// role sees: only a Card Manager or System Manager gets the standard rate, the deviation and the warning
// (`standard_lph` and the keys after it are absent for every other role), and only they record a fill
// (a draft). No money field is read or sent here (DEC-20261128-004).

export const WINDOWS = [7, 30, 90] as const
export const DEFAULT_WINDOW = 30

export type DieselState = 'ok' | 'warning' | 'no_standard' | 'not_enough_data' | 'measured'

export interface DieselFigures {
  equipment: string
  equipment_name: string | null
  tank_capacity: number
  days: number
  start: string
  end: string
  // the server date and the limit of one fill: the form takes both from here
  today: string
  max_litres: number
  measured_litres: number
  hours: number
  actual_lph: number | null
  hours_basis: string
  state: DieselState
  can_register: boolean
  // managers only
  standard_lph?: number | null
  standard_source?: string | null
  deviation_pct?: number | null
  threshold_pct?: number | null
}

export interface FillRow {
  name: string
  date: string
  litres: number
  docstatus: number
  project: string | null
}

export interface FillPage {
  rows: FillRow[]
  has_more: boolean
}

export const getEquipmentDiesel = (equipment: string, days: number) =>
  get<DieselFigures>('card.mobile_diesel.get_equipment_diesel', {
    equipment,
    days: String(days),
  })

export const listEquipmentFills = (equipment: string, start = 0, pageLength = 20) =>
  get<FillPage>('card.mobile_diesel.list_equipment_fills', {
    equipment,
    start: String(start),
    page_length: String(pageLength),
  })

export interface RegisterResult {
  name: string
  // `existing`: the same form key was saved before, nothing new was made
  status: 'draft' | 'existing'
  // the project-assignment notices of the save
  warnings: string[]
}

export const registerDieselFill = (
  equipment: string,
  litres: number,
  date: string,
  requestId: string,
) =>
  post<RegisterResult>('card.mobile_diesel.register_diesel_fill', {
    equipment,
    litres,
    date,
    request_id: requestId,
  })

// One key per form opening: a second tap or a retry of the same form returns the draft already made, while a
// new form (even with the same litres) is a new fill. 8 to 64 letters, digits, - and _ (the server checks).
export function newRequestId(): string {
  const random = globalThis.crypto?.randomUUID?.()
  return `form-${random ?? `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 12)}`}`
}

// the standard rate is shown only when the server sent it (a manager)
export const seesStandard = (figures: DieselFigures) => figures.standard_lph !== undefined

// the warning state of the mockup: the server decides it, the client only draws it
export const isWarning = (figures: DieselFigures) => figures.state === 'warning'

// the badge text of the deviation: sign and one decimal, e.g. +14.2 %
export function formatDeviation(pct: number | null | undefined): string {
  if (pct === null || pct === undefined) return ''
  const rounded = Math.round(pct * 10) / 10
  return `${rounded > 0 ? '+' : ''}${rounded} %`
}

// litres and rates with at most one decimal and no trailing zeros
export const formatLitres = (value: number | null | undefined) =>
  value === null || value === undefined ? '' : String(Math.round(value * 10) / 10)

// a draft fill waits for approval in Desk; a submitted one is final
export const fillStatus = (docstatus: number) => (docstatus === 1 ? 'Submitted' : 'Draft')

// the form: litres above zero and within the limit, and a date that is not in the future (``today`` and ``max`` come
// from the server, which checks all three again)
export function validateFill(
  litres: string,
  date: string,
  today: string,
  max: number,
): 'litres' | 'max' | 'date' | null {
  const value = Number(litres)
  if (!litres.trim() || !Number.isFinite(value) || value <= 0) return 'litres'
  if (value > max) return 'max'
  if (!date || date > today) return 'date'
  return null
}
