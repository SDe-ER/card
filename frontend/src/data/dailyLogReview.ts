import { get, updateResource } from './api'
import {
  APPROVED,
  DOCTYPE,
  RETURNED,
  VERIFIED,
  type DailyLog,
  type DailyLogSummary,
} from './dailyLog'
import { isReviewer, type Capped } from './management'

// Issue #359: a review role registers daily logs for any equipment and approves, verifies or returns
// the logs of every operator. The log is saved through Frappe's standard routes under the user's own
// permissions (card/daily_log.py checks every transition again); the reads below only list what the
// user may pick or act on (card/mobile_daily_log.py). The buttons are a hint, never the authority.

export type ReviewAction = 'verify' | 'approve' | 'return'

export interface EntryProject {
  project: string
  company: string
}

// no company: a daily log takes the company of its project (the equipment's company is not offered)
export interface EntryMachine {
  name: string
  equipment_name: string | null
  current_project: string | null
}

export type ReviewSummary = DailyLogSummary & { company: string }

// the approval fields a review sends; the stamp makes the server refuse a save over a newer version
export function reviewPayload(
  action: ReviewAction,
  log: Pick<DailyLog, 'modified'>,
  reason = '',
): Record<string, unknown> {
  const modified = log.modified
  if (action === 'approve') return { approval_status: APPROVED, modified }
  if (action === 'verify') return { approval_status: VERIFIED, modified }
  return { approval_status: RETURNED, return_reason: reason.trim(), modified }
}

// a return needs a reason (the server refuses an empty one as well)
export const returnNeedsReason = (reason: string) => !reason.trim()

export function reviewLog(
  log: Pick<DailyLog, 'name' | 'modified'>,
  action: ReviewAction,
  reason = '',
) {
  return updateResource<DailyLog>(DOCTYPE, log.name, reviewPayload(action, log, reason))
}

export const reviewActions = (name: string) =>
  get<{ actions: ReviewAction[] }>('card.mobile_daily_log.get_review_actions', { name }).then(
    (answer) => answer.actions,
  )

export const entryProjects = () =>
  get<Capped<EntryProject>>('card.mobile_daily_log.list_entry_projects')

export const entryEquipment = (params: { project?: string; txt?: string }) =>
  get<Capped<EntryMachine>>(
    'card.mobile_daily_log.list_entry_equipment',
    Object.fromEntries(Object.entries(params).filter(([, v]) => v)) as Record<string, string>,
  )

export const logsToReview = () =>
  get<Capped<ReviewSummary>>('card.mobile_daily_log.list_logs_to_review')

// a reviewer registers for any machine; the machine carries its own project and company
export const machineOf = (m: EntryMachine) => ({
  name: m.name,
  equipment_name: m.equipment_name,
  project: m.current_project,
})

export { isReviewer }
