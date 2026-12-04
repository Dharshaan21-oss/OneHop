import type { Destination } from '@/types'
/** Transparent rule-based demo scoring. Replace with a real model/API later. */
export function recommend(ds: Destination[], prefs: string[], maxBudget: number, saved: string[]) {
  return ds.map(d => { let s = 40; const why: string[] = []
    if (prefs.includes(d.category)) { s += 30; why.push(`you enjoy ${d.category.toLowerCase()}`) }
    if (d.budget <= maxBudget) { s += 20; why.push('it fits your budget') }
    if (saved.includes(d.id)) { s += 10; why.push('you saved it') }
    return { d, score: Math.min(100, s), reason: why.length ? `Recommended because ${why.join(', ')}.` : 'Outside your current preferences.' } }).sort((a, b) => b.score - a.score)
}
