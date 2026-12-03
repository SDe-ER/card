import { describe, expect, it } from 'vitest'

import routerSource from '../router.ts?raw'
import partySource from '../components/PartySearch.vue?raw'
import pageSource from '../pages/Statements.vue?raw'
import homeSource from '../pages/Home.vue?raw'
import {
  buildFilters,
  canOpen,
  dataColumns,
  depth,
  formatCell,
  OWNED_TYPE,
  previousMonth,
  SUPPLIER_TYPE,
} from './statements'

const form = {
  kind: 'customer' as const,
  company: 'Fake Co',
  party: 'Fake Customer',
  statementType: SUPPLIER_TYPE,
  fromMonth: '09',
  fromYear: '2026',
  toMonth: '10',
  toYear: '2026',
  fromDate: '',
  toDate: '',
  includeDraft: true,
}

describe('statement filters', () => {
  it('a customer statement sends the report filter names, months and the draft option', () => {
    expect(buildFilters(form)).toEqual({
      company: 'Fake Co',
      customer: 'Fake Customer',
      from_month: '09',
      from_year: 2026,
      to_month: '10',
      to_year: 2026,
      include_draft: 1,
    })
  })

  it('a supplier statement adds its type, the supplier and an optional date range', () => {
    const f = buildFilters({
      ...form,
      kind: 'supplier',
      party: 'Fake Supplier',
      fromDate: '2026-09-01',
      toDate: '2026-09-15',
      includeDraft: false,
    })
    expect(f).toMatchObject({
      statement_type: SUPPLIER_TYPE,
      supplier: 'Fake Supplier',
      from_date: '2026-09-01',
      to_date: '2026-09-15',
      include_draft: 0,
    })
    expect(f).not.toHaveProperty('customer')
  })

  it('owned equipment needs no supplier, and the customer side never sends dates', () => {
    const owned = buildFilters({ ...form, kind: 'supplier', statementType: OWNED_TYPE })
    expect(owned).not.toHaveProperty('supplier')
    expect(
      buildFilters({ ...form, fromDate: '2026-09-01', toDate: '2026-09-02' }),
    ).not.toHaveProperty('from_date')
  })

  it('the default period is the month before today', () => {
    expect(previousMonth(new Date(2026, 0, 15))).toEqual({ month: '12', year: '2025' })
    expect(previousMonth(new Date(2026, 9, 3))).toEqual({ month: '09', year: '2026' })
  })
})

describe('statement values', () => {
  it('an amount keeps every decimal the report returned, with at least two', () => {
    const column = { fieldname: 'net', label: 'Net', fieldtype: 'Currency' }
    expect(formatCell(1234.5, column, 'en')).toBe('1,234.50')
    expect(formatCell(0.123456, column, 'en')).toBe('0.123456')
  })

  it('text, dates and empty values pass through', () => {
    const text = { fieldname: 'first_date', label: 'From', fieldtype: 'Date' }
    expect(formatCell('2026-09-01', text)).toBe('2026-09-01')
    expect(formatCell(null, text)).toBe('')
    expect(formatCell('', text)).toBe('')
  })

  it('the label column and hidden columns are not drawn as data', () => {
    const columns = [
      { fieldname: 'label', label: 'Label' },
      { fieldname: 'net', label: 'Net', fieldtype: 'Currency' },
      { fieldname: 'secret', label: 'Hidden', hidden: 1 },
    ]
    expect(dataColumns(columns).map((c) => c.fieldname)).toEqual(['net'])
    expect(depth({ indent: 2 })).toBe(2)
    expect(depth({})).toBe(0)
  })

  it('the menu entry follows the server flags', () => {
    expect(canOpen({ customer: false, supplier: false })).toBe(false)
    expect(canOpen({ customer: false, supplier: true })).toBe(true)
    expect(canOpen(undefined)).toBe(false)
  })
})

describe('wiring', () => {
  it('the route is wide and admitted by the server flag only', () => {
    expect(routerSource).toContain('meta: { statements: true, wide: true }')
    expect(routerSource).toContain('to.meta.statements && canOpenStatements(ctx?.statements)')
    expect(homeSource).toContain('v-if="canOpenStatements(ctx?.statements)"')
  })

  it('the page is read only: it calls the statement endpoints and no write', () => {
    expect(pageSource).toContain('getStatement')
    expect(pageSource).toContain('downloadPdf')
    expect(pageSource).not.toMatch(/insertResource|updateResource|post\(/)
  })

  it('a phone gets rows and a wide screen a table', () => {
    expect(pageSource).toContain('data-testid="rows"')
    expect(pageSource).toContain('data-testid="rows-table"')
    expect(pageSource).toContain('lg:hidden')
  })

  it('a change of kind or company drops the answer still on its way', () => {
    expect(pageSource).toMatch(/function reset\([^)]*\) \{[^}]*ask\+\+[^}]*loading\.value = false/)
  })

  it('a PDF failure is shown beside the button and never replaces the statement', () => {
    expect(pageSource).toContain('pdfError')
    expect(pageSource).toMatch(/async function pdf\(\)[\s\S]*?pdfError\.value = errorText\(e\)/)
    expect(pageSource).not.toMatch(
      /async function pdf\(\)[\s\S]*?error\.value = errorText[\s\S]*?function reset/,
    )
  })

  it('the company is chosen by the user when the server names none, and a date range needs both dates', () => {
    expect(pageSource).toContain("a.companies.length === 1 ? a.companies[0] : ''")
    expect(pageSource).toContain('!!fromDate.value === !!toDate.value')
  })

  it('focusing the party field never clears the picked party', () => {
    expect(partySource).toContain('@focus="opened"')
    expect(partySource).not.toMatch(/function opened\(\)[^}]*value\.value = ''/)
  })
})
