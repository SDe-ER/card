import { afterEach, describe, expect, it, vi } from 'vitest'
import { createSSRApp, h } from 'vue'
import { renderToString } from 'vue/server-renderer'

import NextServiceCard from '../components/NextServiceCard.vue'
import routerSource from '../router.ts?raw'
import sourceOfData from './maintenance.ts?raw'
import machinesSource from '../pages/MaintenanceMachines.vue?raw'
import equipmentSource from '../pages/EquipmentMaintenance.vue?raw'
import formSource from '../pages/MaintenanceReportNew.vue?raw'
import viewSource from '../pages/MaintenanceView.vue?raw'
import { __ } from '../i18n'
import { themeOf, toneOf } from './statusTone'
import {
  CLOSED,
  descriptionError,
  hasServiceNumber,
  listMaintenance,
  MAX_DESCRIPTION,
  reportMaintenance,
  serviceTone,
  setMaintenanceStatus,
  STEP_LABELS,
  UNDER_REPAIR,
  type NextService,
} from './maintenance'

// Issue #362: the maintenance data layer and the next-service card. The server decides (card/maintenance_hours.py,
// card/mobile_maintenance.py); the client draws and sends the few inputs.

const block = (extra: Partial<NextService>): NextService => ({
  state: 'ok',
  reason: null,
  warning: false,
  warning_hours: 50,
  interval_hours: 300,
  baseline_source: 'machine',
  baseline_date: '2026-01-01',
  baseline_hours: 1000,
  current_hours: 1100,
  next_service_hours: 1300,
  hours_since_service: 100,
  remaining_hours: 200,
  basis: 'meter',
  estimated: false,
  ...extra,
})

async function render(next: NextService) {
  const app = createSSRApp({ render: () => h(NextServiceCard, { block: next }) })
  app.config.globalProperties.__ = __
  return renderToString(app)
}

afterEach(() => vi.unstubAllGlobals())

function stubFetch() {
  const calls: { url: string; init?: RequestInit }[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, init })
      return new Response(JSON.stringify({ message: { ok: true } }), { status: 200 })
    }),
  )
  vi.stubGlobal('window', { csrf_token: 'tok' })
  return calls
}

describe('maintenance status tones', () => {
  it('maps the three statuses to one tone each', () => {
    expect(toneOf('Reported')).toBe('warn')
    expect(toneOf('Under repair')).toBe('info')
    expect(toneOf('Closed')).toBe('ok')
    expect(themeOf('Closed')).toBe('green')
  })

  it('colours the next-service states', () => {
    expect(serviceTone('ok')).toBe('ok')
    expect(serviceTone('warning')).toBe('warn')
    expect(serviceTone('overdue')).toBe('bad')
    for (const state of ['not_configured', 'no_baseline', 'no_data'] as const)
      expect(serviceTone(state)).toBe('off')
  })
})

describe('next-service card', () => {
  it('shows the remaining hours, the due meter and the interval', async () => {
    const html = await render(block({}))
    expect(html).toContain('200 h left to the next service')
    expect(html).toContain('Due at 1300 h')
    expect(html).toContain('Every 300 h')
    expect(html).not.toContain('Estimated')
  })

  it('marks an estimate and a card-hours count', async () => {
    expect(await render(block({ estimated: true }))).toContain('Estimated from the card hours')
    const counted = await render(block({ basis: 'card_hours', next_service_hours: null }))
    expect(counted).toContain('Counted from the card hours')
    expect(counted).not.toContain('Due at')
  })

  it('shows the warning window and the overdue state', async () => {
    const warning = await render(block({ state: 'warning', warning: true, remaining_hours: 50 }))
    expect(warning).toContain('50 h left')
    expect(warning).toContain('border-status-warn-line')
    const overdue = await render(
      block({ state: 'overdue', warning: true, remaining_hours: -12.5 }),
    )
    expect(overdue).toContain('Service overdue by 12.5 h')
    expect(overdue).toContain('border-status-bad-line')
  })

  it('says why there is no number', async () => {
    for (const [state, text] of [
      ['not_configured', 'No service interval is set'],
      ['no_baseline', 'last service of this machine is not recorded'],
      ['no_data', 'not enough meter readings'],
    ] as const) {
      const html = await render(block({ state, remaining_hours: null }))
      expect(html).toContain(text)
      expect(html).not.toContain('left to the next service')
      expect(hasServiceNumber(block({ state, remaining_hours: null }))).toBe(false)
    }
  })
})

describe('next-service reasons', () => {
  it.each([
    ['meter_reset', 'The meter was reset after the last service'],
    ['meter_below_baseline', 'latest meter reading is below the meter at the last service'],
    ['no_reading', 'No meter reading is recorded'],
  ])('%s is named', async (reason, text) => {
    const html = await render(block({ state: 'no_data', reason, remaining_hours: null }))
    expect(html).toContain(text)
    expect(html).not.toContain('not enough meter readings')
  })

  it('keeps the general message for a state without a reason', async () => {
    const html = await render(block({ state: 'no_data', reason: null, remaining_hours: null }))
    expect(html).toContain('not enough meter readings')
  })
})

describe('requests', () => {
  it('lists a page with the type filter', async () => {
    const calls = stubFetch()
    await listMaintenance('CEQ-1', { type: 'Preventive', start: 20 })
    const url = new URL(calls[0].url, 'http://x')
    expect(url.pathname).toBe('/api/method/card.mobile_maintenance.list_maintenance')
    const param = (key: string) => url.searchParams.get(key)
    expect(['equipment', 'page_length', 'start', 'maintenance_type'].map(param)).toEqual([
      'CEQ-1',
      '20',
      '20',
      'Preventive',
    ])
    expect(calls[0].init?.method).toBeUndefined() // a read is a GET
  })

  it('reports with POST, a trimmed text and 0 or 1 for the stopped switch', async () => {
    const calls = stubFetch()
    await reportMaintenance({
      equipment: 'CEQ-1',
      maintenance_type: 'Corrective',
      description: '  leak  ',
      machine_stopped: true,
    })
    expect(calls[0].init?.method).toBe('POST')
    expect(JSON.parse(String(calls[0].init?.body))).toEqual({
      equipment: 'CEQ-1',
      maintenance_type: 'Corrective',
      description: 'leak',
      machine_stopped: 1,
    })
  })

  it('sends closing notes only when closing', async () => {
    const calls = stubFetch()
    await setMaintenanceStatus('CMR-1', UNDER_REPAIR, 'ignored')
    await setMaintenanceStatus('CMR-1', CLOSED, ' Done ')
    expect(JSON.parse(String(calls[0].init?.body))).toEqual({
      name: 'CMR-1',
      status: UNDER_REPAIR,
    })
    expect(JSON.parse(String(calls[1].init?.body))).toEqual({
      name: 'CMR-1',
      status: CLOSED,
      closing_notes: 'Done',
    })
  })
})

describe('the report form input', () => {
  it('needs text and caps its length', () => {
    expect(descriptionError('   ')).toBe('empty')
    expect(descriptionError('x'.repeat(MAX_DESCRIPTION + 1))).toBe('long')
    expect(descriptionError('x'.repeat(MAX_DESCRIPTION))).toBeNull()
  })
})

describe('the maintenance screens', () => {
  it('has a label for each status step a button can ask for', () => {
    expect(Object.keys(STEP_LABELS).sort()).toEqual([CLOSED, UNDER_REPAIR].sort())
  })

  it('routes the four screens for a reviewer without an Employee record too', () => {
    for (const name of [
      'MaintenanceMachines',
      'EquipmentMaintenance',
      'MaintenanceReportNew',
      'MaintenanceView',
    ])
      expect(routerSource).toMatch(
        new RegExp(`name: '${name}',\\s+meta: \\{ reviewerOk: true \\}`),
      )
  })

  it('shows no money and offers no write other than the two endpoints', () => {
    for (const source of [sourceOfData, machinesSource, equipmentSource, formSource, viewSource]) {
      expect(source).not.toMatch(/revenue|net_amount|formatMoney|data-testid="(money|amount)"/i)
      expect(source).not.toMatch(/Asset Repair|Asset Maintenance/)
    }
    expect(sourceOfData.match(/'card\.mobile_maintenance\.[a-z_]+'/g)?.sort()).toEqual([
      "'card.mobile_maintenance.get_maintenance'",
      "'card.mobile_maintenance.get_maintenance_summary'",
      "'card.mobile_maintenance.list_maintenance'",
      "'card.mobile_maintenance.list_maintenance_equipment'",
      "'card.mobile_maintenance.report_maintenance'",
      "'card.mobile_maintenance.set_maintenance_status'",
    ])
  })
})
