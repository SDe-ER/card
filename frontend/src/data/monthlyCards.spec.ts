import { describe, expect, it } from 'vitest'

import adjustmentsSource from '../components/MonthlyCardAdjustments.vue?raw'
import formSource from '../pages/MonthlyCardForm.vue?raw'
import listSource from '../pages/MonthlyCards.vue?raw'
import routerSource from '../router.ts?raw'
import {
  hoursOf,
  isFriday,
  newDay,
  printUrl,
  readable,
  savePayload,
  stateOf,
  type AdjustmentRow,
  type DayRow,
} from './monthlyCards'

const days: DayRow[] = [
  { name: 'd1', operation_date: '2026-09-01', day_status: 'work', working_hours: 8 },
  { name: 'd2', operation_date: '2026-09-02', day_status: 'work', working_hours: 6.5 },
  { name: 'd3', operation_date: '2026-09-03', day_status: 'leave', working_hours: 9 },
]

describe('monthly cards data helpers (phase a)', () => {
  it('totals the hours of the working days only, as the form shows while typing', () => {
    expect(hoursOf(days, 'work')).toEqual({ hours: 14.5, days: 2 })
    expect(hoursOf([], 'work')).toEqual({ hours: 0, days: 0 })
  })

  it('a new day row starts as a working day with no hours', () => {
    expect(newDay('2026-09-04', 'work')).toEqual({
      operation_date: '2026-09-04',
      day_status: 'work',
      working_hours: 0,
    })
  })

  it('Friday is the tinted day', () => {
    expect(isFriday('2026-09-04')).toBe(true)
    expect(isFriday('2026-09-05')).toBe(false)
  })

  it('the state of a card follows its docstatus', () => {
    expect([0, 1, 2].map(stateOf)).toEqual(['Draft', 'Submitted', 'Cancelled'])
  })

  it('the print link is the standard print endpoint with the card print format', () => {
    const url = printUrl('EOMC-2026-09-0001')
    expect(url).toContain('/api/method/frappe.utils.print_format.download_pdf?')
    expect(url).toContain('name=EOMC-2026-09-0001')
    expect(url).toContain('format=Card+Monthly+Card+Print')
  })

  it('a project name loses its company abbreviation', () => {
    expect(readable('Project A - SDC')).toBe('Project A')
    expect(readable('Plain')).toBe('Plain')
    expect(readable(null)).toBe('')
  })
})

describe('what a save sends', () => {
  const header = {
    equipment: 'CEQ-1',
    project: 'P',
    month: '09',
    year: 2026,
    shift: 'day',
    operator: null,
    site_location: 'Yard',
    company: 'Forged Co',
  }
  const rows: AdjustmentRow[] = [
    {
      name: 'a1',
      adjustment_date: '2026-09-02',
      adjustment_type: 'x',
      description: 'fine',
      amount: 50,
    },
    {
      name: 'a2',
      adjustment_date: '2026-09-02',
      adjustment_type: 'x',
      description: 'cash',
      amount: 99,
      is_cash_disbursement: 1,
    },
  ]

  it('a draft sends the typed header fields only, never the company or a total', () => {
    const payload = savePayload({ name: 'N', modified: 'M' }, header, days, rows, true, 'draft')
    expect(Object.keys(payload.header ?? {}).sort()).toEqual(
      ['equipment', 'month', 'operator', 'project', 'shift', 'site_location', 'year'].sort(),
    )
    expect(payload).toMatchObject({ name: 'N', modified: 'M' })
  })

  it('an open-month card sends the location only', () => {
    const payload = savePayload(
      { name: 'N', modified: 'M' },
      header,
      days,
      rows,
      true,
      'open_month',
    )
    expect(payload.header).toEqual({ site_location: 'Yard' })
  })

  it('a cash row is sent by its name only: the server keeps it as stored', () => {
    const payload = savePayload({}, header, days, rows, true, 'draft')
    expect(payload.adjustments?.[1]).toEqual({ name: 'a2' })
  })

  it('an amount is sent only when the user may write one', () => {
    const without = savePayload({}, header, days, rows, false, 'draft')
    expect(without.adjustments?.[0]).not.toHaveProperty('amount')
    const withMoney = savePayload({}, header, days, rows, true, 'draft')
    expect(withMoney.adjustments?.[0]).toHaveProperty('amount', 50)
  })

  it('day rows carry the typed fields and keep their names', () => {
    const payload = savePayload(
      {},
      header,
      [{ ...days[0], reason_billable: 1, day_name: 'x' }],
      [],
      true,
      'draft',
    )
    expect(payload.days?.[0]).toEqual({
      name: 'd1',
      operation_date: '2026-09-01',
      day_status: 'work',
      working_hours: 8,
    })
  })
})

describe('the amounts are drawn only when the server sent them', () => {
  it('the amount of an adjustment is drawn and typed only for a user who may', () => {
    // the field and the read-only figure both sit behind the server's money flag
    expect(adjustmentsSource).toContain('v-if="showMoney"')
    expect(adjustmentsSource).toContain(':disabled="!writeMoney"')
    // a user who cannot write an amount cannot add a row (the amount is required on Desk too)
    expect(adjustmentsSource).toContain('v-if="editable && writeMoney"')
  })

  it('the totals block and the list column follow the same server flag', () => {
    expect(formSource).toContain('v-if="showMoney && doc"')
    expect(formSource).toContain('const showMoney = computed(() => !!access.value?.view_money)')
    expect(listSource).toContain('v-if="showMoney"')
  })
})

describe('routing', () => {
  it('the monthly cards routes are wide, need no Employee and are admitted by the server flag', () => {
    expect(routerSource).toContain('meta: { monthlyCards: true, wide: true }')
    expect(routerSource).toContain('to.meta.monthlyCards && ctx?.monthly_cards')
  })
})
