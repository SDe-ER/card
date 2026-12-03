import { describe, expect, it } from 'vitest'

import listSource from '../pages/PeriodRuns.vue?raw'
import viewSource from '../pages/PeriodRunView.vue?raw'
import cardsSource from '../pages/MonthlyCards.vue?raw'
import routerSource from '../router.ts?raw'
import { lastMonth, MONTHS, runState } from './periodRuns'

// Issue #367 (FR-210): the period close on the phone. The server decides every rule; these tests pin what the
// screens draw and which server methods they call.
describe('period run helpers', () => {
  it('the badge follows the docstatus and the approval state', () => {
    expect(runState({ docstatus: 0, approval_status: 'Pending' })).toBe('Draft')
    expect(runState({ docstatus: 1, approval_status: 'Pending' })).toBe('Pending')
    expect(runState({ docstatus: 1, approval_status: 'Approved' })).toBe('Approved')
    expect(runState({ docstatus: 1, approval_status: 'Returned for correction' })).toBe('Returned')
    expect(runState({ docstatus: 2, approval_status: 'Approved' })).toBe('Cancelled')
  })

  it('the prepare form starts with last month, across a year end', () => {
    expect(lastMonth(new Date(2026, 11, 3))).toEqual({ year: 2026, month: '11' })
    expect(lastMonth(new Date(2027, 0, 5))).toEqual({ year: 2026, month: '12' })
    expect(MONTHS).toHaveLength(12)
  })
})

describe('period run screens', () => {
  it('every action calls the server method of its Desk button, never a rule of its own', () => {
    expect(viewSource).toContain('submitRun(runName, stamp())')
    expect(viewSource).toContain('approveRun(runName, stamp())')
    expect(viewSource).toContain('returnRun(runName, reason, stamp())')
    expect(viewSource).toContain('cancelRun(runName, stamp())')
    expect(viewSource).not.toContain('month_ended')
  })

  it('each button is drawn only when the server offers the action', () => {
    for (const flag of ['rebuild', 'submit', 'approve', 'return', 'cancel', 'amend', 'delete'])
      expect(viewSource).toContain(`v-if="actions?.${flag}"`)
    expect(viewSource).toContain('actions.eligibility.message')
  })

  it('the totals follow the server flag, in the list and in the run', () => {
    expect(listSource).toContain('const showMoney = computed(() => !!access.value?.view_money)')
    expect(viewSource).toContain('const showMoney = computed(() => !!access.value?.view_money)')
    expect(viewSource).toContain('v-if="showMoney && doc?.supplier_total !== undefined"')
  })

  it('the prepare form exists only for a role that may prepare', () => {
    expect(listSource).toContain('v-if="access?.prepare"')
  })

  it('the entry point and the routes follow the server flag', () => {
    expect(cardsSource).toContain('v-if="periodRuns"')
    expect(routerSource).toContain('meta: { periodRuns: true, wide: true }')
    expect(routerSource).toContain('to.meta.periodRuns && ctx?.period_runs')
  })
})
