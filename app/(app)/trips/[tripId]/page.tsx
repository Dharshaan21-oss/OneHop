'use client'
import Link from 'next/link'
import { useParams } from 'next/navigation'
import { useState } from 'react'
import { Plus, Trash2, X } from 'lucide-react'
import { Img } from '@/components/ui/Img'
import { useApp } from '@/providers/AppProvider'
import { inr } from '@/lib/expenses'
import type { Activity } from '@/types'
const CATS = ['Sightseeing', 'Food', 'Transport', 'Activity', 'Stay']
const TABS = [['Itinerary', ''], ['Map', '/map'], ['Expenses', '/expenses'], ['Members', '/members'], ['Bookings', '/bookings']]
export default function TripPage() {
  const { tripId } = useParams<{ tripId: string }>(); const { trips, updateTrip } = useApp(); const trip = trips.find(t => t.id === tripId)
  const [extra, setExtra] = useState(1); const [open, setOpen] = useState(false)
  if (!trip) return <div className="card p-10 text-center"><p className="mb-4 font-semibold">Trip not found</p><Link href="/trips" className="btn-primary">Back to My Trips</Link></div>
  const days = Math.max(extra, ...trip.activities.map(a => a.day))
  const add = (a: Activity) => { updateTrip(trip.id, t => ({ ...t, activities: [...t.activities, a] })); setOpen(false) }
  const del = (a: Activity) => confirm(`Delete "${a.title}"?`) && updateTrip(trip.id, t => ({ ...t, activities: t.activities.filter(x => x.id !== a.id) }))
  return (
    <div className="space-y-6">
      <div className="card flex overflow-hidden"><Img src={trip.img} alt={trip.destination} className="h-40 w-64" />
        <div className="flex flex-1 items-center justify-between p-6"><div><h1 className="text-2xl font-bold">{trip.name}</h1><p className="text-muted">{trip.destination} · {trip.dates} · {trip.members.length} travellers</p></div>
          <button className="btn-primary" onClick={() => setOpen(true)}><Plus size={16} />Add Activity</button></div></div>
      <div className="flex gap-2 border-b border-line">{TABS.map(([l, p]) => <Link key={l} href={`/trips/${trip.id}${p}`} className={`px-4 py-2 text-sm font-medium ${p === '' ? 'border-b-2 border-brand-500 text-brand-900' : 'text-muted hover:text-ink'}`}>{l}</Link>)}</div>
      {Array.from({ length: days }, (_, i) => i + 1).map(d => {
        const list = trip.activities.filter(a => a.day === d).sort((a, b) => a.start.localeCompare(b.start))
        return <section key={d}><h2 className="mb-3 font-semibold">Day {d}</h2><div className="space-y-2">
          {list.length === 0 && <div className="card p-4 text-sm text-muted">Nothing planned yet. Add an activity for this day.</div>}
          {list.map(a => <div key={a.id} className="card flex items-center justify-between p-4"><div><p className="font-medium">{a.title}</p><p className="text-sm text-muted">{a.start} – {a.end} · {a.location} · {a.category}</p></div>
            <div className="flex items-center gap-3"><b>{a.cost ? inr(a.cost) : 'Free'}</b><button aria-label="Delete activity" className="text-muted hover:text-bad" onClick={() => del(a)}><Trash2 size={16} /></button></div></div>)}</div></section>
      })}
      <button className="btn-ghost" onClick={() => setExtra(days + 1)}><Plus size={16} />Add Day</button>
      {open && <ActivityForm days={days} onClose={() => setOpen(false)} onSave={add} />}
    </div>
  )
}
function ActivityForm({ days, onClose, onSave }: { days: number; onClose: () => void; onSave: (a: Activity) => void }) {
  const [f, setF] = useState({ day: 1, title: '', location: '', start: '09:00', end: '10:00', cost: '', category: 'Sightseeing' }); const [err, setErr] = useState('')
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value })
  const submit = () => {
    if (!f.title.trim()) return setErr('Enter an activity name.')
    if (f.end <= f.start) return setErr('End time must be after the start time.')
    onSave({ id: crypto.randomUUID(), day: Number(f.day), title: f.title.trim(), location: f.location.trim(), start: f.start, end: f.end, cost: Number(f.cost) || 0, category: f.category })
  }
  return (
    <div className="fixed inset-0 z-20 grid place-items-center bg-ink/40"><div className="card w-[460px] space-y-3 p-6">
      <div className="flex justify-between"><h2 className="text-lg font-semibold">Add activity</h2><button aria-label="Close" onClick={onClose}><X size={18} /></button></div>
      <input className="input" placeholder="Activity name" value={f.title} onChange={set('title')} /><input className="input" placeholder="Location" value={f.location} onChange={set('location')} />
      <div className="grid grid-cols-2 gap-3"><select className="input" value={f.day} onChange={set('day')}>{Array.from({ length: days }, (_, i) => <option key={i} value={i + 1}>Day {i + 1}</option>)}</select>
        <select className="input" value={f.category} onChange={set('category')}>{CATS.map(c => <option key={c}>{c}</option>)}</select>
        <input className="input" type="time" value={f.start} onChange={set('start')} /><input className="input" type="time" value={f.end} onChange={set('end')} /></div>
      <input className="input" type="number" placeholder="Estimated cost (₹)" value={f.cost} onChange={set('cost')} />
      {err && <p className="text-sm text-bad">{err}</p>}
      <div className="flex justify-end gap-2"><button className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn-primary" onClick={submit}>Add activity</button></div></div></div>
  )
}
