// Cache Storage hygiene, used by the service worker when it activates and by logout.
// The only thing the app may keep in Cache Storage is its built static files (STATIC_PREFIX).
// Anything else (for example a page copy that carries a session token, as an older build stored
// by mistake) is deleted. Plain functions over a CacheStorage-like object so they can be tested.
export const STATIC_PREFIX = '/assets/card/frontend/'

interface CacheLike {
  keys(): Promise<ReadonlyArray<Request>>
  delete(request: Request): Promise<boolean>
}
export interface CacheStorageLike {
  keys(): Promise<string[]>
  delete(name: string): Promise<boolean>
  open(name: string): Promise<CacheLike>
}

function isStatic(url: string): boolean {
  try {
    return new URL(url, 'https://example.invalid').pathname.startsWith(STATIC_PREFIX)
  } catch {
    return false
  }
}

// With `keep` (worker activation): every cache except `keep` is deleted. Without it (logout):
// no cache is deleted as a whole. In every cache that stays, entries that are not static files go.
export async function purgeCaches(storage: CacheStorageLike, keep?: string): Promise<void> {
  for (const name of await storage.keys()) {
    if (keep !== undefined && name !== keep) {
      await storage.delete(name)
      continue
    }
    const cache = await storage.open(name)
    for (const request of await cache.keys()) {
      if (!isStatic(request.url)) await cache.delete(request)
    }
  }
}
