import { ref } from 'vue'

// Service worker registration and the "update available" state. A new build's worker installs
// and then WAITS; the banner (UpdateBanner.vue) asks the user, `applyUpdate` tells it to take over,
// and the tab where the user pressed Update reloads once so it and its lazy chunks come from the
// same build. Other open tabs are never reloaded behind the user's back (an open form could lose
// unsaved input): they keep working and keep the banner.
export const updateReady = ref(false)

let registration: ServiceWorkerRegistration | null = null
let applying = false // Update was pressed in THIS tab
let staleControl = false // another tab's update changed the worker under this tab
let page: { reload: () => void } = { reload: () => {} }

function watch(reg: ServiceWorkerRegistration, container: ServiceWorkerContainer) {
  const check = () => {
    // a waiting worker on a page nothing controls is the first install, not an update
    if (reg.waiting && container.controller) updateReady.value = true
  }
  check()
  reg.addEventListener('updatefound', () => {
    const next = reg.installing
    next?.addEventListener('statechange', () => {
      if (next.state === 'installed') check()
    })
  })
}

export async function startServiceWorker(
  container: ServiceWorkerContainer,
  location: { reload: () => void },
): Promise<void> {
  page = location
  let controlled = !!container.controller // recorded before register()
  container.addEventListener('controllerchange', () => {
    // first visit: the worker claims a page that had none; that is not an update
    if (applying) {
      applying = false
      page.reload()
    } else if (controlled) {
      // another tab applied the update: this tab still runs the old build; offer a manual reload
      staleControl = true
      updateReady.value = true
    }
    controlled = true
  })
  try {
    registration = await container.register('/cdms/sw.js', { scope: '/cdms/' })
    watch(registration, container)
    // a window left open for days still finds a new build
    document.addEventListener?.('visibilitychange', () => {
      if (document.visibilityState === 'visible') registration?.update().catch(() => {})
    })
  } catch {
    // no worker (development server, private mode): the app works online as before
  }
}

export function applyUpdate() {
  // read the waiting worker now: one cached earlier may have become redundant
  const waiting = registration?.waiting
  if (waiting) {
    applying = true
    waiting.postMessage({ type: 'SKIP_WAITING' })
  } else if (staleControl) {
    page.reload() // the user asked for it in this tab
  } else {
    updateReady.value = false
  }
}
