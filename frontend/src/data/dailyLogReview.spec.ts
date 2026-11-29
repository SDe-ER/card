import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  entryEquipment,
  entryProjects,
  logsToReview,
  returnNeedsReason,
  reviewActions,
  reviewLog,
  reviewPayload,
} from './dailyLogReview'
import { SERVER_FIELDS } from './dailyLog'

// Issue #359: the calls a review role makes. The server decides every permission; these tests pin
// what is sent: the approval status (and the reason of a return) with the stamp, nothing else, and
// no money field anywhere.

const LOG = { name: 'CDL-00007', modified: '2026-11-09 10:00:00' }

describe('review payloads', () => {
  it('sends the new status and the stamp, nothing else', () => {
    expect(reviewPayload('approve', LOG)).toEqual({
      approval_status: 'Approved',
      modified: LOG.modified,
    })
    expect(reviewPayload('verify', LOG)).toEqual({
      approval_status: 'Verified by supervisor',
      modified: LOG.modified,
    })
  })

  it('sends the trimmed reason with a return, and no approver or time (the server writes them)', () => {
    const body = reviewPayload('return', LOG, '  Day hours too high \n')
    expect(body).toEqual({
      approval_status: 'Returned for correction',
      return_reason: 'Day hours too high',
      modified: LOG.modified,
    })
    const forbidden = SERVER_FIELDS.filter((f) => f !== 'approval_status' && f !== 'return_reason')
    for (const field of forbidden) expect(Object.keys(body)).not.toContain(field)
  })

  it('needs a reason to return', () => {
    expect(returnNeedsReason('')).toBe(true)
    expect(returnNeedsReason('  \n ')).toBe(true)
    expect(returnNeedsReason('Too high')).toBe(false)
  })
})

describe('review calls', () => {
  let fetchMock: ReturnType<typeof vi.fn>
  const reply = (body: unknown, status = 200) =>
    Promise.resolve(new Response(JSON.stringify(body), { status }))
  const call = (i: number) => {
    const [url, init] = fetchMock.mock.calls[i] as [string, RequestInit | undefined]
    return {
      url: decodeURIComponent(url),
      method: init?.method ?? 'GET',
      body: init?.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : null,
    }
  }

  beforeEach(() => {
    fetchMock = vi.fn(() => reply({ data: {} }))
    vi.stubGlobal('fetch', fetchMock)
    vi.stubGlobal('window', { csrf_token: 'tok', location: { replace: vi.fn(), reload: vi.fn() } })
  })
  afterEach(() => vi.unstubAllGlobals())

  it('saves a review with a PUT to the standard route of the log', async () => {
    await reviewLog(LOG, 'return', 'Too high')
    expect(call(0)).toMatchObject({
      method: 'PUT',
      url: '/api/resource/Card Daily Log/CDL-00007',
      body: {
        approval_status: 'Returned for correction',
        return_reason: 'Too high',
        modified: LOG.modified,
      },
    })
  })

  it('reads the actions the server offers, with GET', async () => {
    fetchMock.mockImplementation(() => reply({ message: { actions: ['approve', 'return'] } }))
    expect(await reviewActions('CDL-00007')).toEqual(['approve', 'return'])
    expect(call(0).method).toBe('GET')
    expect(call(0).url).toBe('/api/method/card.mobile_daily_log.get_review_actions?name=CDL-00007')
  })

  it('reads the entry lists and the review list with GET, and drops empty search terms', async () => {
    fetchMock.mockImplementation(() => reply({ message: { rows: [], truncated: false } }))
    await entryProjects()
    await entryEquipment({ project: 'P1', txt: '' })
    await entryEquipment({ txt: 'loader' })
    await logsToReview()
    expect([0, 1, 2, 3].map((i) => call(i).method)).toEqual(['GET', 'GET', 'GET', 'GET'])
    expect(call(0).url).toBe('/api/method/card.mobile_daily_log.list_entry_projects')
    expect(call(1).url).toBe('/api/method/card.mobile_daily_log.list_entry_equipment?project=P1')
    expect(call(2).url).toBe('/api/method/card.mobile_daily_log.list_entry_equipment?txt=loader')
    expect(call(3).url).toBe('/api/method/card.mobile_daily_log.list_logs_to_review')
  })
})
