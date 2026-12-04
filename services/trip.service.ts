import { trips } from '@/data/mock-data/trips'
import type { Trip } from '@/types'
// Mock implementation. Swap for api<Trip>(`/trips/${id}`) later.
export async function listTrips(): Promise<Trip[]> { return trips }
export async function getTrip(id: string): Promise<Trip | undefined> { return trips.find(t => t.id === id) }

import type { Member } from '@/types'
const fmt = (s: string) => new Date(s).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
/** Pure builder for a new trip. A backend POST /trips would replace this. */
export function buildTrip(d: { name: string; destination: string; start: string; end: string; budget: number; travellers: number; img: string }): Trip {
  const members: Member[] = Array.from({ length: d.travellers }, (_, i): Member => i === 0 ? { id: 'u1', name: 'You', role: 'Owner' } : { id: `g${i + 1}`, name: `Traveller ${i + 1}`, role: 'Editor' })
  return { id: `${d.name.toLowerCase().replace(/[^a-z0-9]+/g, '-')}-${Date.now().toString(36)}`, name: d.name, destination: d.destination,
    dates: `${fmt(d.start)} – ${fmt(d.end)}`, img: d.img, budget: d.budget, status: 'Upcoming', members, expenses: [], activities: [], bookings: [] }
}
