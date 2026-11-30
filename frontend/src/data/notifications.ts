import { ref } from 'vue'
import { get, post } from './api'

// Issue #360 (FR-200): the in-app notifications inbox (card/mobile_notifications.py). The server lists,
// counts and marks the signed-in user's own notifications only, and sends no email and no amount
// (DEC-20261128-004). The client only draws what the server returns.

export interface NotificationRow {
  name: string
  subject: string
  description: string
  document_type: string | null
  document_name: string | null
  kind: string | null
  read: number
  creation: string
}

export interface NotificationPage {
  rows: NotificationRow[]
  has_more: boolean
  unread: number
}

export const PAGE_LENGTH = 20
const DAILY_LOG = 'Card Daily Log'

// the unread count of the shell badge, shared by every page
export const unread = ref(0)
// the badge asks the server at most this often on page changes
const FRESH_MS = 30_000
let askedAt = 0

export async function refreshUnread(force = false): Promise<void> {
  if (!force && Date.now() - askedAt < FRESH_MS) return
  askedAt = Date.now()
  try {
    unread.value = (
      await get<{ unread: number }>('card.mobile_notifications.get_unread_count')
    ).unread
  } catch {
    // offline or refused: the badge keeps its last value and the next page change asks again
    askedAt = 0
  }
}

// the next page starts after the last row the client has (creation and name): an offset would repeat or skip
// rows when a notification arrives between two requests
export function listNotifications(
  after: Pick<NotificationRow, 'creation' | 'name'> | null,
  unreadOnly: boolean,
): Promise<NotificationPage> {
  const params: Record<string, string> = {
    page_length: String(PAGE_LENGTH),
    unread_only: unreadOnly ? '1' : '0',
  }
  if (after) {
    params.after_creation = after.creation
    params.after_name = after.name
  }
  return get<NotificationPage>('card.mobile_notifications.list_notifications', params)
}

export async function markRead(name: string): Promise<void> {
  unread.value = (
    await post<{ unread: number }>('card.mobile_notifications.mark_read', { name })
  ).unread
}

export async function markAllRead(): Promise<void> {
  unread.value = (await post<{ unread: number }>('card.mobile_notifications.mark_all_read')).unread
}

// where a notification opens; null = it only informs (the daily log is the one document the phone opens)
export function routeFor(n: Pick<NotificationRow, 'document_type' | 'document_name'>) {
  if (n.document_type === DAILY_LOG && n.document_name)
    return { name: 'DailyLogView', params: { name: n.document_name } }
  return null
}

// the badge text: 99+ keeps it inside its circle
export const badgeText = (count: number) => (count > 99 ? '99+' : String(count))
