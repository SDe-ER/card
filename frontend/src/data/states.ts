import { ApiError } from './api'

// One decision for every list page: which state component shows a failed load (card_19).
export type StateKind = 'empty' | 'offline' | 'error' | 'locked'

// no answer at all (no network, a failed fetch) is "offline"; any answer of the server is an error
export function errorKind(e: unknown): StateKind {
  if (e instanceof ApiError) return 'error'
  if (e instanceof TypeError) return 'offline'
  if (typeof navigator !== 'undefined' && navigator.onLine === false) return 'offline'
  return 'error'
}
