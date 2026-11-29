import { beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, h } from 'vue'
import { byAttr, click, mount, type TestNode } from './renderer'

// Issue #360: the inbox page with its real logic; the server calls and the router are replaced.

const { router } = vi.hoisted(() => ({ router: { push: vi.fn(), back: vi.fn() } }))
vi.mock('vue-router', () => ({
  useRoute: () => ({ path: '/notifications', name: 'Notifications' }),
  useRouter: () => router,
}))
vi.mock('../data/session', () => ({ getSessionContext: vi.fn().mockResolvedValue(null) }))
vi.mock('../data/notifications', async (importOriginal) => {
  const real = await importOriginal<typeof import('../data/notifications')>()
  return {
    ...real,
    listNotifications: vi.fn(),
    markRead: vi.fn(),
    markAllRead: vi.fn(),
    refreshUnread: vi.fn(),
  }
})
import * as data from '../data/notifications'
import { ApiError, NetworkError } from '../data/api'
import { __ } from '../i18n'
import Notifications from '../pages/Notifications.vue'

const m = vi.mocked(data)
const RouterLink = defineComponent({
  props: ['to'],
  setup:
    (_, { slots, attrs }) =>
    () =>
      h('a', attrs, slots.default?.()),
})

const row = (
  n: number,
  read = 0,
  overrides: Partial<data.NotificationRow> = {},
): data.NotificationRow => ({
  name: `NL-${n}`,
  subject: `Daily log CDL-${n} was returned for correction`,
  description: 'PROJ-A · 2026-11-09\nReason: Check the meter',
  document_type: 'Card Daily Log',
  document_name: `CDL-${n}`,
  kind: 'returned',
  read,
  creation: '2026-11-29 09:30:00.123456',
  ...overrides,
})

function open() {
  return mount(Notifications, (app) => {
    app.config.globalProperties.__ = __
    app.component('RouterLink', RouterLink)
  })
}

const testid = (root: TestNode, id: string) => byAttr(root, 'data-testid', id)

beforeEach(() => {
  vi.clearAllMocks()
  data.unread.value = 0
})

describe('Notifications page', () => {
  it('lists the notifications with their text and takes the unread count from the server', async () => {
    m.listNotifications.mockResolvedValue({
      rows: [row(1), row(2, 1)],
      has_more: false,
      unread: 1,
    })
    const { root, text } = await open()
    expect(testid(root, 'notification')).toHaveLength(2)
    expect(testid(root, 'notification').map((n) => n.props['data-read'])).toEqual([0, 1])
    expect(text()).toContain('Daily log CDL-1 was returned for correction')
    expect(text()).toContain('Reason: Check the meter')
    expect(data.unread.value).toBe(1)
    expect(m.listNotifications).toHaveBeenCalledWith(null, false)
  })

  it('opening one marks it read on the server and opens its daily log', async () => {
    m.listNotifications.mockResolvedValue({ rows: [row(1)], has_more: false, unread: 1 })
    m.markRead.mockResolvedValue()
    const { root } = await open()
    await click(testid(root, 'notification')[0])
    expect(m.markRead).toHaveBeenCalledWith('NL-1')
    expect(router.push).toHaveBeenCalledWith({ name: 'DailyLogView', params: { name: 'CDL-1' } })
  })

  it('does not mark a read notification again', async () => {
    m.listNotifications.mockResolvedValue({ rows: [row(1, 1)], has_more: false, unread: 0 })
    const { root } = await open()
    await click(testid(root, 'notification')[0])
    expect(m.markRead).not.toHaveBeenCalled()
  })

  it('marks all read through the server and reloads the unread tab', async () => {
    m.listNotifications.mockResolvedValue({ rows: [row(1)], has_more: false, unread: 1 })
    m.markAllRead.mockResolvedValue()
    data.unread.value = 1
    const { root } = await open()
    await click(byAttr(root, 'data-tab', 'unread')[0])
    expect(m.listNotifications).toHaveBeenLastCalledWith(null, true)
    await click(testid(root, 'mark-all')[0])
    expect(m.markAllRead).toHaveBeenCalledTimes(1)
    expect(m.listNotifications).toHaveBeenCalledTimes(3)
  })

  it('pages on the server with the Load more button', async () => {
    m.listNotifications
      .mockResolvedValueOnce({ rows: [row(1), row(2)], has_more: true, unread: 2 })
      .mockResolvedValueOnce({ rows: [row(3)], has_more: false, unread: 2 })
    const { root } = await open()
    await click(testid(root, 'more')[0])
    expect(m.listNotifications).toHaveBeenLastCalledWith(
      { creation: '2026-11-29 09:30:00.123456', name: 'NL-2' },
      false,
    )
    expect(testid(root, 'notification')).toHaveLength(3)
    expect(testid(root, 'more')).toHaveLength(0)
  })

  it('drops a row the next page repeats', async () => {
    m.listNotifications
      .mockResolvedValueOnce({ rows: [row(1), row(2)], has_more: true, unread: 2 })
      .mockResolvedValueOnce({ rows: [row(2), row(3)], has_more: false, unread: 2 })
    const { root } = await open()
    await click(testid(root, 'more')[0])
    expect(testid(root, 'notification')).toHaveLength(3)
  })

  it('hides Load more while a new filter loads', async () => {
    m.listNotifications.mockResolvedValueOnce({ rows: [row(1)], has_more: true, unread: 1 })
    const { root } = await open()
    expect(testid(root, 'more')).toHaveLength(1)
    let release: (page: data.NotificationPage) => void = () => {}
    m.listNotifications.mockReturnValueOnce(new Promise((resolve) => (release = resolve)))
    await click(byAttr(root, 'data-tab', 'unread')[0])
    expect(testid(root, 'more')).toHaveLength(0)
    release({ rows: [], has_more: false, unread: 0 })
  })

  it('shows the empty state', async () => {
    m.listNotifications.mockResolvedValue({ rows: [], has_more: false, unread: 0 })
    const { root, text } = await open()
    expect(byAttr(root, 'data-state-kind', 'empty')).toHaveLength(1)
    expect(text()).toContain('No notifications yet')
  })

  it('shows the offline state with a retry when the server cannot be reached', async () => {
    m.listNotifications.mockRejectedValueOnce(new NetworkError(new TypeError('Failed to fetch')))
    const { root } = await open()
    expect(byAttr(root, 'data-state-kind', 'offline')).toHaveLength(1)
    m.listNotifications.mockResolvedValue({ rows: [row(1)], has_more: false, unread: 1 })
    await click(testid(root, 'retry')[0])
    expect(testid(root, 'notification')).toHaveLength(1)
    expect(byAttr(root, 'data-state-kind')).toHaveLength(0)
  })

  it('shows a server refusal as an error, not as offline', async () => {
    m.listNotifications.mockRejectedValue(new ApiError('Not permitted', 403, 'PermissionError'))
    const { root, text } = await open()
    expect(byAttr(root, 'data-state-kind', 'error')).toHaveLength(1)
    expect(text()).toContain('Not permitted')
    expect(text()).not.toContain('You are offline')
  })
})
