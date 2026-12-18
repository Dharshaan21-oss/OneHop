'use client'
import Link from 'next/link'
import { useParams } from 'next/navigation'
import { useEffect, useState } from 'react'
import { ArrowLeft, Heart } from 'lucide-react'
import { Img } from '@/components/ui/Img'
import { getDestination } from '@/services/destination.service'
import { addActivity, updateTrip } from '@/services/trip.service'
import { useApp } from '@/providers/AppProvider'
import { inr } from '@/lib/expenses'
import type { Destination } from '@/types'
export default function DestinationPage() {
  const { id } = useParams<{ id: string }>(); const { saved, toggleSaved, trips, mutate } = useApp()
  const [d, setD] = useState<Destination | null | undefined>(undefined); const [tid, setTid] = useState(''); const [msg, setMsg] = useState('')
  useEffect(() => { getDestination(id).then(setD) }, [id])
  if (d === undefined) return <p className="text-muted">Loading…</p>
  if (!d) return <div className="card p-10 text-center"><p className="mb-4 font-semibold">Destination not found</p><Link href="/explore" className="btn-primary">Back to Explore</Link></div>
  const editable = trips.filter(t => t.role !== 'Viewer' && t.status !== 'Cancelled')
  const addToTrip = async () => {
  const t = editable.find(x => x.id === tid)
  if (!t) return setMsg('Choose a trip first.')

  if (t.destinationId && t.destinationId !== d.uuid) {
    return setMsg(`This trip is already linked to ${t.destination}. Change its destination first.`)
  }

  const ok = await mutate(t.id, async () => {
    if (!t.destinationId) {
      await updateTrip(t.id, { destinationId: d.uuid })
    }

    await addActivity(t.id, {
      day: 1,
      title: `Visit ${d.name}`,
      location: d.country,
      start: '10:00',
      end: '12:00',
      cost: 0,
      category: 'Sightseeing',
      lat: d.lat,
      lng: d.lng,
    })
  })

  setMsg(ok ? `Added to ${t.name}.` : '')
}
  return (
    <div className="space-y-6"><Link href="/explore" className="btn-ghost w-fit"><ArrowLeft size={16} />Back to Explore</Link>
      <Img src={d.img} alt={d.name} className="h-72 w-full rounded-2xl" />
      <div className="grid grid-cols-[1fr_320px] gap-6">
        <div className="space-y-3"><h1 className="text-3xl font-bold">{d.name}, {d.country}</h1><p className="text-muted">{d.rating ? `★ ${d.rating} · ` : ''}{d.category}</p><p>{d.desc}</p>
          <div className="card p-5 text-sm"><p className="font-semibold">Travel tips</p><p className="text-muted">Book stays early in peak season, carry cash for small vendors and keep one flexible day in your itinerary.</p></div></div>
        <aside className="card h-fit space-y-3 p-5"><p className="text-sm text-muted">Estimated budget (editorial estimate, per person)</p><p className="text-2xl font-bold">{inr(d.budget)}</p><p className="text-sm">Popularity {d.popularity}/100</p>
          <button className="btn-ghost w-full" onClick={() => toggleSaved(d.id)}><Heart size={16} className={saved.includes(d.id) ? 'fill-bad text-bad' : ''} />{saved.includes(d.id) ? 'Saved' : 'Add to Favourites'}</button>
          <select className="input" value={tid} onChange={e => setTid(e.target.value)}><option value="">Select a trip</option>{editable.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}</select>
          <button className="btn-primary w-full" onClick={addToTrip}>Add to Trip</button>{msg && <p className="text-sm text-ok">{msg}</p>}</aside></div></div>
  )
}
