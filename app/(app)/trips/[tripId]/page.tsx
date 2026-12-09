'use client'
import { useRouter } from 'next/navigation'
import { useState } from 'react'
import { Pencil, Plus, Trash2, X } from 'lucide-react'
import { Img } from '@/components/ui/Img'
import { TripHeader, NoTrip, Loading } from '@/components/trips/TripTabs'
import { EditTripDialog } from '@/components/trips/EditTripDialog'
import { useTrip } from '@/hooks/useTrip'
import { useApp } from '@/providers/AppProvider'
import { addActivity, deleteActivity, updateActivity, updateTrip, type NewActivity } from '@/services/trip.service'
import { inr } from '@/lib/expenses'
import type { Activity } from '@/types'
const CATS = ['Sightseeing', 'Food', 'Transport', 'Activity', 'Stay']
export default function TripPage() {
  const { trip, loading, canEdit, isOwner, mutate } = useTrip(); const { removeTrip } = useApp(); const router = useRouter()
  const [extra, setExtra] = useState(1); const [form, setForm] = useState<Activity | 'new' | null>(null); const [editTrip, setEditTrip] = useState(false)
  if (loading && !trip?.members.length) return <Loading />
  if (!trip) return <NoTrip />
  const days = Math.max(extra, ...trip.activities.map(a => a.day))
  return (
    <div className="space-y-6">
      <div className="card flex overflow-hidden"><Img src={trip.img} alt={trip.destination} className="h-28 w-48" />
        <div className="flex flex-1 items-center justify-between p-6"><span className="text-sm text-muted">{trip.activities.length} activities · {trip.memberCount} travellers · budget {inr(trip.budget)} · {trip.status}</span>
          <div className="flex gap-2">{canEdit && <button className="btn-ghost" onClick={() => setEditTrip(true)}><Pencil size={15} />Edit Trip</button>}{canEdit && <button className="btn-primary" onClick={() => setForm('new')}><Plus size={16} />Add Activity</button>}</div></div></div>
      <TripHeader trip={trip} active="Itinerary" />
      {Array.from({ length: days }, (_, i) => i + 1).map(d => {
        const list = trip.activities.filter(a => a.day === d)
        return <section key={d}><h2 className="mb-3 font-semibold">Day {d}</h2><div className="space-y-2">
          {list.length === 0 && <div className="card p-4 text-sm text-muted">Nothing planned yet.{canEdit ? ' Add an activity for this day.' : ''}</div>}
          {list.map(a => <div key={a.id} className="card flex items-center justify-between p-4"><div><p className="font-medium">{a.title}</p><p className="text-sm text-muted">{a.start}{a.end ? ` – ${a.end}` : ''} · {a.location || 'No location'} · {a.category}</p></div>
            <div className="flex items-center gap-3"><b>{a.cost ? inr(a.cost) : 'Free'}</b>
              {canEdit && <><button aria-label="Edit activity" className="text-muted hover:text-brand-500" onClick={() => setForm(a)}><Pencil size={16} /></button>
                <button aria-label="Delete activity" className="text-muted hover:text-bad" onClick={() => confirm(`Delete "${a.title}"?`) && mutate(() => deleteActivity(a.id))}><Trash2 size={16} /></button></>}</div></div>)}</div></section>
      })}
      {canEdit && <button className="btn-ghost" onClick={() => setExtra(days + 1)}><Plus size={16} />Add Day</button>}
      {form && <ActivityForm days={days} initial={form === 'new' ? undefined : form} onClose={() => setForm(null)}
        onSave={async a => { if (await mutate(() => form === 'new' ? addActivity(trip.id, a) : updateActivity(form.id, a))) setForm(null) }} />}
      {editTrip && <EditTripDialog trip={trip} isOwner={isOwner} onClose={() => setEditTrip(false)} onSave={e => mutate(() => updateTrip(trip.id, e))}
        onDelete={async () => { if (await removeTrip(trip.id)) router.push('/trips') }} />}
    </div>
  )
}
function ActivityForm({ days, initial, onClose, onSave }: { days: number; initial?: Activity; onClose: () => void; onSave: (a: NewActivity) => Promise<void> }) {
  const [f, setF] = useState({ day: initial?.day ?? 1, title: initial?.title ?? '', location: initial?.location ?? '', start: initial?.start ?? '09:00', end: initial?.end ?? '10:00', cost: initial?.cost ? String(initial.cost) : '', category: initial?.category ?? 'Sightseeing' })
  const [err, setErr] = useState(''); const [busy, setBusy] = useState(false)
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value })
  const submit = async () => {
    if (!f.title.trim()) return setErr('Enter an activity name.')
    if (f.start && f.end && f.end <= f.start) return setErr('End time must be after the start time.')
    setBusy(true); await onSave({ day: Number(f.day), title: f.title.trim(), location: f.location.trim(), start: f.start, end: f.end, cost: Number(f.cost) || 0, category: f.category }); setBusy(false)
  }
  return (
    <div className="fixed inset-0 z-20 grid place-items-center bg-ink/40"><div className="card w-[460px] space-y-3 p-6">
      <div className="flex justify-between"><h2 className="text-lg font-semibold">{initial ? 'Edit activity' : 'Add activity'}</h2><button aria-label="Close" onClick={onClose}><X size={18} /></button></div>
      <input className="input" placeholder="Activity name" value={f.title} onChange={set('title')} /><input className="input" placeholder="Location" value={f.location} onChange={set('location')} />
      <div className="grid grid-cols-2 gap-3"><select className="input" value={f.day} onChange={set('day')}>{Array.from({ length: Math.max(days, f.day) }, (_, i) => <option key={i} value={i + 1}>Day {i + 1}</option>)}</select>
        <select className="input" value={f.category} onChange={set('category')}>{CATS.map(c => <option key={c}>{c}</option>)}</select>
        <input className="input" type="time" value={f.start} onChange={set('start')} /><input className="input" type="time" value={f.end} onChange={set('end')} /></div>
      <input className="input" type="number" placeholder="Estimated cost (₹)" value={f.cost} onChange={set('cost')} />
      {err && <p className="text-sm text-bad">{err}</p>}
      <div className="flex justify-end gap-2"><button className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn-primary" disabled={busy} onClick={submit}>{initial ? 'Save changes' : 'Add activity'}</button></div></div></div>
  )
}
