import { get, post } from './api'
import type { Capped } from './management'
import type { Tone } from './statusTone'

// CARD Mobile maintenance reports (issue #362; card/mobile_maintenance.py). The server decides who may
// see a machine, which status steps a role may take and the next-service hours; the client draws what it
// receives. No money exists on this DocType (DEC-20261128-004).

export const REPORTED = 'Reported'
export const UNDER_REPAIR = 'Under repair'
export const CLOSED = 'Closed'
export type MaintenanceStatus = typeof REPORTED | typeof UNDER_REPAIR | typeof CLOSED
export type MaintenanceType = 'Preventive' | 'Corrective'
export const TYPES: MaintenanceType[] = ['Preventive', 'Corrective']

export type ServiceState =
  | 'ok'
  | 'warning'
  | 'overdue'
  | 'not_configured'
  | 'no_baseline'
  | 'no_data'

export interface NextService {
  state: ServiceState
  reason: string | null
  warning: boolean
  warning_hours: number
  interval_hours: number | null
  baseline_source: 'report' | 'machine' | null
  baseline_date: string | null
  baseline_hours: number | null
  current_hours: number | null
  next_service_hours: number | null
  hours_since_service: number | null
  remaining_hours: number | null
  basis: 'meter' | 'card_hours' | null
  estimated: boolean
}

export interface MaintenanceMachine {
  name: string
  equipment_name: string | null
  status: string | null
  open_reports: number
}

export interface MaintenanceSummary {
  equipment: string
  equipment_name: string | null
  equipment_status: string | null
  next_service: NextService
  counts: Record<MaintenanceStatus | MaintenanceType, number>
  can: { report: boolean; set_under_repair: boolean; close: boolean }
}

export interface MaintenanceRow {
  name: string
  maintenance_type: MaintenanceType
  status: MaintenanceStatus
  machine_stopped: number
  description: string
  reported_on: string
  reported_by_name: string | null
  hours_at_report: number | null
  closed_on: string | null
  hours_at_close: number | null
}

export interface MaintenancePage {
  rows: MaintenanceRow[]
  start: number
  page_length: number
  has_more: boolean
}

export interface MaintenanceDetail extends MaintenanceRow {
  equipment: string
  equipment_name: string | null
  closing_notes: string | null
  repair_started_on: string | null
  repair_started_by_name: string | null
  closed_by_name: string | null
  actions: MaintenanceStatus[]
}

export const PAGE_SIZE = 20

export const listMaintenanceMachines = () =>
  get<Capped<MaintenanceMachine>>('card.mobile_maintenance.list_maintenance_equipment')

export const getMaintenanceSummary = (equipment: string) =>
  get<MaintenanceSummary>('card.mobile_maintenance.get_maintenance_summary', { equipment })

export const listMaintenance = (
  equipment: string,
  filters: { type?: MaintenanceType | ''; start?: number } = {},
) =>
  get<MaintenancePage>('card.mobile_maintenance.list_maintenance', {
    equipment,
    page_length: String(PAGE_SIZE),
    start: String(filters.start ?? 0),
    ...(filters.type ? { maintenance_type: filters.type } : {}),
  })

export const getMaintenance = (name: string) =>
  get<MaintenanceDetail>('card.mobile_maintenance.get_maintenance', { name })

export const reportMaintenance = (input: {
  equipment: string
  maintenance_type: MaintenanceType
  description: string
  machine_stopped: boolean
}) =>
  post<{ name: string; status: MaintenanceStatus; duplicate: boolean }>(
    'card.mobile_maintenance.report_maintenance',
    {
      ...input,
      description: input.description.trim(),
      machine_stopped: input.machine_stopped ? 1 : 0,
    },
  )

export const setMaintenanceStatus = (name: string, status: MaintenanceStatus, notes = '') =>
  post<{ name: string; status: MaintenanceStatus }>(
    'card.mobile_maintenance.set_maintenance_status',
    {
      name,
      status,
      ...(status === CLOSED && notes.trim() ? { closing_notes: notes.trim() } : {}),
    },
  )

// the colour of the next-service card and its badge (one mapping with the status badges)
export function serviceTone(state: ServiceState): Tone {
  if (state === 'ok') return 'ok'
  if (state === 'warning') return 'warn'
  if (state === 'overdue') return 'bad'
  return 'off'
}

// whether the next-service block has a number to show
export const hasServiceNumber = (block: NextService) =>
  ['ok', 'warning', 'overdue'].includes(block.state) && block.remaining_hours !== null

// the status step a button asks for; the button label names the action, not the status
export const STEP_LABELS: Record<string, string> = {
  [UNDER_REPAIR]: 'Set under repair',
  [CLOSED]: 'Close the report',
}

// a description must hold text; the server refuses an empty or too long one as well
export const MAX_DESCRIPTION = 1000
export const descriptionError = (text: string): 'empty' | 'long' | null =>
  !text.trim() ? 'empty' : text.trim().length > MAX_DESCRIPTION ? 'long' : null
