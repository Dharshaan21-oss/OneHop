'use client'
import { useState } from 'react'
import { X } from 'lucide-react'
import type { Trip } from '@/types'
import type { TripEdit } from '@/services/trip.service'

/** Edit trip details. Owners can also cancel/reopen or delete the trip. The server enforces who may do what. */
export function EditTripDialog({ trip, isOwner, onClose, onSave, onDelete }: { trip: Trip; isOwner: boolean; onClose: () => void; onSave: (e: TripEdit) => Promise<boolean>; onDelete: () => Promise<void> }) {
  const [f, setF] = useState({ name: trip.name, dest: trip.destination.split(',')[0], start: trip.start, end: trip.end, budget: String(trip.budget), desc: '' })
  const [err, setErr] = useState(''); const [busy, setBusy] = useState(false)
  const cancelled = trip.status === 'Cancelled'
  const save = async (extra: TripEdit = {}) => {
    if (!f.name.trim() || !f.dest.trim()) return setErr('Name and destination are required.')
    if (f.end < f.start) return setErr('End date must be on or after the start date.')
    if (!(Number(f.budget) >= 0)) return setErr('Enter a valid budget.')
    setBusy(true); setErr('')
    const ok = await onSave({ name: f.name.trim(), destinationName: f.dest.trim(), start: f.start, end: f.end, budget: Number(f.budget), description: f.desc.trim() || undefined, ...extra })
    setBusy(false); if (ok) onClose()
  }
  return (
    <div className="fixed inset-0 z-20 grid place-items-center bg-ink/40"><div className="card w-[480px] space-y-3 p-6">
      <div className="flex justify-between"><h2 className="text-lg font-semibold">Edit trip</h2><button aria-label="Close" onClick={onClose}><X size={18} /></button></div>
      <input className="input" placeholder="Trip name" value={f.name} onChange={e => setF({ ...f, name: e.target.value })} />
      <input className="input" placeholder="Destination" value={f.dest} onChange={e => setF({ ...f, dest: e.target.value })} />
      <div className="grid grid-cols-2 gap-3"><input className="input" type="date" value={f.start} onChange={e => setF({ ...f, start: e.target.value })} /><input className="input" type="date" value={f.end} onChange={e => setF({ ...f, end: e.target.value })} /></div>
      <input className="input" type="number" placeholder="Budget (₹)" value={f.budget} onChange={e => setF({ ...f, budget: e.target.value })} />
      <textarea className="input h-16 py-2" placeholder="Description (optional)" value={f.desc} onChange={e => setF({ ...f, desc: e.target.value })} />
      {err && <p className="text-sm text-bad">{err}</p>}
      <div className="flex items-center justify-between">
        {isOwner ? <div className="flex gap-3 text-sm"><button className="text-warn" disabled={busy} onClick={() => confirm(cancelled ? 'Reopen this trip?' : 'Cancel this trip? Members will be told.') && save({ status: cancelled ? 'upcoming' : 'cancelled' })}>{cancelled ? 'Reopen trip' : 'Cancel trip'}</button>
          <button className="text-bad" onClick={() => confirm(`Delete "${trip.name}" for everyone? This cannot be undone.`) && onDelete()}>Delete trip</button></div> : <span />}
        <div className="flex gap-2"><button className="btn-ghost" onClick={onClose}>Close</button><button className="btn-primary" disabled={busy} onClick={() => save()}>Save changes</button></div></div></div></div>
  )
}
