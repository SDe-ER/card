import { describe, expect, it } from 'vitest'
// @ts-ignore plain script without types (CI also runs it on the built worker)
import { checkWorker, precacheUrls } from '../scripts/check-sw.mjs'

const good = `precacheAndRoute([{revision:null,url:"/assets/card/frontend/assets/Home-1.js"},{revision:null,url:"/assets/card/frontend/icons/icon-144.png"},{revision:null,url:"/assets/card/frontend/assets/index-2.css"}])`

describe('built worker precache check', () => {
  it('accepts static files at their real URL', () => {
    expect(precacheUrls(good)).toHaveLength(3)
    expect(checkWorker(good)).toEqual([])
  })

  it('rejects relative entries (they resolve to /cdms/..., which answers with the page)', () => {
    const bad = `[{revision:null,url:"assets/Home-1.js"},{revision:null,url:"icons/icon-144.png"}]`
    expect(checkWorker(bad).length).toBe(2)
  })

  it('rejects html, entries without an extension, other paths and API urls', () => {
    expect(checkWorker(`[{url:"/assets/card/frontend/index.html"}]`).length).toBeGreaterThan(0)
    expect(checkWorker(`[{url:"/assets/card/frontend/assets/x"}]`).length).toBeGreaterThan(0)
    expect(checkWorker(`[{url:"/cdms/"}]`).length).toBeGreaterThan(0)
    expect(checkWorker(`[{url:"/api/method/x.js"}]`).length).toBeGreaterThan(0)
  })

  it('reads the quoted keys of the built file', () => {
    const built = '[{"revision":"a1","url":"/assets/card/frontend/assets/Home-1.js"}]'
    expect(precacheUrls(built)).toEqual(['/assets/card/frontend/assets/Home-1.js'])
  })

  it('fails when the list is missing', () => {
    expect(checkWorker('self.skipWaiting()')).toEqual(['no precache entries found in the worker'])
  })
})
