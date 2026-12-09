'use client'
import { useEffect, useState } from 'react'
import { useParams } from 'next/navigation'
import { useApp } from '@/providers/AppProvider'

/** Loads one trip (with members, itinerary, expenses, bookings) from the API and exposes permission flags. */
export function useTrip() {
  const { tripId } = useParams<{ tripId: string }>(); const { trips, loadTrip, mutate, user, watchTrip, liveConnected } = useApp()
  const [loading, setLoading] = useState(true)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { setLoading(true); loadTrip(tripId).finally(() => setLoading(false)) }, [tripId])
  useEffect(() => { // live collaboration: when another member changes this trip, refresh it (our own changes already reload via mutate)
    if (!liveConnected) return
    return watchTrip(tripId, e => { if (e.actor_id !== user?.id) loadTrip(tripId) })
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tripId, liveConnected, user?.id])
  const trip = trips.find(t => t.id === tripId)
  // UI hint only. The backend enforces the real permissions on every request.
  return { trip, loading, user, canEdit: !!trip && trip.role !== 'Viewer', isOwner: trip?.role === 'Owner', mutate: (fn: () => Promise<unknown>) => mutate(tripId, fn) }
}
