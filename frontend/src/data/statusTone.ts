// One mapping from a state to a colour tone. Every badge and notice of Card Mobile reads it, so a
// state has the same colour on every screen. The tone colours are the status tokens of tokens.css.
export type Tone = 'ok' | 'warn' | 'bad' | 'off' | 'info'
export type BadgeTheme = 'green' | 'amber' | 'red' | 'gray' | 'blue'

// frappe-ui Badge themes, re-pointed at the status tokens in tokens.css
export const TONE_THEME: Record<Tone, BadgeTheme> = {
  ok: 'green',
  warn: 'amber',
  bad: 'red',
  off: 'gray',
  info: 'blue',
}

// draft, pending: warn (the design groups draft with pending); submitted, approved: ok;
// rejected, returned, not compatible: bad; in review, verified: info; cancelled, unknown: off
const STATE_TONE: Record<string, Tone> = {
  Draft: 'warn',
  Pending: 'warn',
  'Pending review': 'warn',
  Submitted: 'ok',
  Approved: 'ok',
  Verified: 'info',
  'In review': 'info',
  Rejected: 'bad',
  Returned: 'bad',
  Cancelled: 'off',
  // issue #362: a maintenance report (reported waits, under repair is in hand, closed is done)
  Reported: 'warn',
  'Under repair': 'info',
  Closed: 'ok',
}

export function toneOf(state: string): Tone {
  return STATE_TONE[state] ?? 'warn'
}

export function themeOf(state: string): BadgeTheme {
  return TONE_THEME[toneOf(state)]
}

const FIT_TONE: Record<string, Tone> = {
  confirmed_machine: 'ok',
  confirmed_model: 'ok',
  not_compatible: 'bad',
  pending: 'warn',
  unknown: 'off',
}

export function fitTone(fit: string): Tone {
  return FIT_TONE[fit] ?? 'off'
}
