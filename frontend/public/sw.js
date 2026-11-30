// Same worker as hrms/frontend/public/sw.js, without push: precache the built app shell
// (js, css, fonts, icons) and drop old caches. There is no runtime or API caching and no fetch
// handler: data (amounts, personal data) always comes live from the network.
// A new build waits until the user accepts the "update available" banner (SKIP_WAITING).
import { cleanupOutdatedCaches, precacheAndRoute } from 'workbox-precaching'
import { clientsClaim } from 'workbox-core'

precacheAndRoute(self.__WB_MANIFEST)
cleanupOutdatedCaches()

self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') self.skipWaiting()
})
clientsClaim()
