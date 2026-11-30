import { afterEach, describe, expect, it, vi } from 'vitest'

function reply(status: number, body: unknown) {
  return Promise.resolve(new Response(JSON.stringify(body), { status }))
}

describe('getSessionContext', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.resetModules()
  })

  it('does not keep a failed request, so the next navigation asks again', async () => {
    const fetch = vi
      .fn()
      .mockImplementationOnce(() => Promise.reject(new TypeError('Failed to fetch')))
      .mockImplementationOnce(() => reply(200, { message: { user: 'op@example.com' } }))
    vi.stubGlobal('fetch', fetch)
    const { getSessionContext } = await import('./session')
    await expect(getSessionContext()).rejects.toThrow('Failed to fetch')
    await expect(getSessionContext()).resolves.toEqual({ user: 'op@example.com' })
    expect(fetch).toHaveBeenCalledTimes(2)
  })

  it('keeps a refusal as "no access"', async () => {
    vi.stubGlobal('window', { location: { replace: vi.fn(), reload: vi.fn() } })
    const fetch = vi.fn(() => reply(403, { exc_type: 'PermissionError' }))
    vi.stubGlobal('fetch', fetch)
    const { getSessionContext } = await import('./session')
    await expect(getSessionContext()).resolves.toBeNull()
    await expect(getSessionContext()).resolves.toBeNull()
    expect(fetch).toHaveBeenCalledTimes(1)
  })
})

describe('logout', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.resetModules()
  })

  it('deletes the cache entries that are not static build files, then leaves the app', async () => {
    const replace = vi.fn()
    vi.stubGlobal('window', { location: { replace } })
    vi.stubGlobal(
      'fetch',
      vi.fn(() => reply(200, { message: 'ok' })),
    )
    const js = 'https://x.test/assets/card/frontend/assets/a.js'
    const page = 'https://x.test/cdms/assets/a.js'
    const entries = new Set([js, page])
    vi.stubGlobal('caches', {
      keys: async () => ['c'],
      delete: async () => true,
      open: async () => ({
        keys: async () => [...entries].map((url) => ({ url }) as Request),
        delete: async (r: Request) => entries.delete(r.url),
      }),
    })
    const { logout } = await import('./session')
    await logout()
    expect([...entries]).toEqual([js])
    expect(replace).toHaveBeenCalledWith('/cdms/login')
  })
})
