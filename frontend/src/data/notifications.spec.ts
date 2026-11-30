import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, NetworkError } from './api'
import {
  PAGE_LENGTH,
  badgeText,
  listNotifications,
  markAllRead,
  markRead,
  refreshUnread,
  routeFor,
  unread,
} from './notifications'
import { errorKind } from './states'
import { get, post } from './api'

// Issue #360: the calls of the inbox. The server is replaced by a fake fetch; the tests pin the method
// paths, the GET/POST split and the shell badge rules.

function answer(message: unknown, ok = true) {
  return vi.fn().mockResolvedValue({
    ok,
    status: ok ? 200 : 500,
    json: async () => ({ message }),
  })
}

beforeEach(() => {
  unread.value = 0
  vi.stubGlobal('window', { csrf_token: 'tok' })
})
afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('listNotifications', () => {
  it('asks for the first page without a cursor', async () => {
    const fetch = answer({ rows: [], has_more: false, unread: 0 })
    vi.stubGlobal('fetch', fetch)
    await listNotifications(null, false)
    expect(fetch.mock.calls[0][0]).toBe(
      `/api/method/card.mobile_notifications.list_notifications?page_length=${PAGE_LENGTH}&unread_only=0`,
    )
  })

  it('asks the server for the next page after a cursor with GET', async () => {
    const fetch = answer({ rows: [], has_more: false, unread: 0 })
    vi.stubGlobal('fetch', fetch)
    await listNotifications({ creation: '2026-11-29 09:30:00.123456', name: 'NL-9' }, true)
    const [url, init] = fetch.mock.calls[0]
    expect(url).toBe(
      `/api/method/card.mobile_notifications.list_notifications?page_length=${PAGE_LENGTH}&unread_only=1&after_creation=2026-11-29+09%3A30%3A00.123456&after_name=NL-9`,
    )
    expect(init?.method).toBeUndefined()
  })
})

describe('marking read', () => {
  it('marks one with POST and the CSRF token, and keeps the server count', async () => {
    const fetch = answer({ unread: 2 })
    vi.stubGlobal('fetch', fetch)
    await markRead('NL-1')
    const [url, init] = fetch.mock.calls[0]
    expect(url).toBe('/api/method/card.mobile_notifications.mark_read')
    expect(init.method).toBe('POST')
    expect(init.headers['X-Frappe-CSRF-Token']).toBe('tok')
    expect(JSON.parse(init.body)).toEqual({ name: 'NL-1' })
    expect(unread.value).toBe(2)
  })

  it('marks all with POST and clears the badge', async () => {
    unread.value = 5
    const fetch = answer({ unread: 0 })
    vi.stubGlobal('fetch', fetch)
    await markAllRead()
    expect(fetch.mock.calls[0][1].method).toBe('POST')
    expect(unread.value).toBe(0)
  })
})

describe('the shell badge', () => {
  it('reads the count with GET and asks again only after 30 seconds', async () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-11-29T11:00:00Z'))
    const fetch = answer({ unread: 3 })
    vi.stubGlobal('fetch', fetch)
    await refreshUnread(true)
    await refreshUnread()
    expect(fetch).toHaveBeenCalledTimes(1)
    expect(unread.value).toBe(3)
    vi.setSystemTime(new Date('2026-11-29T11:00:31Z'))
    await refreshUnread()
    expect(fetch).toHaveBeenCalledTimes(2)
    await refreshUnread(true)
    expect(fetch).toHaveBeenCalledTimes(3)
  })

  it('keeps the last count when the server cannot be reached', async () => {
    unread.value = 4
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    await refreshUnread(true)
    expect(unread.value).toBe(4)
  })

  it('shows 99+ above 99', () => {
    expect(badgeText(7)).toBe('7')
    expect(badgeText(99)).toBe('99')
    expect(badgeText(100)).toBe('99+')
  })
})

describe('routeFor', () => {
  it('opens a daily log and nothing else', () => {
    expect(routeFor({ document_type: 'Card Daily Log', document_name: 'CDL-1' })).toEqual({
      name: 'DailyLogView',
      params: { name: 'CDL-1' },
    })
    expect(routeFor({ document_type: 'ToDo', document_name: 'T-1' })).toBeNull()
    expect(routeFor({ document_type: 'Card Daily Log', document_name: null })).toBeNull()
  })
})

describe('errorKind', () => {
  it('tells offline from a server answer and from a bug', () => {
    expect(errorKind(new NetworkError(new TypeError('Failed to fetch')))).toBe('offline')
    expect(errorKind(new ApiError('Not permitted', 403))).toBe('error')
    expect(errorKind(new Error('x'))).toBe('error')
    // a TypeError from our own code is not a network failure
    expect(errorKind(new TypeError("Cannot read properties of undefined (reading 'x')"))).toBe(
      'error',
    )
  })

  it('trusts the browser when it says there is no network', () => {
    vi.stubGlobal('navigator', { onLine: false })
    expect(errorKind(new Error('x'))).toBe('offline')
    vi.stubGlobal('navigator', { onLine: true })
    expect(errorKind(new Error('x'))).toBe('error')
  })

  it('a rejected fetch becomes a NetworkError, a server answer does not', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    await expect(get('card.mobile_notifications.get_unread_count')).rejects.toBeInstanceOf(
      NetworkError,
    )
    await expect(post('card.mobile_notifications.mark_all_read')).rejects.toBeInstanceOf(
      NetworkError,
    )
    vi.stubGlobal('fetch', answer({ x: 1 }, false))
    await expect(get('card.mobile_notifications.get_unread_count')).rejects.toBeInstanceOf(
      ApiError,
    )
  })
})
