import { get, post } from './api'
import type { Capped } from './management'

// Issue #368: the review side of the operators' equipment requests (card/mobile_needs_review.py). Desk has two
// steps and so has the phone: a supervisor or manager reviews a pending request (accept or reject its lines, with a
// note), then a manager who did not prepare the review approves it. The server decides every permission; the
// `actions` of a row only say which button to draw. No amount anywhere: quantities only.

export type ReviewAction = 'review' | 'approve'

export interface ReviewLine {
  name: string
  kind: 'Part' | 'Tool'
  item_code: string | null
  description: string | null
  qty: number
  uom: string | null
  reason: string | null
  fit_status: string | null
  fit_reason: string | null
  repeat_flag: number
}

export interface ApprovalLine {
  request: string
  description: string | null
  item_code: string | null
  requested_qty: number
  approved_qty: number
  route: string
  warehouse: string | null
}

export interface RequestToReview {
  name: string
  equipment: string
  equipment_name: string | null
  operator: string
  operator_name: string | null
  project: string
  request_date: string
  review_status: string
  notes: string | null
  items: ReviewLine[]
  // the review that holds the request, when one does
  // `shared`: the review also holds other requests, or the request is split over reviews (approved in Desk);
  // `lines`: what the approver confirms (approved quantity and route of each line)
  review: { name: string; approved: boolean; shared: boolean; lines: ApprovalLine[] } | null
  review_submitted: boolean
  actions: ReviewAction[]
}

export interface ReviewResult {
  review: string
  accepted: number
  rejected: number
}

export const requestsToReview = () =>
  get<Capped<RequestToReview>>('card.mobile_needs_review.list_requests_to_review')

// `accepted` holds the line names the reviewer keeps; every other line of the request is rejected (quantity 0)
export const rejectedLines = (lines: Pick<ReviewLine, 'name'>[], accepted: Set<string>) =>
  lines.map((l) => l.name).filter((name) => !accepted.has(name))

// a rejection of the whole request needs the reason (the server refuses an empty one as well)
export const rejectNeedsNote = (note: string) => !note.trim()

export const reviewRequest = (
  request: string,
  decision: 'approve' | 'reject',
  note: string,
  rejected: string[] = [],
) =>
  post<ReviewResult>('card.mobile_needs_review.review_request', {
    request,
    decision,
    note: note.trim(),
    rejected_lines: decision === 'approve' ? rejected : [],
  })

export const approveReview = (review: string) =>
  post<{ review: string; material_requests: string[] }>(
    'card.mobile_needs_review.approve_needs_review',
    { review },
  )

// the review form in Desk, where lines are matched to an Item or a warehouse is chosen
export const deskReviewUrl = (review: string) =>
  `/app/equipment-needs-review/${encodeURIComponent(review)}`
