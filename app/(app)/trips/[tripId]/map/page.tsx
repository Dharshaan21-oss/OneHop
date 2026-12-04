'use client'
import dynamic from 'next/dynamic'
import Link from 'next/link'
import { useState } from 'react'
import { Trash2, Wand2 } from 'lucide-react'
import { TripHeader, NoTrip } from '@/components/trips/TripTabs'
import { useTrip } from '@/hooks/useTrip'
import { stopCatalogue } from '@/data/mock-data/extras'
import { km, optimise, total } from '@/lib/geo'
import type { Stop } from '@/components/maps/MapView'
const MapView = dynamic(() => import('@/components/maps/MapView'), { ssr: false, loading: () => <div className="grid h-full place-items-center text-muted">Loading map…</div> })
export default function MapPage() {
  const { trip } = useTrip(); const [stops, setStops] = useState<Stop[]>(stopCatalogue.slice(0, 4)); const [focus, setFocus] = useState<[number, number] | null>(null); const [add, setAdd] = useState('')
  if (!trip) return <NoTrip />
  const left = stopCatalogue.filter(c => !stops.some(s => s.id === c.id))
  return (
    <div className="space-y-4"><TripHeader trip={trip} active="Map"><Link href={`/trips/${trip.id}`} className="btn-ghost">Back to Itinerary</Link></TripHeader>
      <div className="grid h-[560px] grid-cols-[320px_1fr] gap-4">
        <aside className="card flex flex-col gap-2 overflow-auto p-4">
          <div className="flex gap-2"><select className="input" value={add} onChange={e => setAdd(e.target.value)}><option value="">Add location…</option>{left.map(l => <option key={l.id} value={l.id}>{l.name}</option>)}</select>
            <button className="btn-primary" onClick={() => { const c = left.find(l => l.id === add); if (c) { setStops(s => [...s, c]); setAdd('') } }}>Add</button></div>
          <button className="btn-ghost" onClick={() => setStops(optimise(stops))}><Wand2 size={15} />Optimise Route</button>
          {stops.map((s, i) => <div key={s.id} className="cursor-pointer rounded-xl border border-line p-3 hover:bg-brand-50" onClick={() => setFocus(s.pos)}>
            <div className="flex justify-between"><p className="text-sm font-medium">{i + 1}. {s.name}</p><button aria-label="Remove" className="text-muted hover:text-bad" onClick={e => { e.stopPropagation(); confirm(`Remove ${s.name}?`) && setStops(l => l.filter(x => x.id !== s.id)) }}><Trash2 size={14} /></button></div>
            <p className="text-xs text-muted">{s.desc}</p>{i > 0 && <p className="text-xs text-brand-900">{km(stops[i - 1].pos, s.pos).toFixed(1)} km from previous</p>}</div>)}
          <p className="mt-auto text-xs text-muted">Total {total(stops.map(s => s.pos)).toFixed(1)} km straight-line. Dashed lines are a demo, not real road directions.</p></aside>
        <div className="card overflow-hidden"><MapView stops={stops} focus={focus} /></div></div></div>
  )
}
