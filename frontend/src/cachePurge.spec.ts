import { describe, expect, it } from 'vitest'
import { purgeCaches, STATIC_PREFIX, type CacheStorageLike } from './cachePurge'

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

const js = `https://x.test${STATIC_PREFIX}assets/a.js`
const page = 'https://x.test/cdms/assets/a.js' // the old defect: a page copy under a /cdms/ key

describe('purgeCaches', () => {
  it('on activation keeps the current precache, deletes every other cache and any page copy', async () => {
    const { api, data } = storage({
      'card-mobile-precache-v2': [js, page, 'https://x.test/cdms/'],
      'workbox-precache-v2-https://x.test/cdms/': [page],
      other: [js],
    })
    await purgeCaches(api, 'card-mobile-precache-v2')
    expect([...data.keys()]).toEqual(['card-mobile-precache-v2'])
    expect([...data.get('card-mobile-precache-v2')!]).toEqual([js])
  })

  it('on logout deletes only the entries that are not static files', async () => {
    const { api, data } = storage({ a: [js, page], b: [page] })
    await purgeCaches(api)
    expect([...data.keys()].sort()).toEqual(['a', 'b'])
    expect([...data.get('a')!]).toEqual([js])
    expect([...data.get('b')!]).toEqual([])
  })
})
