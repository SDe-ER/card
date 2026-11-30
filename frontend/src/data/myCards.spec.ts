import { afterEach, describe, expect, it, vi } from 'vitest'

import homeSource from '../pages/Home.vue?raw'
import cardsSource from '../pages/MyCards.vue?raw'
import viewSource from '../pages/MyCardView.vue?raw'
import routerSource from '../router.ts?raw'
import dataSource from './myCards.ts?raw'
import { cardState, getMyCard, listMyCards, monthName, yearChoices } from './myCards'

// Issue #359 (DEC-20261129-003 item 2a): the operator's own monthly cards, hours only, read only.

afterEach(() => vi.unstubAllGlobals())

function stubFetch(body: unknown) {
  const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ message: body }) })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

describe('my monthly cards calls', () => {
  it('the list is a GET with the year, the optional month and the page', async () => {
    const fetchMock = stubFetch({ rows: [], start: 0, page_length: 20, has_more: false })
    await listMyCards({ year: 2026, month: 9, start: 20 })
    const url = String(fetchMock.mock.calls[0][0])
    expect(url).toContain('/api/method/card.mobile_my_cards.list_my_cards?')
    expect(url).toContain('year=2026')
    expect(url).toContain('month=9')
    expect(url).toContain('start=20')
    expect(url).toContain('page_length=20')
    expect(fetchMock.mock.calls[0][1]?.method).toBeUndefined() // a GET
  })

  it('no month and no start are not sent', async () => {
    const fetchMock = stubFetch({ rows: [], start: 0, page_length: 20, has_more: false })
    await listMyCards({ year: 2026 })
    const url = String(fetchMock.mock.calls[0][0])
    expect(url).not.toContain('month=')
    expect(url).not.toContain('start=')
  })

  it('the detail is a GET of one card name', async () => {
    const fetchMock = stubFetch({ card: {}, days: [] })
    await getMyCard('EOMC-2026-09-0001')
    expect(String(fetchMock.mock.calls[0][0])).toContain(
      '/api/method/card.mobile_my_cards.get_my_card?name=EOMC-2026-09-0001',
    )
  })
})

describe('my monthly cards helpers', () => {
  it('a card is a draft until it is submitted', () => {
    expect(cardState({ docstatus: 0 })).toBe('Draft')
    expect(cardState({ docstatus: 1 })).toBe('Submitted')
  })

  it('the month name follows the language and a bad month stays as it is', () => {
    expect(monthName('09', 'en')).toBe('September')
    expect(monthName(9, 'ar')).not.toBe('September')
    expect(monthName('13')).toBe('13')
  })

  it('the filter offers this year and the two before it', () => {
    expect(yearChoices(2026)).toEqual([2026, 2025, 2024])
  })
})

describe('my monthly cards screens', () => {
  it('no screen or type carries any money (DEC-20261128-004)', () => {
    for (const source of [cardsSource, viewSource, dataSource]) {
      expect(source).not.toMatch(
        /revenue|net_amount|customer_net_amount|formatMoney|\bamount\b|\brate\b|invoice|currency|data-testid="(money|amount)"/i,
      )
      expect(source).not.toMatch(/money\??:|result\??:|cost\??:|price\??:/)
    }
  })

  it('the screens only read: no post, no write call', () => {
    for (const source of [cardsSource, viewSource, dataSource]) {
      expect(source).not.toMatch(/\bpost\(|insertResource|updateResource|method: 'POST'/)
    }
  })

  it('the routes are open to the operator, not reviewer-only, and the home links to them', () => {
    for (const name of ['MyCards', 'MyCardView']) {
      const block = routerSource.slice(routerSource.indexOf(`name: '${name}'`)).split('},')[0]
      expect(block).not.toContain('reviewer')
    }
    expect(homeSource).toContain("name: 'MyCards'")
    expect(homeSource).toContain('data-testid="my-cards-link"')
  })

  it('the list pages, filters by month and says when it is empty', () => {
    expect(cardsSource).toContain('data-testid="more"')
    expect(cardsSource).toContain('has_more')
    expect(cardsSource).toContain('data-testid="months"')
    expect(cardsSource).toContain('data-testid="empty"')
  })

  it('a Show more answer asked before a reload is dropped (generation counter)', () => {
    expect(cardsSource).toContain('generation++')
    expect(cardsSource).toContain('mine !== generation')
  })

  it('the detail shows hours and days and ignores an answer for another card', () => {
    expect(viewSource).toContain('data-testid="total-hours"')
    expect(viewSource).toContain('data-testid="days"')
    expect(viewSource).toContain("ownParam(route, 'MyCardView', 'name')")
  })
})
