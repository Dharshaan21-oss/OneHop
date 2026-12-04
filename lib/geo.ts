type P = [number, number]
export const km = ([a, b]: P, [c, d]: P) => { const r = (x: number) => x * Math.PI / 180, h = Math.sin(r(c - a) / 2) ** 2 + Math.cos(r(a)) * Math.cos(r(c)) * Math.sin(r(d - b) / 2) ** 2; return 12742 * Math.asin(Math.sqrt(h)) }
export const total = (p: P[]) => p.slice(1).reduce((s, x, i) => s + km(p[i], x), 0)
/** Demo only: nearest-neighbour ordering of straight-line distances. */
export function optimise<T extends { pos: P }>(s: T[]): T[] { const left = [...s], out = left.splice(0, 1); while (left.length) { const l = out[out.length - 1]; left.sort((a, b) => km(l.pos, a.pos) - km(l.pos, b.pos)); out.push(left.shift()!) } return out }
