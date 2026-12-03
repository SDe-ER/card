import { afterEach, describe, expect, it, vi } from 'vitest'

import routerSource from '../router.ts?raw'
import dataSource from './payments.ts?raw'
import pageSource from '../pages/Payments.vue?raw'
import { getPaymentAccess, listPayments, rowEquipment, type PaymentRow } from './payments'

// Issue #364 (FR-212): the payments view is read only. The server decides who sees what
// (card/mobile_payments.py); the client sends GET requests, draws the answer and offers no write.

const row = (extra: Partial<PaymentRow>): PaymentRow => ({
  doctype: 'Payment Entry',
  name: 'ACC-PAY-1',
  posting_date: '2026-09-01',
  company: 'Fake Co',
  party: 'SUP-1',
  party_name: 'Fake supplier',
  reference_no: null,
  amount: 100,
  currency: 'SAR',
  cards: [],
  cards_total: 0,
  ...extra,
})

describe('payments view', () => {
  afterEach(() => vi.restoreAllMocks())

  it('calls only the two GET endpoints and drops empty filters', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ message: { kinds: [], rows: [] } }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )
    vi.stubGlobal('fetch', fetchMock)
    await getPaymentAccess()
    await listPayments({ kind: 'supplier', txt: '', from_date: '2026-09-01', start: 0 })
    const urls = fetchMock.mock.calls.map((c) => String(c[0]))
    expect(urls[0]).toContain('card.mobile_payments.get_payments_access')
    expect(urls[1]).toContain('card.mobile_payments.list_payments')
    expect(urls[1]).toContain('kind=supplier')
    expect(urls[1]).toContain('from_date=2026-09-01')
    expect(urls[1]).not.toContain('txt=')
    for (const call of fetchMock.mock.calls) {
      expect((call[1] as RequestInit | undefined)?.method ?? 'GET').toBe('GET')
    }
    vi.unstubAllGlobals()
  })

  it('names the machines of the cards, or the cash row machine', () => {
    const card = {
      name: 'C1',
      equipment: 'EQ-1',
      equipment_name: 'Fake crusher',
      project: null,
      month: '09',
      year: 2026,
    }
    expect(rowEquipment(row({ cards: [card, { ...card, name: 'C2' }], cards_total: 2 }))).toEqual([
      'Fake crusher',
    ])
    expect(rowEquipment(row({ equipment: 'EQ-9' }))).toEqual(['EQ-9'])
    expect(rowEquipment(row({ equipment: 'EQ-9', equipment_name: 'Fake loader' }))).toEqual([
      'Fake loader',
    ])
  })

  it('has no write path: no POST helper, no action button, the notice is shown', () => {
    expect(dataSource).not.toMatch(/\bpost\b|\bgetResource\b|method:\s*'POST'/)
    expect(pageSource).not.toMatch(/(cancel|approve|insert|save|delete)|@click="(?!choose|load)/i)
    expect(pageSource).toContain('View only; posting and approval are done on Desk.')
    expect(pageSource).toContain('data-testid="view-only-notice"')
  })

  it('opens the route only for a session the server marked with the payments flag', () => {
    expect(routerSource).toContain("name: 'Payments'")
    expect(routerSource).toContain('ctx?.payments')
  })
})
