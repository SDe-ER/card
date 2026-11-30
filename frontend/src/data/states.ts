import { ApiError, NetworkError } from './api'

// One decision for every list page: which state component shows a failed load (card_19).
export type StateKind = 'empty' | 'offline' | 'error' | 'locked'

// Offline only when the request got no answer (NetworkError), or the browser says it has no network. An answer
// of the server, or any other exception (a TypeError from our own code is a bug), is an error.
export function errorKind(e: unknown): StateKind {
  if (e instanceof NetworkError) return 'offline'
  if (e instanceof ApiError) return 'error'
  if (typeof navigator !== 'undefined' && navigator.onLine === false) return 'offline'
  return 'error'
}
