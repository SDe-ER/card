import { describe, expect, it } from 'vitest'

import pageSource from '../pages/EquipmentDiesel.vue?raw'
import dataSource from './diesel.ts?raw'
import fleetSource from '../pages/ManagementFleet.vue?raw'
import homeSource from '../pages/Home.vue?raw'
import routerSource from '../router.ts?raw'
import {
  fillStatus,
  formatDeviation,
  formatLitres,
  isWarning,
  newRequestId,
  seesStandard,
  validateFill,
  type DieselFigures,
} from './diesel'

const figures = (overrides: Partial<DieselFigures> = {}): DieselFigures => ({
  equipment: 'CEQ-0001',
  equipment_name: 'Crusher',
  tank_capacity: 900,
  days: 30,
  start: '2026-11-01',
  end: '2026-11-30',
  today: '2026-11-30',
  max_litres: 5000,
  measured_litres: 960,
  hours: 30,
  actual_lph: 32,
  hours_basis: 'card_hours',
  state: 'measured',
  can_register: false,
  ...overrides,
})

describe('diesel figures by role (issue #361)', () => {
  it('a role without the standard gets no standard and no warning, whatever the state', () => {
    const supervisor = figures()
    expect(seesStandard(supervisor)).toBe(false)
    expect(isWarning(supervisor)).toBe(false)
    expect(seesStandard(figures({ standard_lph: 28 }))).toBe(true)
    // a manager machine with no rate still has the key (null), so the page says "no standard rate"
    expect(seesStandard(figures({ standard_lph: null }))).toBe(true)
  })

  it('the warning state is the one the server sent', () => {
    expect(isWarning(figures({ standard_lph: 28, state: 'warning', deviation_pct: 14.2 }))).toBe(
      true,
    )
    expect(isWarning(figures({ standard_lph: 28, state: 'ok', deviation_pct: 3 }))).toBe(false)
  })
})

describe('diesel formats', () => {
  it('the deviation shows its sign and one decimal', () => {
    expect(formatDeviation(14.2)).toBe('+14.2 %')
    expect(formatDeviation(-3.456)).toBe('-3.5 %')
    expect(formatDeviation(0)).toBe('0 %')
    expect(formatDeviation(null)).toBe('')
  })

  it('litres show at most one decimal', () => {
    expect(formatLitres(32)).toBe('32')
    expect(formatLitres(5.55)).toBe('5.6')
    expect(formatLitres(null)).toBe('')
  })

  it('a draft fill is marked as draft and a submitted one as submitted', () => {
    expect(fillStatus(0)).toBe('Draft')
    expect(fillStatus(1)).toBe('Submitted')
  })
})

describe('the record-a-fill form', () => {
  it('needs litres above zero and within the limit, and a date that is not in the future', () => {
    const today = '2026-11-29'
    expect(validateFill('', today, today, 5000)).toBe('litres')
    expect(validateFill('0', today, today, 5000)).toBe('litres')
    expect(validateFill('-4', today, today, 5000)).toBe('litres')
    expect(validateFill('abc', today, today, 5000)).toBe('litres')
    expect(validateFill('Infinity', today, today, 5000)).toBe('litres')
    expect(validateFill('5001', today, today, 5000)).toBe('max')
    expect(validateFill('5000', today, today, 5000)).toBeNull()
    expect(validateFill('40', '2026-11-30', today, 5000)).toBe('date')
    expect(validateFill('40', '', today, 5000)).toBe('date')
    expect(validateFill('40.5', today, today, 5000)).toBeNull()
    expect(validateFill('40', '2026-11-01', today, 5000)).toBeNull()
  })

  it('makes a new request key for each form, in the shape the server accepts', () => {
    const a = newRequestId()
    const b = newRequestId()
    expect(a).not.toBe(b)
    for (const key of [a, b]) expect(key).toMatch(/^[A-Za-z0-9_-]{8,64}$/)
  })
})

describe('the diesel page', () => {
  it('draws the warning, the standard and the record button only from what the server sent', () => {
    expect(pageSource).toContain('v-if="seesStandard(figures)"')
    expect(pageSource).toContain('v-if="isWarning(figures)"')
    expect(pageSource).toContain('data-testid="deviation-warning"')
    expect(pageSource).toContain('v-if="figures.can_register"')
  })

  it('shows the tank, the fill log with a draft or submitted badge, and the window choice', () => {
    expect(pageSource).toContain('data-testid="tank"')
    expect(pageSource).toContain('data-testid="fills"')
    expect(pageSource).toContain('fillStatus(fill.docstatus)')
    expect(pageSource).toContain('WINDOWS')
  })

  it('is reachable from the fleet list and from the operator machine list', () => {
    expect(routerSource).toContain("name: 'EquipmentDiesel'")
    expect(routerSource).toContain('/equipment/:name/diesel')
    expect(fleetSource).toContain("name: 'EquipmentDiesel'")
    expect(homeSource).toContain("name: 'EquipmentDiesel'")
  })

  it('reloads the figures when the machine or the window changes, and guards every page of the log', () => {
    expect(pageSource).toContain('watch([equipment, days]')
    expect(pageSource).toContain('const current = ++generation')
    expect(pageSource).toContain('@click="loadFills(false)"')
    // "no fills" only after a load that succeeded and was empty
    expect(pageSource).toContain('v-else-if="fillsLoaded && !fills.length"')
    expect(pageSource).toContain('fillsLoaded.value = true')
  })

  it('takes the date limit and the litres limit from the server and sends a key per form', () => {
    expect(pageSource).toContain('figures.value.today')
    expect(pageSource).toContain('figures.value.max_litres')
    expect(pageSource).not.toContain('new Date()')
    expect(pageSource).toContain('requestId.value = newRequestId()')
    expect(dataSource).toContain('request_id: requestId')
  })

  it('saves a draft through the POST endpoint and never sends a price, amount or supplier', () => {
    expect(dataSource).toContain("post<RegisterResult>('card.mobile_diesel.register_diesel_fill'")
    for (const source of [pageSource, dataSource]) {
      expect(source).not.toMatch(/unit_price|net_amount|supplier|formatMoney|invoice/i)
      expect(source).not.toMatch(/data-testid="(money|amount|price)"/i)
    }
  })
})
