import { describe, expect, it } from 'vitest'
import { fitTone, themeOf, toneOf, TONE_THEME } from './statusTone'
import { logState } from './dailyLog'

describe('status tone', () => {
  it.each([
    ['Draft', 'warn'],
    ['Pending', 'warn'],
    ['Submitted', 'ok'],
    ['Approved', 'ok'],
    ['Rejected', 'bad'],
    ['Returned', 'bad'],
    ['In review', 'info'],
    ['Verified', 'info'],
    ['Cancelled', 'off'],
  ])('%s is %s', (state, tone) => {
    expect(toneOf(state)).toBe(tone)
  })

  it('treats an unknown or empty state as pending', () => {
    expect(toneOf('')).toBe('warn')
    expect(toneOf('Something new')).toBe('warn')
  })

  it('gives each tone its own badge theme', () => {
    expect(new Set(Object.values(TONE_THEME)).size).toBe(5)
    expect(themeOf('Approved')).toBe('green')
    expect(themeOf('Rejected')).toBe('red')
  })

  it('uses the same colour for the same word on a request and on a daily log', () => {
    expect(themeOf(logState({ docstatus: 1, approval_status: 'Approved' }))).toBe(
      themeOf('Approved'),
    )
    expect(themeOf(logState({ docstatus: 0, approval_status: '' }))).toBe(themeOf('Draft'))
    expect(themeOf(logState({ docstatus: 2, approval_status: '' }))).toBe(themeOf('Cancelled'))
  })

  it('maps every item fit to a tone', () => {
    expect(fitTone('confirmed_machine')).toBe('ok')
    expect(fitTone('confirmed_model')).toBe('ok')
    expect(fitTone('not_compatible')).toBe('bad')
    expect(fitTone('pending')).toBe('warn')
    expect(fitTone('unknown')).toBe('off')
    expect(fitTone('other')).toBe('off')
  })
})
