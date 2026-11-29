import { describe, expect, it } from 'vitest'
import { ownParam } from './routeGuard'

describe('ownParam', () => {
  it('reads the param on the page own route', () => {
    expect(
      ownParam({ name: 'DailyLogView', params: { name: 'LOG-1' } }, 'DailyLogView', 'name'),
    ).toBe('LOG-1')
  })

  it('ignores the route of the next page while the leaving page is still mounted', () => {
    expect(
      ownParam({ name: 'DailyLogEdit', params: { name: 'LOG-2' } }, 'DailyLogView', 'name'),
    ).toBe(undefined)
  })

  it('has no value without the param', () => {
    expect(ownParam({ name: 'DailyLogView', params: {} }, 'DailyLogView', 'name')).toBe(undefined)
  })
})
