import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  approveReview,
  deskReviewUrl,
  rejectedLines,
  rejectNeedsNote,
  requestsToReview,
  reviewRequest,
} from './needsReview'

// Issue #368: the calls a reviewer makes. The server decides every permission; these tests pin what is
// sent: the decision, the trimmed note and the rejected lines, nothing else, and GET for the list.

describe('review helpers', () => {
  it('rejects the lines the reviewer did not keep', () => {
    const lines = [{ name: 'a' }, { name: 'b' }, { name: 'c' }]
    expect(rejectedLines(lines, new Set(['a', 'c']))).toEqual(['b'])
    expect(rejectedLines(lines, new Set())).toEqual(['a', 'b', 'c'])
    expect(rejectedLines(lines, new Set(['a', 'b', 'c']))).toEqual([])
  })

  it('needs a note to reject', () => {
    expect(rejectNeedsNote('')).toBe(true)
    expect(rejectNeedsNote(' \n ')).toBe(true)
    expect(rejectNeedsNote('Duplicate')).toBe(false)
  })

  it('links the review in Desk', () => {
    expect(deskReviewUrl('ENV-00001')).toBe('/app/equipment-needs-review/ENV-00001')
  })
})

describe('review calls', () => {
  let fetchMock: ReturnType<typeof vi.fn>
  const reply = (body: unknown) => Promise.resolve(new Response(JSON.stringify(body)))
  const call = (i: number) => {
    const [url, init] = fetchMock.mock.calls[i] as [string, RequestInit | undefined]
    return {
      url: decodeURIComponent(url),
      method: init?.method ?? 'GET',
      body: init?.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : null,
    }
  }

  beforeEach(() => {
    fetchMock = vi.fn(() => reply({ message: { rows: [], truncated: false } }))
    vi.stubGlobal('fetch', fetchMock)
    vi.stubGlobal('window', { csrf_token: 'tok', location: { replace: vi.fn(), reload: vi.fn() } })
  })
  afterEach(() => vi.unstubAllGlobals())

  it('reads the list with GET', async () => {
    await requestsToReview()
    expect(call(0)).toMatchObject({
      method: 'GET',
      url: '/api/method/card.mobile_needs_review.list_requests_to_review',
    })
  })

  it('accepts with POST, the trimmed note and the rejected lines', async () => {
    await reviewRequest('ENR-1', 'approve', '  ok  ', ['row-2'])
    expect(call(0)).toMatchObject({
      method: 'POST',
      url: '/api/method/card.mobile_needs_review.review_request',
      body: { request: 'ENR-1', decision: 'approve', note: 'ok', rejected_lines: ['row-2'] },
    })
  })

  it('rejects the whole request with a note and no line list', async () => {
    await reviewRequest('ENR-1', 'reject', 'Duplicate', ['row-2'])
    expect(call(0).body).toEqual({
      request: 'ENR-1',
      decision: 'reject',
      note: 'Duplicate',
      rejected_lines: [],
    })
  })

  it('approves a review with POST, the review name only', async () => {
    await approveReview('ENV-00001')
    expect(call(0)).toMatchObject({
      method: 'POST',
      url: '/api/method/card.mobile_needs_review.approve_needs_review',
      body: { review: 'ENV-00001' },
    })
  })
})
