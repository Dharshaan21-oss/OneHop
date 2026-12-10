'use client'
import dynamic from 'next/dynamic'
import Link from 'next/link'
import { useEffect, useMemo, useState } from 'react'
import { Route, Search, Trash2, Wand2 } from 'lucide-react'
import { TripHeader, NoTrip, Loading } from '@/components/trips/TripTabs'
import { useTrip } from '@/hooks/useTrip'
import { useApp } from '@/providers/AppProvider'
import { addActivity, deleteActivity, reorderActivities } from '@/services/trip.service'
import { geocode, listRoutes, refreshRoute, reverseGeocode, roadRoute, saveRoute, type GeocodeHit, type RoadRoute, type SavedRoute } from '@/services/map.service'
import { ApiError } from '@/services/api-client'
import { nearestOrder } from '@/lib/geo'
const MapView = dynamic(() => import('@/components/maps/MapView'), { ssr: false, loading: () => <div className="grid h-full place-items-center text-muted">Loading map…</div> })
export default function MapPage() {
  const { trip, loading, canEdit, mutate } = useTrip(); const { showToast } = useApp()
  const [day, setDay] = useState<number | 'all'>('all'); const [focus, setFocus] = useState<[number, number] | null>(null)
  const [q, setQ] = useState(''); const [hits, setHits] = useState<GeocodeHit[]>([]); const [searching, setSearching] = useState(false)
  const [route, setRoute] = useState<RoadRoute | null>(null); const [busy, setBusy] = useState(false); const [saved, setSaved] = useState<SavedRoute[]>([])
  const tripId = trip?.id; const itemCount = trip?.activities.length
  // saved routes + their 'out of date' flag (the server marks a day's route stale when its itinerary changes)
  useEffect(() => { if (tripId) listRoutes(tripId).then(setSaved).catch(() => setSaved([])) }, [tripId, itemCount, trip?.activities])
  const stops = useMemo(() => (trip?.activities ?? []).filter(a => a.lat != null && a.lng != null && (day === 'all' || a.day === day))
    .map(a => ({ id: a.id, name: a.title, desc: `Day ${a.day}${a.location ? ' · ' + a.location : ''}`, pos: [a.lat as number, a.lng as number] as [number, number], day: a.day })), [trip, day])
  if (loading && !trip?.members.length) return <Loading />
  if (!trip) return <NoTrip />
  const fail = (e: unknown) => showToast(e instanceof ApiError ? e.message : 'Something went wrong.')
  const days = Array.from(new Set(trip.activities.map(a => a.day))).sort((a, b) => a - b)
  const search = async () => { if (q.trim().length < 2) return; setSearching(true); try { setHits(await geocode(q.trim())) } catch (e) { fail(e) } finally { setSearching(false) } }
  const addPlace = async (h: GeocodeHit) => {
    const d = day === 'all' ? 1 : day
    if (await mutate(() => addActivity(trip.id, { day: d, title: h.display_name.split(',')[0], location: h.display_name, start: '', end: '', cost: 0, category: 'Sightseeing', lat: h.latitude, lng: h.longitude }))) { setHits([]); setQ(''); setRoute(null) }
  }
  const directions = async () => {
    if (stops.length < 2) return showToast('Add at least two located stops first.')
    setBusy(true); try { setRoute(await roadRoute(stops.map(s => s.pos))) } catch (e) { setRoute(null); fail(e) } finally { setBusy(false) }
  }
  const optimise = async () => {
    if (day === 'all' || stops.length < 3) return showToast('Pick a single day with at least 3 located stops.')
    const ordered = nearestOrder(stops)
    if (await mutate(() => reorderActivities(trip.id, ordered.map((s, i) => ({ id: s.id, day: day as number, order: i }))))) setRoute(null)
  }
  const save = async () => { if (!route) return; setBusy(true); try { await saveRoute(trip.id, day === 'all' ? 1 : day, `Day ${day === 'all' ? 1 : day} route`, stops.map(s => s.pos)); showToast('Route saved to this trip.') } catch (e) { fail(e) } finally { setBusy(false) } }
  const stale = saved.filter(r => r.is_stale && (day === 'all' || r.day_number === day))
  const recalc = async (r: SavedRoute) => { setBusy(true); try { await refreshRoute(trip.id, r.day_number, r.travel_mode ?? 'driving'); setSaved(await listRoutes(trip.id)); setRoute(null) } catch (e) { fail(e) } finally { setBusy(false) } }
  const clicked = async (lat: number, lng: number) => { if (!canEdit) return; try { const h = await reverseGeocode(lat, lng); setHits([h]) } catch (e) { fail(e) } }
  const line = route ? route.geojson.coordinates.map(([lng, lat]) => [lat, lng] as [number, number]) : null
  return (
    <div className="space-y-4"><TripHeader trip={trip} active="Map"><Link href={`/trips/${trip.id}`} className="btn-ghost">Back to Itinerary</Link></TripHeader>
      <div className="grid h-[580px] grid-cols-[340px_1fr] gap-4">
        <aside className="card flex flex-col gap-2 overflow-auto p-4">
          {canEdit && <div className="flex gap-2"><input className="input" placeholder="Search a place" value={q} onChange={e => setQ(e.target.value)} onKeyDown={e => e.key === 'Enter' && search()} />
            <button className="btn-primary px-3" aria-label="Search" disabled={searching} onClick={search}><Search size={16} /></button></div>}
          {stale.map(r => <div key={r.id} className="rounded-xl bg-warn/15 p-2 text-xs">Day {r.day_number}'s saved route is out of date because the itinerary changed. <button className="font-medium text-brand-900 underline" disabled={busy} onClick={() => recalc(r)}>Recalculate</button></div>)}
          {hits.map(h => <button key={`${h.latitude},${h.longitude}`} className="rounded-xl border border-line p-2 text-left text-xs hover:bg-brand-50" onClick={() => addPlace(h)}>+ {h.display_name}<br /><span className="text-muted">Add to {day === 'all' ? 'Day 1' : `Day ${day}`}</span></button>)}
          <select className="input" value={day} onChange={e => { setDay(e.target.value === 'all' ? 'all' : Number(e.target.value)); setRoute(null) }}><option value="all">All days</option>{days.map(d => <option key={d} value={d}>Day {d}</option>)}</select>
          <div className="flex gap-2"><button className="btn-primary flex-1" disabled={busy} onClick={directions}><Route size={15} />Directions</button>
            {canEdit && <button className="btn-ghost flex-1" onClick={optimise}><Wand2 size={15} />Suggest order</button>}</div>
          {stops.length === 0 && <p className="text-sm text-muted">No located stops yet. Search for a place, or click the map, to add it to your itinerary.</p>}
          {stops.map((s, i) => <div key={s.id} className="cursor-pointer rounded-xl border border-line p-3 hover:bg-brand-50" onClick={() => setFocus(s.pos)}>
            <div className="flex justify-between"><p className="text-sm font-medium">{i + 1}. {s.name}</p>{canEdit && <button aria-label="Remove" className="text-muted hover:text-bad" onClick={e => { e.stopPropagation(); confirm(`Remove ${s.name} from the itinerary?`) && mutate(() => deleteActivity(s.id)).then(() => setRoute(null)) }}><Trash2 size={14} /></button>}</div>
            <p className="text-xs text-muted">{s.desc}</p>{route && route.legs[i - 1] && <p className="text-xs text-brand-900">{(route.legs[i - 1].distance_meters / 1000).toFixed(1)} km · {Math.round(route.legs[i - 1].duration_seconds / 60)} min from previous (by road)</p>}</div>)}
          <div className="mt-auto space-y-1 text-xs text-muted">
            {route ? <><p className="font-medium text-ink">Road route via {route.source.toUpperCase()}: {(route.distance_meters / 1000).toFixed(1)} km, about {Math.round(route.duration_seconds / 60)} min driving.</p>
              {canEdit && <button className="btn-ghost h-8 w-full" disabled={busy} onClick={save}>Save this route to the trip</button>}</>
              : <p>No road route calculated yet. Markers show real locations; press Directions for actual driving distance and time.</p>}
            <p>&ldquo;Suggest order&rdquo; uses straight-line distance only.</p></div></aside>
        <div className="card overflow-hidden"><MapView stops={stops} focus={focus} route={line} onMapClick={clicked} /></div></div></div>
  )
}
