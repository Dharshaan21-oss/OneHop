import { api, json } from './api-client'
import { mapDestination } from './destination.service'
import type { Destination } from '@/types'

export type Recommendation = { d: Destination; score: number; reason: string; warnings: string[] }
export type RecInput = { categories: string[]; budget: number; travellers?: number; start?: string; end?: string; country?: string; minRating?: number; activities?: string[]; strictBudget?: boolean }
export type RecResult = { items: Recommendation[]; excluded: { name: string; reason: string }[]; excludedCount: number; message: string | null }

/** Calls the backend's rule-based recommender (no machine learning). Each call is stored as a run in PostgreSQL. */
export async function getRecommendations(i: RecInput): Promise<RecResult> {
  const r = await api<{ results: { destination: Parameters<typeof mapDestination>[0]; score: number; explanation: string; warnings: string[] }[]; excluded: { name: string; reason: string }[]; excluded_count: number; message: string | null }>(
    '/recommendations', { method: 'POST', body: json({ categories: i.categories, budget: i.budget, travellers: i.travellers ?? 1, start_date: i.start || null, end_date: i.end || null,
      country: i.country || null, min_rating: i.minRating ?? null, activities: i.activities?.length ? i.activities : null, strict_budget: i.strictBudget ?? true, limit: 20 }) })
  return { items: r.results.map(x => ({ d: mapDestination(x.destination), score: Math.round(x.score), reason: x.explanation, warnings: x.warnings ?? [] })), excluded: r.excluded, excludedCount: r.excluded_count, message: r.message }
}
