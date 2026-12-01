import { describe, expect, it, vi } from 'vitest'
import { applyUpdate, startServiceWorker, updateReady } from './update'

type Listener = () => void

function fakeWorker(state = 'installed') {
  const listeners: Record<string, Listener[]> = {}
  return {
    state,
    postMessage: vi.fn(),
    addEventListener: (type: string, fn: Listener) => (listeners[type] ||= []).push(fn),
    emit: (type: string) => listeners[type]?.forEach((fn) => fn()),
  }
}

function fakeRegistration(waiting: ReturnType<typeof fakeWorker> | null = null) {
  const listeners: Record<string, Listener[]> = {}
  return {
    waiting,
    installing: null as ReturnType<typeof fakeWorker> | null,
    update: vi.fn(),
    addEventListener: (type: string, fn: Listener) => (listeners[type] ||= []).push(fn),
    emit: (type: string) => listeners[type]?.forEach((fn) => fn()),
  }
}

function container(reg: ReturnType<typeof fakeRegistration>, controller: unknown) {
  const listeners: Record<string, Listener[]> = {}
  return {
    controller,
    register: vi.fn(() => Promise.resolve(reg)),
    addEventListener: vi.fn((type: string, fn: Listener) => (listeners[type] ||= []).push(fn)),
    emit: (type: string) => listeners[type]?.forEach((fn) => fn()),
  }
}

// a fresh module, so a fresh tab state, for every test
async function load() {
  vi.resetModules()
  return await import('./update')
}

const reloader = () => ({ reload: vi.fn() })

describe('update banner state', () => {
  it('registers the worker at /cdms/sw.js with scope /cdms/', async () => {
    const { startServiceWorker } = await load()
    const c = container(fakeRegistration(), {})
    await startServiceWorker(c as never, reloader())
    expect(c.register).toHaveBeenCalledWith('/cdms/sw.js', { scope: '/cdms/' })
  })

  it('shows the banner when a new worker is waiting and the page is already controlled', async () => {
    const { startServiceWorker, updateReady } = await load()
    await startServiceWorker(container(fakeRegistration(fakeWorker()), {}) as never, reloader())
    expect(updateReady.value).toBe(true)
  })

  it('does not show it on the very first install (nothing controls the page)', async () => {
    const { startServiceWorker, updateReady } = await load()
    await startServiceWorker(container(fakeRegistration(fakeWorker()), null) as never, reloader())
    expect(updateReady.value).toBe(false)
  })

  it('shows it when a worker found later finishes installing', async () => {
    const { startServiceWorker, updateReady } = await load()
    const reg = fakeRegistration()
    await startServiceWorker(container(reg, {}) as never, reloader())
    expect(updateReady.value).toBe(false)
    const next = fakeWorker('installing')
    reg.installing = next
    reg.emit('updatefound')
    next.state = 'installed'
    reg.waiting = next
    next.emit('statechange')
    expect(updateReady.value).toBe(true)
  })

  it('first visit: the worker claiming the page does not reload it or show the banner', async () => {
    const { startServiceWorker, updateReady } = await load()
    const page = reloader()
    const c = container(fakeRegistration(), null)
    await startServiceWorker(c as never, page)
    c.emit('controllerchange')
    expect(page.reload).not.toHaveBeenCalled()
    expect(updateReady.value).toBe(false)
  })

  it('Update in this tab asks the waiting worker and reloads this tab once', async () => {
    const { startServiceWorker, applyUpdate } = await load()
    const waiting = fakeWorker()
    const page = reloader()
    const c = container(fakeRegistration(waiting), {})
    await startServiceWorker(c as never, page)
    applyUpdate()
    expect(waiting.postMessage).toHaveBeenCalledWith({ type: 'SKIP_WAITING' })
    c.emit('controllerchange')
    c.emit('controllerchange')
    expect(page.reload).toHaveBeenCalledTimes(1)
  })

  it('an update applied in another tab never reloads this one; it keeps the banner', async () => {
    const { startServiceWorker, updateReady } = await load()
    const page = reloader()
    const c = container(fakeRegistration(), {})
    await startServiceWorker(c as never, page)
    c.emit('controllerchange')
    expect(page.reload).not.toHaveBeenCalled()
    expect(updateReady.value).toBe(true)
  })

  it('in that other tab, pressing Update reloads it at the explicit request of the user', async () => {
    const { startServiceWorker, applyUpdate } = await load()
    const page = reloader()
    const c = container(fakeRegistration(), {})
    await startServiceWorker(c as never, page)
    c.emit('controllerchange')
    applyUpdate()
    expect(page.reload).toHaveBeenCalledTimes(1)
  })

  it('reads the waiting worker at click time: none left hides the banner and posts nothing', async () => {
    const { startServiceWorker, applyUpdate, updateReady } = await load()
    const waiting = fakeWorker()
    const reg = fakeRegistration(waiting)
    const page = reloader()
    const c = container(reg, {})
    await startServiceWorker(c as never, page)
    expect(updateReady.value).toBe(true)
    reg.waiting = null // it became redundant
    applyUpdate()
    expect(waiting.postMessage).not.toHaveBeenCalled()
    expect(updateReady.value).toBe(false)
    expect(page.reload).not.toHaveBeenCalled()
  })

  it('a failed registration (for example in development) is not an error', async () => {
    const { startServiceWorker } = await load()
    const c = {
      controller: null,
      register: vi.fn(() => Promise.reject(new Error('404'))),
      addEventListener: vi.fn(),
    }
    await expect(startServiceWorker(c as never, reloader())).resolves.toBeUndefined()
  })
})
