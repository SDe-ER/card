import { describe, expect, it } from 'vitest'
import { precachePatterns, webManifest } from './pwaManifest'

// Installable app (Windows Edge/Chrome "Install app", phones) and a worker that caches the app
// shell only. These tests read the manifest and the worker source; the built worker is checked
// again by the build-output step in CI.
const raw = (g: Record<string, unknown>) => Object.values(g)[0] as string
const sw = raw(
  import.meta.glob('../public/sw.js', { query: '?raw', import: 'default', eager: true }),
)
const tokens = raw(
  import.meta.glob('./tokens.css', { query: '?raw', import: 'default', eager: true }),
)
// the icon files, as URLs (only their names matter)
const iconFiles = Object.keys(
  import.meta.glob('../public/icons/*.png', { query: '?url', eager: true }),
)

function token(name: string): string {
  const m = tokens.match(new RegExp(`--${name}: *(#[0-9a-f]{6})`, 'i'))
  if (!m) throw new Error(`no token ${name}`)
  return m[1].toLowerCase()
}

describe('web manifest', () => {
  it('is named Card and runs standalone under /cdms', () => {
    expect(webManifest.name).toBe('Card')
    expect(webManifest.short_name).toBe('Card')
    expect(webManifest.display).toBe('standalone')
    expect(webManifest.start_url).toBe('/cdms/')
    expect(webManifest.scope).toBe('/cdms/')
    expect(webManifest.start_url.startsWith(webManifest.scope)).toBe(true)
  })

  it('defaults to Arabic, right to left (the page sets English left to right at run time)', () => {
    expect(webManifest.lang).toBe('ar')
    expect(webManifest.dir).toBe('rtl')
  })

  it('takes its colours from the design tokens', () => {
    expect(webManifest.theme_color.toLowerCase()).toBe(token('card-surface'))
    expect(webManifest.background_color.toLowerCase()).toBe(token('card-canvas'))
  })

  it('has every icon size Windows, Android and Edge ask for, and the files exist', () => {
    const sizes = webManifest.icons.filter((i) => i.purpose !== 'maskable').map((i) => i.sizes)
    for (const s of ['144x144', '192x192', '256x256', '384x384', '512x512']) {
      expect(sizes).toContain(s)
    }
    const maskable = webManifest.icons.filter((i) => i.purpose === 'maskable')
    expect(maskable.map((i) => i.sizes)).toContain('512x512')
    for (const icon of webManifest.icons) {
      const file = icon.src.replace('/assets/card/frontend/', '')
      expect(iconFiles, icon.src).toContain(`../public/${file}`)
    }
  })
})

describe('service worker', () => {
  it('precaches built files only, never data', () => {
    expect(precachePatterns).toEqual(['**/*.{js,css,woff2,png}'])
    expect(sw).toContain('precacheAndRoute(self.__WB_MANIFEST)')
  })

  it('has no runtime route and no fetch handler of its own, and nothing that touches /api/', () => {
    expect(sw).not.toMatch(
      /registerRoute|runtimeCaching|CacheFirst|StaleWhileRevalidate|NetworkFirst/,
    )
    expect(sw).not.toMatch(/addEventListener\(\s*['"]fetch['"]/)
    expect(sw).not.toMatch(/\/api\/|api\/method|api\/v2|cache\.put|cache\.add/)
  })

  it('precaches the real static URLs, never /cdms/... (which answers with the page)', () => {
    const config = raw(
      import.meta.glob('../vite.config.ts', { query: '?raw', import: 'default', eager: true }),
    )
    expect(config).toContain("modifyURLPrefix: { '': '/assets/card/frontend/' }")
  })

  it('purges old caches and page copies on activation, under a new cache name', () => {
    expect(sw).toContain("setCacheNameDetails({ prefix: 'card-mobile' })")
    expect(sw).toMatch(
      /addEventListener\('activate'[\s\S]*purgeCaches\(self\.caches,[^)]*keep: cacheNames\.precache/,
    )
  })

  it('waits for the user before it takes over (update banner)', () => {
    // no top-level skipWaiting: only the SKIP_WAITING message may call it
    const top = sw.replace(/addEventListener\('message'[\s\S]*?\n\}\)/, '')
    expect(top).not.toMatch(/skipWaiting\(\)/)
    expect(sw).toMatch(/addEventListener\('message'/)
    expect(sw).toContain("'SKIP_WAITING'")
  })
})
