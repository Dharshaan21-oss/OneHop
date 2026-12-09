import { api, json } from './api-client'
import type { Destination } from '@/types'

type ApiDest = { id: string; slug: string; name: string; country: string; category: string; description: string | null; image_url: string | null; average_rating: number | null; estimated_budget: number | null; popularity_score: number; latitude: number | null; longitude: number | null }
// The frontend uses the slug as the destination "id" in URLs; the real UUID is kept in `uuid`.
export const mapDestination = (d: ApiDest): Destination => ({ id: d.slug, uuid: d.id, name: d.name, country: d.country, category: d.category, rating: d.average_rating,
  budget: d.estimated_budget ?? 0, popularity: d.popularity_score, desc: d.description ?? '', img: d.image_url ?? '', lat: d.latitude, lng: d.longitude })

export async function listDestinations(): Promise<Destination[]> {
  const r = await api<{ items: ApiDest[] }>('/destinations?page_size=100&sort=popular')
  return r.items.map(mapDestination)
}
export async function getDestination(slug: string): Promise<Destination | null> {
  try { return mapDestination(await api<ApiDest>(`/destinations/${encodeURIComponent(slug)}`)) } catch { return null }
}
export async function listSaved(): Promise<string[]> {
  return (await api<{ destination: ApiDest }[]>('/saved-places')).map(s => s.destination.slug)
}
export const saveDestination = (slug: string) => api('/saved-places', { method: 'POST', body: json({ destination_id: slug }) })
export const unsaveDestination = (slug: string) => api(`/saved-places/${encodeURIComponent(slug)}`, { method: 'DELETE' })
