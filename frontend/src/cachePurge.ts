// Cache Storage hygiene, used by the service worker when it activates and by logout.
// Cache Storage belongs to the origin, and other apps (Frappe HR, CRM, Desk) run on the same
// origin, so this only ever touches Card's OWN caches:
//   - the cache that builds before the rename used: `workbox-precache-v2-<scope>` (scope is
//     <origin>/cdms/), deleted whole (it only ever held page copies, by mistake);
//   - every cache named `card-mobile-*` (the current precache): inside it only static files under
//     STATIC_PREFIX are kept, and on activation any other `card-mobile-*` cache is deleted.
// Any other cache name belongs to another app and is left alone. Plain functions over a
// CacheStorage-like object, so they are tested.
export const STATIC_PREFIX = '/assets/card/frontend/'
export const CACHE_PREFIX = 'card-mobile'

interface CacheLike {
  keys(): Promise<ReadonlyArray<Request>>
  delete(request: Request): Promise<boolean>
}
export interface CacheStorageLike {
  keys(): Promise<string[]>
  delete(name: string): Promise<boolean>
  open(name: string): Promise<CacheLike>
}

// the default Workbox precache name of a worker whose scope is `scope` (before the rename)
export function legacyCacheName(scope: string): string {
  return `workbox-precache-v2-${scope}`
}

function isStatic(url: string): boolean {
  try {
    return new URL(url, 'https://example.invalid').pathname.startsWith(STATIC_PREFIX)
  } catch {
    return false
  }
}

export async function purgeCaches(
  storage: CacheStorageLike,
  options: { scope: string; keep?: string },
): Promise<void> {
  const legacy = legacyCacheName(options.scope)
  for (const name of await storage.keys()) {
    if (name === legacy) {
      await storage.delete(name)
    } else if (name.startsWith(`${CACHE_PREFIX}-`)) {
      if (options.keep !== undefined && name !== options.keep) {
        await storage.delete(name)
        continue
      }
      const cache = await storage.open(name)
      for (const request of await cache.keys()) {
        if (!isStatic(request.url)) await cache.delete(request)
      }
    }
    // any other name belongs to another app: not ours to touch
  }
}
