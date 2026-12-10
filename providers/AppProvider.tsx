'use client'
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import * as auth from '@/services/auth.service'
import * as trips from '@/services/trip.service'
import * as dest from '@/services/destination.service'
import * as notif from '@/services/notification.service'
import { ApiError } from '@/services/api-client'
import { LiveClient, type LiveEvent } from '@/services/live.service'
import type { Note, Trip, User } from '@/types'

type Ctx = {
  status: 'loading' | 'authed' | 'anon'; user: User | null
  login: (email: string, password: string) => Promise<void>; signup: (name: string, email: string, password: string) => Promise<void>
  logout: () => Promise<void>; setUser: (u: User) => void
  trips: Trip[]; tripsLoaded: boolean; refreshTrips: () => Promise<void>; loadTrip: (id: string) => Promise<Trip | null>
  createTrip: (t: trips.NewTrip) => Promise<Trip | null>; removeTrip: (id: string) => Promise<boolean>
  /** Runs a trip mutation, shows an error toast on failure, and reloads the trip on success. Returns true if it worked. */
  mutate: (tripId: string, fn: () => Promise<unknown>) => Promise<boolean>
  saved: string[]; toggleSaved: (slug: string) => Promise<void>
  notes: Note[]; markRead: (id: string) => Promise<void>; markAll: () => Promise<void>; delNote: (id: string) => Promise<void>; refreshNotes: () => Promise<void>
  markUnread: (id: string) => Promise<void>
  /** Subscribe a page to live updates of one trip; `onEvent` runs when another member changes something. Returns an unsubscribe function. */
  watchTrip: (tripId: string, onEvent: (e: LiveEvent) => void) => () => void
  liveConnected: boolean
  toast: string | null; showToast: (msg: string) => void
}
const AppCtx = createContext<Ctx | null>(null)
export const useApp = () => { const c = useContext(AppCtx); if (!c) throw new Error('useApp outside AppProvider'); return c }
const msg = (e: unknown) => (e instanceof ApiError ? e.message : 'Something went wrong.')

/** Client-side cache of server data. PostgreSQL (via the API) is the source of truth; nothing is kept in localStorage. */
export function AppProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Ctx['status']>('loading')
  const [user, setUser] = useState<User | null>(null)
  const [tripList, setTrips] = useState<Trip[]>([]); const [tripsLoaded, setTripsLoaded] = useState(false)
  const [saved, setSaved] = useState<string[]>([]); const [notes, setNotes] = useState<Note[]>([])
  const [toast, setToast] = useState<string | null>(null)
  const live = useRef<LiveClient | null>(null)
  const [liveConnected, setLiveConnected] = useState(false)
  const showToast = useCallback((m: string) => { setToast(m); setTimeout(() => setToast(null), 4000) }, [])

  const refreshTrips = useCallback(async () => { try { setTrips(await trips.listTrips()) } catch (e) { showToast(msg(e)) } finally { setTripsLoaded(true) } }, [showToast])
  const refreshNotes = useCallback(async () => { try { setNotes(await notif.listNotifications()) } catch { /* non-critical */ } }, [])
  const hydrate = useCallback(async () => {
    await Promise.all([refreshTrips(), refreshNotes(), dest.listSaved().then(setSaved).catch(() => setSaved([]))])
  }, [refreshTrips, refreshNotes])

  useEffect(() => { // restore the session from the HttpOnly refresh cookie
    auth.restoreSession().then(u => { if (u) { setUser(u); setStatus('authed'); hydrate() } else setStatus('anon') })
  }, [hydrate])

  useEffect(() => { // live updates while signed in
    if (status !== 'authed') return
    const c = new LiveClient(); live.current = c
    const off = c.on(e => {
      if (e.type === 'auth.ok') setLiveConnected(true)
      if (e.type === 'notification.created') refreshNotes()
      if (e.type === 'invitation.created' || e.type === 'trip.deleted') refreshTrips()
    })
    c.start(); setLiveConnected(true)
    return () => { off(); c.stop(); live.current = null; setLiveConnected(false) }
  }, [status, refreshNotes, refreshTrips])

  const value: Ctx = {
    status, user, setUser,
    markUnread: async id => { setNotes(l => l.map(n => n.id === id ? { ...n, read: false } : n)); await notif.markUnread(id).catch(() => {}) },
    watchTrip: (tripId, onEvent) => {
      const c = live.current; if (!c) return () => {}
      const offEvents = c.on(e => { if (e.trip_id === tripId) onEvent(e) }); const offWatch = c.watch(tripId)
      return () => { offEvents(); offWatch() }
    },
    liveConnected,
    login: async (email, password) => { const u = await auth.login(email, password); setUser(u); setStatus('authed'); await hydrate() },
    signup: async (name, email, password) => { await auth.signup(name, email, password); await value.login(email, password) },
    logout: async () => { await auth.logout().catch(() => {}); setUser(null); setStatus('anon'); setTrips([]); setTripsLoaded(false); setSaved([]); setNotes([]) },
    trips: tripList, tripsLoaded, refreshTrips,
    loadTrip: async id => {
      try { const t = await trips.getTripFull(id); setTrips(l => l.some(x => x.id === id) ? l.map(x => x.id === id ? t : x) : [t, ...l]); return t }
      catch (e) { if (!(e instanceof ApiError && e.status === 404)) showToast(msg(e)); return null }
    },
    createTrip: async t => { try { const n = await trips.createTrip(t); setTrips(l => [n, ...l]); return n } catch (e) { showToast(msg(e)); return null } },
    removeTrip: async id => { try { await trips.deleteTrip(id); setTrips(l => l.filter(t => t.id !== id)); return true } catch (e) { showToast(msg(e)); return false } },
    mutate: async (tripId, fn) => {
      try { await fn(); await value.loadTrip(tripId); refreshNotes(); return true } catch (e) { showToast(msg(e)); return false }
    },
    saved,
    toggleSaved: async slug => {
      const was = saved.includes(slug)
      setSaved(s => was ? s.filter(x => x !== slug) : [...s, slug]) // optimistic
      try { await (was ? dest.unsaveDestination(slug) : dest.saveDestination(slug)) }
      catch (e) { setSaved(s => was ? [...s, slug] : s.filter(x => x !== slug)); showToast(msg(e)) }
    },
    notes, refreshNotes,
    markRead: async id => { setNotes(l => l.map(n => n.id === id ? { ...n, read: true } : n)); await notif.markRead(id).catch(() => {}) },
    markAll: async () => { setNotes(l => l.map(n => ({ ...n, read: true }))); await notif.markAllRead().catch(() => {}) },
    delNote: async id => { setNotes(l => l.filter(n => n.id !== id)); await notif.deleteNotification(id).catch(() => {}) },
    toast, showToast,
  }
  return <AppCtx.Provider value={value}>{children}</AppCtx.Provider>
}
