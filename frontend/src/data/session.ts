import { purgeCaches } from '../cachePurge'
import { ApiError, get, post } from './api'

export { sessionUser } from './cookie'

export interface SessionContext {
  user: string
  full_name: string
  roles: string[]
  employee: { name: string; employee_name: string; company: string } | null
  // a Card User without a portal role: the read-only catalog only (phase 2b, decision A)
  catalog_only: boolean
  // the user's roles read Card Monthly Card in Desk: the monthly cards screens (phase a)
  monthly_cards?: boolean
  // the statements the user may run in Desk (customer, supplier): the Statements screen (issues #365, #369)
  statements?: { customer: boolean; supplier: boolean }
  // the user may run a Card report in Desk: the Reports screen (issue #369)
  reports?: boolean
  card_version: string
}

let context: Promise<SessionContext | null> | null = null

// A refusal (no CARD role, or a session that ended) is an answer and is kept for the page's life.
// A failed request (no network, server error) is not: it rejects and the next navigation asks again.
export function getSessionContext(): Promise<SessionContext | null> {
  if (!context) {
    context = get<SessionContext>('card.mobile.get_session_context').catch((e: unknown) => {
      if (e instanceof ApiError && (e.status === 401 || e.status === 403)) return null
      context = null
      throw e
    })
  }
  return context
}

export async function login(usr: string, pwd: string) {
  const message = await post<string>('login', { usr, pwd })
  // Frappe answers "Logged In" to System Users and "No App" to Website Users; both are signed in.
  // A full load gives the page the new session's CSRF token.
  if (message === 'Logged In' || message === 'No App') window.location.replace('/cdms/')
  // Anything else needs a step this screen does not have (e.g. two-factor verification):
  // Frappe's own login page handles it and comes back here.
  else window.location.assign('/login?redirect-to=/cdms/')
  return message
}

export async function logout() {
  // the session may already be gone on the server; leave the app either way
  await post('logout').catch(() => null)
  // keep nothing but static build files in Cache Storage for the next user of this browser
  if (typeof caches !== 'undefined')
    await purgeCaches(caches, { scope: `${window.location.origin}/cdms/` }).catch(() => null)
  window.location.replace('/cdms/login')
}
