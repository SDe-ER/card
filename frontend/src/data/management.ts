import { get } from './api'

// CARD Mobile management view (issue #358; card/mobile_management.py). The server refuses a
// non-reviewer and returns no money to any role (DEC-20261128-004).
export const REVIEW_ROLES = ['Card Supervisor', 'Card Manager', 'System Manager']

export const isReviewer = (roles: string[] | undefined) =>
  !!roles?.some((role) => REVIEW_ROLES.includes(role))

// The route guard: a reviewer route admits a reviewer without an Employee record (the server's
// `_require_reviewer` does not need one); every other route needs the linked Employee.
export const canEnter = (
  ctx: { roles?: string[]; employee: unknown } | null,
  reviewerRoute: boolean,
) => !!ctx && (!!ctx.employee || (reviewerRoute && isReviewer(ctx.roles)))

// working hours with at most two decimals and no trailing zeros
export const formatHours = (hours: number | null | undefined) =>
  String(Math.round((hours || 0) * 100) / 100)

// A list the server cut at its row cap says so (`truncated`).
export interface Capped<T> {
  rows: T[]
  truncated: boolean
}

export interface ManagementContext {
  ownership: string[]
  status: string[]
  cards: boolean
}

export interface FleetRow {
  name: string
  equipment_name: string | null
  ownership: string | null
  status: string | null
  operator_name: string | null
  plate_no: string | null
  current_project: string | null
}

export interface CardRow {
  name: string
  equipment: string
  equipment_name: string | null
  project: string | null
  docstatus: number
  working_days: number
  total_working_hours: number
}

export interface ProjectRow {
  project: string | null
  equipment: number
  cards: number
  hours: number
}

const query = (params: Record<string, string | number | undefined>) =>
  Object.fromEntries(
    Object.entries(params)
      .filter(([, value]) => value !== undefined && value !== '')
      .map(([key, value]) => [key, String(value)]),
  )

export const getManagementContext = () =>
  get<ManagementContext>('card.mobile_management.get_management_context')
export const listAllEquipment = (filters: {
  ownership?: string
  project?: string
  status?: string
}) => get<Capped<FleetRow>>('card.mobile_management.list_all_equipment', query(filters))
export const listMonthlyCards = (year?: number, month?: number) =>
  get<Capped<CardRow>>('card.mobile_management.list_monthly_cards', query({ year, month }))
export const listProjects = (year?: number, month?: number) =>
  get<ProjectRow[]>('card.mobile_management.list_projects', query({ year, month }))

// Runs `load` for the newest request only: an older answer that arrives later is dropped, and a new
// request clears the previous error (a failed load followed by a good one shows no error).
export function latestOnly<A, R>(
  load: (arg: A) => Promise<R>,
  handlers: {
    start: () => void
    ok: (rows: R) => void
    fail: (message: string, e: unknown) => void
  },
) {
  let latest = 0
  return (arg: A) => {
    const id = ++latest
    handlers.start()
    return load(arg).then(
      (rows) => {
        if (id === latest) handlers.ok(rows)
      },
      (e: unknown) => {
        if (id === latest) handlers.fail((e as Error).message, e)
      },
    )
  }
}
