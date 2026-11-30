import { ref } from 'vue'

// Service worker registration and the "update available" state. A new build's worker installs
// and then WAITS; the banner (UpdateBanner.vue) asks the user, `applyUpdate` tells it to take over,
// and the page reloads once so it and its lazy chunks come from the same build.
export const updateReady = ref(false)

let waiting: ServiceWorker | null = null

function watch(reg: ServiceWorkerRegistration, container: ServiceWorkerContainer) {
  const check = () => {
    // a waiting worker on a page nothing controls is the first install, not an update
    if (reg.waiting && container.controller) {
      waiting = reg.waiting
      updateReady.value = true
    }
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
  page: { reload: () => void },
): Promise<void> {
  let reloading = false
  container.addEventListener('controllerchange', () => {
    if (!reloading) {
      reloading = true
      page.reload()
    }
  })
  try {
    const reg = await container.register('/cdms/sw.js', { scope: '/cdms/' })
    watch(reg, container)
    // a window left open for days still finds a new build
    document.addEventListener?.('visibilitychange', () => {
      if (document.visibilityState === 'visible') reg.update().catch(() => {})
    })
  } catch {
    // no worker (development server, private mode): the app works online as before
  }
}

export function applyUpdate() {
  waiting?.postMessage({ type: 'SKIP_WAITING' })
}
