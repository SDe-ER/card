import { afterEach, describe, expect, it, vi } from 'vitest'

import routerSource from '../router.ts?raw'
import pageSource from '../pages/Reports.vue?raw'
import searchSource from '../components/FilterSearch.vue?raw'
import homeSource from '../pages/Home.vue?raw'
import {
  buildFilters,
  canOpen,
  downloadCsv,
  initialValues,
  isSearch,
  messageLines,
  missingRequired,
  PAGE,
  shownCount,
  visibleColumns,
  type ReportInfo,
} from './reports'

const info: ReportInfo = {
  name: 'Unbilled Card Work',
  label: 'Unbilled Card Work',
  ref_doctype: 'Card Monthly Card',
  can_export: true,
  filters: [
    {
      fieldname: 'company',
      label: 'Company',
      fieldtype: 'Company',
      reqd: 1,
      default: null,
      options: null,
    },
    {
      fieldname: 'from_date',
      label: 'From date',
      fieldtype: 'Date',
      reqd: 1,
      default: '2026-01-01',
      options: null,
    },
    {
      fieldname: 'project',
      label: 'Project',
      fieldtype: 'Project',
      reqd: 0,
      default: null,
      options: null,
    },
    {
      fieldname: 'tolerance_pct',
      label: 'Allowed difference %',
      fieldtype: 'Float',
      reqd: 0,
      default: 10,
      options: null,
    },
    { fieldname: 'year', label: 'Year', fieldtype: 'Int', reqd: 0, default: 2026, options: null },
    {
      fieldname: 'include_drafts',
      label: 'Include drafts',
      fieldtype: 'Check',
      reqd: 0,
      default: 0,
      options: null,
    },
    {
      fieldname: 'side',
      label: 'Billing side',
      fieldtype: 'Select',
      reqd: 0,
      default: 'All',
      options: [{ value: 'All', label: 'Both' }],
    },
  ],
}

describe('report filters', () => {
  it('the form starts with the Desk defaults and the company the server names', () => {
    expect(initialValues(info, 'Fake Co')).toEqual({
      company: 'Fake Co',
      from_date: '2026-01-01',
      project: '',
      tolerance_pct: 10,
      year: 2026,
      include_drafts: false,
      side: 'All',
    })
    expect(initialValues(info, null).company).toBe('')
  })

  it('empty values are not sent, a check is 0 or 1 and numbers are numbers', () => {
    const values = {
      ...initialValues(info, 'Fake Co'),
      project: '',
      tolerance_pct: '12.5',
      include_drafts: true,
    }
    expect(buildFilters(info, values)).toEqual({
      company: 'Fake Co',
      from_date: '2026-01-01',
      tolerance_pct: 12.5,
      year: 2026,
      include_drafts: 1,
      side: 'All',
    })
    expect(buildFilters(info, initialValues(info, 'Fake Co')).include_drafts).toBe(0)
  })

  it('the form is not sent before a required field has a value', () => {
    expect(missingRequired(info, initialValues(info, null))?.fieldname).toBe('company')
    expect(missingRequired(info, initialValues(info, 'Fake Co'))).toBeNull()
  })

  it('project and link filters are searched on the server', () => {
    expect(isSearch({ ...info.filters[2] })).toBe(true)
    expect(isSearch({ ...info.filters[0] })).toBe(false)
    expect(isSearch({ ...info.filters[6] })).toBe(false)
  })
})

describe('report rows', () => {
  it('hidden columns are not drawn', () => {
    const columns = [
      { fieldname: 'card', label: 'Card' },
      { fieldname: 'party_type', label: 'Party type', hidden: 1 },
    ]
    expect(visibleColumns(columns).map((c) => c.fieldname)).toEqual(['card'])
  })

  it('the screen shows a page at a time of the rows the server sent', () => {
    expect(shownCount(1, 300)).toBe(PAGE)
    expect(shownCount(2, 70)).toBe(70)
    expect(shownCount(1, 3)).toBe(3)
  })

  it('a report message shows as plain lines, never as markup', () => {
    expect(messageLines('One.<br>Two.<br/>Three <b>bold</b><script>x</script>')).toEqual([
      'One.',
      'Two.',
      'Three boldx',
    ])
    expect(messageLines(null)).toEqual([])
  })

  it('the menu entry follows the server flag', () => {
    expect(canOpen(true)).toBe(true)
    expect(canOpen(false)).toBe(false)
    expect(canOpen(undefined)).toBe(false)
  })
})

describe('wiring', () => {
  it('the route is wide and admitted by the server flag only', () => {
    expect(routerSource).toContain('meta: { reports: true, wide: true }')
    expect(routerSource).toContain('to.meta.reports && canOpenReports(ctx?.reports)')
    expect(homeSource).toContain('v-if="canOpenReports(ctx?.reports)"')
  })

  it('the page is read only: it runs a report and exports a CSV, nothing else', () => {
    expect(pageSource).toContain('getReport')
    expect(pageSource).toContain('downloadCsv')
    expect(pageSource).not.toMatch(/insertResource|updateResource|post\(/)
  })

  it('the CSV button shows only where the server says the Desk export is allowed', () => {
    expect(pageSource).toContain('v-if="info?.can_export"')
  })

  it('a phone gets rows, a wide screen a table, and a note says how many rows are shown', () => {
    expect(pageSource).toContain('data-testid="rows"')
    expect(pageSource).toContain('data-testid="rows-table"')
    expect(pageSource).toContain('lg:hidden')
    expect(pageSource).toContain("'Showing {0} of {1} rows'")
  })

  it('rows beyond the first block come from the server, and the total row says it is the total of all rows', () => {
    expect(pageSource).toContain('getReport(current.report, shown.value, current.rows.length)')
    expect(pageSource).toContain("'Total of all {0} rows'")
    expect(pageSource).not.toContain('tfoot')
    expect(pageSource).not.toContain('result.capped')
  })

  it('a failed "Show more" shows in its own error line, never in the CSV one', () => {
    const body = pageSource.slice(
      pageSource.indexOf('async function showMore'),
      pageSource.indexOf('async function csv'),
    )
    expect(body).toContain('moreError.value = errorText(e)')
    expect(body).not.toContain('csvError')
    expect(pageSource).toContain('data-testid="more-error"')
  })

  it('"Load more" of a search pages the text of the list on screen, not the picked label', () => {
    expect(searchSource).toContain('fetchPage(query, options.length)')
    expect(searchSource).toMatch(/if \(!start\) query = next/)
    expect(searchSource).not.toContain('fetchPage(text, options.length)')
  })

  it('a change of report or company drops the answer still on its way', () => {
    expect(pageSource).toMatch(/function drop\(\) \{[^}]*ask\+\+[^}]*loading\.value = false/)
  })

  it('the CSV is of the filters the screen shows and a failure never replaces the report', () => {
    expect(pageSource).toContain('downloadCsv(result.value.report, shown.value)')
    expect(pageSource).toMatch(/async function csv\(\)[\s\S]*?csvError\.value = errorText\(e\)/)
  })

  it('focusing a search field never clears a picked value', () => {
    expect(searchSource).toContain('@focus="opened"')
    expect(searchSource).not.toMatch(/function opened\(\)[^}]*value\.value = ''/)
  })
})

describe('the CSV', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('is asked from the Card endpoint, never from the Desk export function directly', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: false, status: 403, json: async () => ({}) })
    vi.stubGlobal('fetch', fetchMock)
    vi.stubGlobal('window', { csrf_token: 'token' })
    await expect(downloadCsv('Unbilled Card Work', { company: 'Fake Co' })).rejects.toBeTruthy()
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/method/card.mobile_reports.export_report')
    expect(init.method).toBe('POST')
    expect(String(init.body)).toBe(
      new URLSearchParams({
        report: 'Unbilled Card Work',
        filters: JSON.stringify({ company: 'Fake Co' }),
      }).toString(),
    )
    expect(pageSource).not.toContain('query_report')
  })
})
