import { api, json } from './api-client'
import type { Activity, Booking, Expense, Member, Role, Trip, TripStatus } from '@/types'

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)
const FALLBACK_IMG = 'https://images.unsplash.com/photo-1507525428034-b723cf961d3e?auto=format&fit=crop&w=900&q=70'
const fmt = (s: string) => new Date(`${s}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })

// ---- API shapes (snake_case, as the backend returns them) ----
type ApiTrip = { id: string; name: string; destination_id: string | null; destination_name: string; destination_country: string | null; cover_image_url: string | null; start_date: string; end_date: string; total_budget: number; status: string; my_role: string; member_count: number }
type ApiMember = { id: string; user_id: string | null; full_name: string | null; email: string | null; role: string; invitation_status: string }
type ApiItem = { id: string; day_number: number; title: string; location_name: string | null; category: string; start_time: string | null; end_time: string | null; estimated_cost: number; latitude: number | null; longitude: number | null }
type ApiExpense = { id: string; title: string; category: string; amount: number; paid_by: string; expense_date: string; splits: { user_id: string }[] }
type ApiBooking = { id: string; title: string; category: string; provider: string | null; booking_reference: string | null; amount: number; booking_date: string | null; status: string; provider_url: string | null }

// ---- mappers: backend -> the frontend's existing types ----
export const mapTrip = (t: ApiTrip): Trip => ({
  id: t.id, name: t.name, destination: t.destination_country ? `${t.destination_name}, ${t.destination_country}` : t.destination_name, destinationId: t.destination_id,
  dates: `${fmt(t.start_date)} – ${fmt(t.end_date)}`, start: t.start_date, end: t.end_date, img: t.cover_image_url || FALLBACK_IMG, budget: t.total_budget,
  status: cap(t.status) as TripStatus, role: cap(t.my_role) as Role, memberCount: t.member_count, members: [], expenses: [], activities: [], bookings: [],
})
const mapMember = (m: ApiMember): Member => ({ id: m.user_id ?? m.id, rowId: m.id, name: m.full_name ?? m.email?.split('@')[0] ?? 'Invited', email: m.email ?? undefined,
  role: cap(m.role) as Role, status: cap(m.invitation_status) as Member['status'] })
const mapItem = (i: ApiItem): Activity => ({ id: i.id, day: i.day_number, title: i.title, location: i.location_name ?? '', start: i.start_time?.slice(0, 5) ?? '', end: i.end_time?.slice(0, 5) ?? '',
  cost: i.estimated_cost, category: i.category, lat: i.latitude, lng: i.longitude })
const mapExpense = (e: ApiExpense): Expense => ({ id: e.id, title: e.title, category: e.category, amount: e.amount, paidBy: e.paid_by, date: e.expense_date, split: e.splits.map(s => s.user_id) })
const BOOKING_UI: Record<string, string> = { flight: 'Flights', hotel: 'Hotels', transport: 'Transport', activity: 'Activities', other: 'Other' }
const BOOKING_API = Object.fromEntries(Object.entries(BOOKING_UI).map(([k, v]) => [v, k]))
const mapBooking = (b: ApiBooking): Booking => ({ id: b.id, title: b.title, category: BOOKING_UI[b.category] ?? 'Other', provider: b.provider ?? '', ref: b.booking_reference ?? '', amount: b.amount,
  date: b.booking_date ?? '', status: cap(b.status) as Booking['status'], url: b.provider_url ?? '' })

// ---- trips ----
export async function listTrips(): Promise<Trip[]> { return (await api<ApiTrip[]>('/trips')).map(mapTrip) }

/** Loads a trip with everything the trip pages need, in parallel. */
export async function getTripFull(id: string): Promise<Trip> {
  const [t, members, items, expenses, bookings] = await Promise.all([
    api<ApiTrip>(`/trips/${id}`), api<ApiMember[]>(`/trips/${id}/members`), api<ApiItem[]>(`/trips/${id}/itinerary`),
    api<ApiExpense[]>(`/trips/${id}/expenses`), api<ApiBooking[]>(`/trips/${id}/bookings`)])
  return { ...mapTrip(t), members: members.map(mapMember), activities: items.map(mapItem), expenses: expenses.map(mapExpense), bookings: bookings.map(mapBooking) }
}

export type NewTrip = { name: string; destinationName: string; destinationId?: string; country?: string; cover?: string; start: string; end: string; budget: number; description?: string }
export async function createTrip(t: NewTrip): Promise<Trip> {
  return mapTrip(await api<ApiTrip>('/trips', { method: 'POST', body: json({ name: t.name, destination_name: t.destinationName, destination_id: t.destinationId || null,
    destination_country: t.country || null, cover_image_url: t.cover || null, start_date: t.start, end_date: t.end, total_budget: t.budget, description: t.description || null }) }))
}
export const deleteTrip = (id: string) => api(`/trips/${id}`, { method: 'DELETE' })

// ---- itinerary ----
export type NewActivity = { day: number; title: string; location: string; start: string; end: string; cost: number; category: string; lat?: number | null; lng?: number | null }
export const addActivity = (tripId: string, a: NewActivity) => api(`/trips/${tripId}/itinerary`, { method: 'POST', body: json({ day_number: a.day, title: a.title, location_name: a.location || null,
  start_time: a.start || null, end_time: a.end || null, estimated_cost: a.cost, category: a.category, latitude: a.lat ?? null, longitude: a.lng ?? null }) })
export const deleteActivity = (id: string) => api(`/itinerary/${id}`, { method: 'DELETE' })
export const reorderActivities = (tripId: string, items: { id: string; day: number; order: number }[]) =>
  api(`/trips/${tripId}/itinerary/reorder`, { method: 'PATCH', body: json({ items: items.map(i => ({ id: i.id, day_number: i.day, display_order: i.order })) }) })

// ---- expenses ----
export const addExpense = (tripId: string, e: { title: string; amount: number; category: string; paidBy: string; split: string[] }) =>
  api(`/trips/${tripId}/expenses`, { method: 'POST', body: json({ title: e.title, amount: e.amount, category: e.category, paid_by: e.paidBy, split_type: 'equal', participant_ids: e.split }) })
export const deleteExpense = (id: string) => api(`/expenses/${id}`, { method: 'DELETE' })

// ---- members ----
export const inviteMember = (tripId: string, email: string, role: 'Editor' | 'Viewer', message?: string) =>
  api(`/trips/${tripId}/members/invite`, { method: 'POST', body: json({ email, role: role.toLowerCase(), message: message || null }) })
export const changeMemberRole = (tripId: string, rowId: string, role: 'Editor' | 'Viewer') =>
  api(`/trips/${tripId}/members/${rowId}`, { method: 'PATCH', body: json({ role: role.toLowerCase() }) })
export const removeMember = (tripId: string, rowId: string) => api(`/trips/${tripId}/members/${rowId}`, { method: 'DELETE' })

// ---- bookings ----
export const addBooking = (tripId: string, b: Omit<Booking, 'id'>) => api(`/trips/${tripId}/bookings`, { method: 'POST', body: json({ title: b.title, category: BOOKING_API[b.category] ?? 'other',
  provider: b.provider || null, booking_reference: b.ref || null, amount: b.amount, booking_date: b.date || null, status: b.status.toLowerCase(), provider_url: b.url || null }) })
export const deleteBooking = (id: string) => api(`/bookings/${id}`, { method: 'DELETE' })

export type Invitation = { id: string; trip_id: string; trip_name: string; role: string; invited_by_name: string | null }
export const listInvitations = () => api<Invitation[]>('/invitations')
export const respondInvitation = (id: string, accept: boolean) => api(`/invitations/${id}/${accept ? 'accept' : 'decline'}`, { method: 'POST' })

// ---- edits ----
export type TripEdit = {
  name?: string
  destinationName?: string
  destinationId?: string | null
  start?: string
  end?: string
  budget?: number
  description?: string
  status?: 'cancelled' | 'upcoming'
}
export const updateTrip = (id: string, t: TripEdit) =>
  api(`/trips/${id}`, {
    method: 'PATCH',
    body: json({
      name: t.name,
      destination_name: t.destinationName,
      destination_id: t.destinationId,
      start_date: t.start,
      end_date: t.end,
      total_budget: t.budget,
      description: t.description,
      status: t.status,
    }),
  })
export const updateActivity = (id: string, a: Partial<NewActivity>) => api(`/itinerary/${id}`, { method: 'PATCH', body: json({ day_number: a.day, title: a.title, location_name: a.location,
  start_time: a.start || null, end_time: a.end || null, estimated_cost: a.cost, category: a.category }) })
export const updateExpense = (id: string, e: { title: string; amount: number; category: string; paidBy: string; split: string[] }) =>
  api(`/expenses/${id}`, { method: 'PATCH', body: json({ title: e.title, amount: e.amount, category: e.category, paid_by: e.paidBy, split: { split_type: 'equal', participant_ids: e.split } }) })
export const updateBooking = (id: string, b: { title?: string; provider?: string; ref?: string; amount?: number; date?: string; status?: string; url?: string }) =>
  api(`/bookings/${id}`, { method: 'PATCH', body: json({ title: b.title, provider: b.provider, booking_reference: b.ref, amount: b.amount, booking_date: b.date || null, status: b.status?.toLowerCase(), provider_url: b.url || null }) })
export const cancelBooking = (id: string) => api(`/bookings/${id}/cancel`, { method: 'POST' })
