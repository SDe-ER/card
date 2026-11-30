import { get } from './api'
import { formatHours } from './management'

// CARD Mobile "my monthly cards" for an operator (issue #359, DEC-20261129-003 item 2a;
// card/mobile_my_cards.py). Hours only and read only: the server returns a fixed list of hour and
// date fields, no money for any role (DEC-20261128-004), and only the cards that name the signed-in
// operator. Nothing here asks for or draws any money.
export { formatHours }

export interface MyCardRow {
  name: string
  equipment: string
  equipment_name: string | null
  project: string | null
  year: number
  month: string
  from_date: string | null
  to_date: string | null
  shift: string | null
  docstatus: number
  working_days: number
  total_working_hours: number
}

export interface MyCardDay {
  operation_date: string
  day_status: string | null
  working_hours: number
  stopped_hours: number
}

export interface MyCardPage {
  rows: MyCardRow[]
  start: number
  page_length: number
  has_more: boolean
}

export interface MyCard {
  card: MyCardRow
  days: MyCardDay[]
}

export const PAGE_LENGTH = 20

export const listMyCards = (params: { year: number; month?: number; start?: number }) =>
  get<MyCardPage>('card.mobile_my_cards.list_my_cards', {
    year: String(params.year),
    ...(params.month ? { month: String(params.month) } : {}),
    ...(params.start ? { start: String(params.start) } : {}),
    page_length: String(PAGE_LENGTH),
  })

export const getMyCard = (name: string) =>
  get<MyCard>('card.mobile_my_cards.get_my_card', { name })

// a card is a draft until it is submitted; the server never lists a cancelled card
export const cardState = (card: Pick<MyCardRow, 'docstatus'>) =>
  card.docstatus === 1 ? 'Submitted' : 'Draft'

// the month name in the page language ("09" -> "September" / "سبتمبر"); the number when the runtime lacks it
export function monthName(month: string | number, lang = 'en'): string {
  const n = Number(month)
  if (!(n >= 1 && n <= 12)) return String(month)
  try {
    return new Intl.DateTimeFormat(lang, { month: 'long', timeZone: 'UTC' }).format(
      new Date(Date.UTC(2000, n - 1, 1)),
    )
  } catch {
    return String(n)
  }
}

export const pageLang = () =>
  (typeof document !== 'undefined' && document.documentElement.lang) || 'en'

// the years offered by the filter: this year and the two before it
export const yearChoices = (current: number) => [current, current - 1, current - 2]
