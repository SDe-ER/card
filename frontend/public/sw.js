// Same worker as hrms/frontend/public/sw.js, without push: precache the built app shell
// (js, css, fonts, icons: static files under /assets/card/frontend/ only) and drop old caches.
// There is no runtime route and no navigation fallback: nothing outside the precache list is ever
// stored or answered from a cache. (Workbox's precache route adds its own fetch listener; it
// answers only the URLs of that list.) Data (amounts, personal data) always comes live from the
// network. A new build waits until the user accepts the "update available" banner (SKIP_WAITING).
import { cacheNames, clientsClaim, setCacheNameDetails } from 'workbox-core'
import { cleanupOutdatedCaches, precacheAndRoute } from 'workbox-precaching'
import { purgeCaches } from '../src/cachePurge'

// a new cache name: earlier builds stored copies of the page under the default name
setCacheNameDetails({ prefix: 'card-mobile' })

precacheAndRoute(self.__WB_MANIFEST)
cleanupOutdatedCaches()

// on activation delete every cache that is not the current precache, and every entry in it that
// is not a static file, so page copies already on users' devices are removed
self.addEventListener('activate', (event) => {
  event.waitUntil(purgeCaches(self.caches, cacheNames.precache))
})

self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') self.skipWaiting()
})
clientsClaim()
