// During a page transition the leaving page stays mounted for a moment while the global route
// already points to the next page. A page that watches a route param reads it through this
// guard, so it ignores a route that is not its own.
export function ownParam(
  route: { name?: string | symbol | null; params: Record<string, unknown> },
  page: string,
  param: string,
): string | undefined {
  return route.name === page ? String(route.params[param] ?? '') || undefined : undefined
}
