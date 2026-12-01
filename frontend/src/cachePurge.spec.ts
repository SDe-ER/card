import { describe, expect, it } from 'vitest'
import { legacyCacheName, purgeCaches, STATIC_PREFIX, type CacheStorageLike } from './cachePurge'

function storage(initial: Record<string, string[]>) {
  const data = new Map(Object.entries(initial).map(([k, v]) => [k, new Set(v)]))
  const api: CacheStorageLike = {
    keys: async () => [...data.keys()],
    delete: async (name) => data.delete(name),
    open: async (name) => ({
      keys: async () => [...data.get(name)!].map((url) => ({ url }) as Request),
      delete: async (r) => data.get(name)!.delete(r.url),
    }),
  }
  return { api, data }
}

const scope = 'https://x.test/cdms/'
const current = 'card-mobile-precache-v2-https://x.test/cdms/'
const js = `https://x.test${STATIC_PREFIX}assets/a.js`
const page = 'https://x.test/cdms/assets/a.js' // the old defect: a page copy under a /cdms/ key
const hrmsPrecache = 'workbox-precache-v2-https://x.test/hrms/'
const hrmsEntry = 'https://x.test/assets/hrms/frontend/a.js'

describe('purgeCaches', () => {
  it('names the old Card precache from the worker scope', () => {
    expect(legacyCacheName(scope)).toBe('workbox-precache-v2-https://x.test/cdms/')
  })

  it('on activation: deletes the old Card cache and other card-mobile caches, cleans the current one', async () => {
    const { api, data } = storage({
      [current]: [js, page, 'https://x.test/cdms/'],
      'card-mobile-precache-v1': [js],
      [legacyCacheName(scope)]: [page],
    })
    await purgeCaches(api, { scope, keep: current })
    expect([...data.keys()]).toEqual([current])
    expect([...data.get(current)!]).toEqual([js])
  })

  it('on activation: leaves the caches of other apps alone', async () => {
    const { api, data } = storage({
      [current]: [js],
      [hrmsPrecache]: [hrmsEntry, 'https://x.test/hrms/'],
      'frappe-hr-shell': ['https://x.test/hrms/index.html'],
    })
    await purgeCaches(api, { scope, keep: current })
    expect([...data.keys()].sort()).toEqual([current, 'frappe-hr-shell', hrmsPrecache])
    expect([...data.get(hrmsPrecache)!]).toEqual([hrmsEntry, 'https://x.test/hrms/'])
    expect([...data.get('frappe-hr-shell')!]).toEqual(['https://x.test/hrms/index.html'])
  })

  it('on logout: cleans only Card caches (non-static entries) and leaves other apps alone', async () => {
    const { api, data } = storage({
      [current]: [js, page],
      [legacyCacheName(scope)]: [page],
      [hrmsPrecache]: [hrmsEntry, 'https://x.test/hrms/'],
      'frappe-hr-shell': ['https://x.test/hrms/index.html'],
    })
    await purgeCaches(api, { scope })
    expect([...data.keys()].sort()).toEqual([current, 'frappe-hr-shell', hrmsPrecache])
    expect([...data.get(current)!]).toEqual([js])
    expect([...data.get(hrmsPrecache)!]).toEqual([hrmsEntry, 'https://x.test/hrms/'])
    expect([...data.get('frappe-hr-shell')!]).toEqual(['https://x.test/hrms/index.html'])
  })
})
