'use client'
import { useParams } from 'next/navigation'
import { useApp } from '@/providers/AppProvider'
export function useTrip() { const { tripId } = useParams<{ tripId: string }>(); const { trips, updateTrip } = useApp(); return { trip: trips.find(t => t.id === tripId), updateTrip } }
