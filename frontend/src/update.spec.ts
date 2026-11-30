import { beforeEach, describe, expect, it, vi } from 'vitest'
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
  return {
    controller,
    register: vi.fn(() => Promise.resolve(reg)),
    addEventListener: vi.fn(),
  }
}

describe('update banner state', () => {
  beforeEach(() => {
    updateReady.value = false
  })

  it('registers the worker at /cdms/sw.js with scope /cdms/', async () => {
    const c = container(fakeRegistration(), {})
    await startServiceWorker(c as never, { reload: vi.fn() })
    expect(c.register).toHaveBeenCalledWith('/cdms/sw.js', { scope: '/cdms/' })
  })

  it('shows the banner when a new worker is waiting and the page is already controlled', async () => {
    const reg = fakeRegistration(fakeWorker())
    await startServiceWorker(container(reg, {}) as never, { reload: vi.fn() })
    expect(updateReady.value).toBe(true)
  })

  it('does not show it on the very first install (nothing controls the page)', async () => {
    const reg = fakeRegistration(fakeWorker())
    await startServiceWorker(container(reg, null) as never, { reload: vi.fn() })
    expect(updateReady.value).toBe(false)
  })

  it('shows it when a worker found later finishes installing', async () => {
    const reg = fakeRegistration()
    await startServiceWorker(container(reg, {}) as never, { reload: vi.fn() })
    expect(updateReady.value).toBe(false)
    const next = fakeWorker('installing')
    reg.installing = next
    reg.emit('updatefound')
    next.state = 'installed'
    reg.waiting = next
    next.emit('statechange')
    expect(updateReady.value).toBe(true)
  })

  it('applyUpdate asks the waiting worker to take over, and the page reloads once it does', async () => {
    const waiting = fakeWorker()
    const reg = fakeRegistration(waiting)
    const c = container(reg, {})
    const reload = vi.fn()
    await startServiceWorker(c as never, { reload })
    applyUpdate()
    expect(waiting.postMessage).toHaveBeenCalledWith({ type: 'SKIP_WAITING' })
    const onChange = c.addEventListener.mock.calls.find((a) => a[0] === 'controllerchange')![1]
    onChange()
    onChange()
    expect(reload).toHaveBeenCalledTimes(1)
  })

  it('a failed registration (for example in development) is not an error', async () => {
    const c = {
      controller: null,
      register: vi.fn(() => Promise.reject(new Error('404'))),
      addEventListener: vi.fn(),
    }
    await expect(startServiceWorker(c as never, { reload: vi.fn() })).resolves.toBeUndefined()
  })
})
