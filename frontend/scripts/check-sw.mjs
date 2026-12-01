// Checks the precache list of a BUILT service worker (card/public/frontend/sw.js): every entry must be
// a static build file at its real URL. Workbox resolves a relative entry against the worker URL
// (/cdms/sw.js), and /cdms/<anything> is answered with the rendered page (with the session token),
// so a relative entry would store page copies. Used by CI (`node scripts/check-sw.mjs <sw.js>`) and
// by src/swCheck.spec.ts.
import { readFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

const PREFIX = '/assets/card/frontend/'
const EXTENSIONS = /\.(js|css|woff2|png)$/

export function precacheUrls(source) {
  return [...source.matchAll(/\burl["']?\s*:\s*["']([^"']+)["']/g)].map((m) => m[1])
}

// returns a list of problems, empty when the worker is fine
export function checkWorker(source) {
  const urls = precacheUrls(source)
  const problems = []
  if (urls.length === 0) problems.push('no precache entries found in the worker')
  for (const url of urls) {
    if (!url.startsWith(PREFIX)) problems.push(`not under ${PREFIX}: ${url}`)
    else if (!EXTENSIONS.test(url)) problems.push(`not a js, css, woff2 or png file: ${url}`)
    if (/\.html?($|\?)/i.test(url)) problems.push(`html entry: ${url}`)
    if (url.includes('/api/')) problems.push(`api url: ${url}`)
  }
  return problems
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  const source = readFileSync(process.argv[2], 'utf8')
  const problems = checkWorker(source)
  for (const p of problems) console.error(p)
  if (problems.length) process.exit(1)
  console.log(`precache list ok (${precacheUrls(source).length} entries)`)
}
