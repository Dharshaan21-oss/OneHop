'use client'
import { createContext, useContext, useState, type ReactNode } from 'react'
import { trips as seed } from '@/data/mock-data/trips'
import { goaActivities } from '@/data/mock-data/activities'
import { goaBookings, notes as seedNotes } from '@/data/mock-data/extras'
import type { Trip, Note } from '@/types'
type Ctx = {
  user: string | null; login: (name: string) => void; logout: () => void
  trips: Trip[]; addTrip: (t: Trip) => void; removeTrip: (id: string) => void; updateTrip: (id: string, fn: (t: Trip) => Trip) => void
  saved: string[]; toggleSaved: (id: string) => void
  notes: Note[]; markRead: (id: string) => void; markAll: () => void; delNote: (id: string) => void
}
const AppCtx = createContext<Ctx | null>(null)
export const useApp = () => { const c = useContext(AppCtx); if (!c) throw new Error('useApp outside AppProvider'); return c }
// Single frontend state container. Each action maps 1:1 to a future API call.
export function AppProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<string | null>(null)
  const [trips, setTrips] = useState<Trip[]>(() => seed.map(t => t.id === 'goa-summer' ? { ...t, activities: goaActivities, bookings: goaBookings } : t))
  const [saved, setSaved] = useState<string[]>(['goa', 'kerala'])
  const [notes, setNotes] = useState<Note[]>(seedNotes)
  const value: Ctx = {
    notes, markRead: id => setNotes(l => l.map(n => n.id === id ? { ...n, read: true } : n)), markAll: () => setNotes(l => l.map(n => ({ ...n, read: true }))), delNote: id => setNotes(l => l.filter(n => n.id !== id)),
    user, login: setUser, logout: () => setUser(null), trips, saved,
    addTrip: t => setTrips(l => [t, ...l]), removeTrip: id => setTrips(l => l.filter(t => t.id !== id)),
    updateTrip: (id, fn) => setTrips(l => l.map(t => t.id === id ? fn(t) : t)),
    toggleSaved: id => setSaved(s => s.includes(id) ? s.filter(x => x !== id) : [...s, id]),
  }
  return <AppCtx.Provider value={value}>{children}</AppCtx.Provider>
}
