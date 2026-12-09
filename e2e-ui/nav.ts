// A tiny in-memory router so the real page components can navigate between each other inside jsdom.
let path = '/login', search = ''
const subs = new Set<() => void>()
export const nav = {
  get path() { return path }, get search() { return search },
  push(p: string) { const [a, b = ''] = p.split('?'); path = a; search = b; subs.forEach(f => f()) },
  subscribe(f: () => void) { subs.add(f); return () => { subs.delete(f) } },
}
export const routeParams = (): Record<string, string> => {
  let m: RegExpMatchArray | null
  if ((m = path.match(/^\/trips\/([^/]+)(\/.*)?$/)) && m[1] !== 'create') return { tripId: m[1] }
  if ((m = path.match(/^\/destinations\/([^/]+)$/))) return { id: m[1] }
  return {}
}
