'use client'
import { useState } from 'react'
import { ExternalLink, Plus, Trash2 } from 'lucide-react'
import { TripHeader, NoTrip } from '@/components/trips/TripTabs'
import { useTrip } from '@/hooks/useTrip'
import { inr } from '@/lib/expenses'
import type { Booking } from '@/types'
const CATS = ['Flights', 'Hotels', 'Transport', 'Activities', 'Other']
export default function Bookings() {
  const { trip, updateTrip } = useTrip(); const [cat, setCat] = useState('All'); const [open, setOpen] = useState(false); const [err, setErr] = useState('')
  const [f, setF] = useState({ title: '', category: 'Flights', provider: '', ref: '', amount: '', date: '', status: 'Confirmed', url: '' })
  if (!trip) return <NoTrip />
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value })
  const save = () => {
    if (!f.title.trim() || !f.provider.trim()) return setErr('Enter a title and a provider.')
    const b: Booking = { id: crypto.randomUUID(), title: f.title.trim(), category: f.category, provider: f.provider.trim(), ref: f.ref, amount: Number(f.amount) || 0, date: f.date, status: f.status as Booking['status'], url: f.url }
    updateTrip(trip.id, t => ({ ...t, bookings: [b, ...t.bookings] })); setOpen(false); setErr('')
  }
  const shown = trip.bookings.filter(b => cat === 'All' || b.category === cat)
  return (
    <div className="space-y-6"><TripHeader trip={trip} active="Bookings"><button className="btn-primary" onClick={() => setOpen(true)}><Plus size={16} />Add Booking</button></TripHeader>
      <select className="input w-48" value={cat} onChange={e => setCat(e.target.value)}><option>All</option>{CATS.map(c => <option key={c}>{c}</option>)}</select>
      {shown.length === 0 && <div className="card p-8 text-center text-muted">No bookings here yet. Add one to keep your references together.</div>}
      <div className="grid grid-cols-2 gap-4">{shown.map(b => (
        <div key={b.id} className="card space-y-1 p-4"><div className="flex justify-between"><p className="font-semibold">{b.title}</p><span className="rounded-full bg-brand-100 px-2 py-0.5 text-xs">{b.status}</span></div>
          <p className="text-sm text-muted">{b.category} · {b.provider} · Ref {b.ref || '—'}</p><p className="text-sm">{inr(b.amount)} · {b.date || 'No date'}</p>
          <div className="flex gap-3 pt-1 text-sm">{b.url && <a className="flex items-center gap-1 text-brand-500" href={b.url} target="_blank" rel="noreferrer"><ExternalLink size={14} />Open link</a>}
            <button className="ml-auto text-bad" aria-label="Delete booking" onClick={() => confirm(`Delete "${b.title}"?`) && updateTrip(trip.id, t => ({ ...t, bookings: t.bookings.filter(x => x.id !== b.id) }))}><Trash2 size={15} /></button></div></div>))}</div>
      {open && <div className="fixed inset-0 z-20 grid place-items-center bg-ink/40"><div className="card w-[460px] space-y-3 p-6"><h2 className="text-lg font-semibold">Add booking</h2>
        <input className="input" placeholder="Title" value={f.title} onChange={set('title')} /><input className="input" placeholder="Provider" value={f.provider} onChange={set('provider')} />
        <div className="grid grid-cols-2 gap-3"><select className="input" value={f.category} onChange={set('category')}>{CATS.map(c => <option key={c}>{c}</option>)}</select>
          <select className="input" value={f.status} onChange={set('status')}><option>Confirmed</option><option>Pending</option><option>Cancelled</option></select>
          <input className="input" placeholder="Reference" value={f.ref} onChange={set('ref')} /><input className="input" type="number" placeholder="Amount (₹)" value={f.amount} onChange={set('amount')} /></div>
        <input className="input" type="date" value={f.date} onChange={set('date')} /><input className="input" placeholder="External URL (optional)" value={f.url} onChange={set('url')} />
        {err && <p className="text-sm text-bad">{err}</p>}<div className="flex justify-end gap-2"><button className="btn-ghost" onClick={() => setOpen(false)}>Cancel</button><button className="btn-primary" onClick={save}>Save booking</button></div></div></div>}
    </div>
  )
}
