'use client'
import { useState } from 'react'
import { UserPlus } from 'lucide-react'
import { TripHeader, NoTrip } from '@/components/trips/TripTabs'
import { useTrip } from '@/hooks/useTrip'
import type { Member } from '@/types'
export default function Members() {
  const { trip, updateTrip } = useTrip(); const [open, setOpen] = useState(false); const [f, setF] = useState({ email: '', role: 'Editor' as Member['role'] }); const [err, setErr] = useState('')
  if (!trip) return <NoTrip />
  const canEdit = trip.members.find(m => m.id === 'u1')?.role !== 'Viewer' // UI only; enforce on the backend later
  const set = (fn: (m: Member[]) => Member[]) => updateTrip(trip.id, t => ({ ...t, members: fn(t.members) }))
  const invite = () => {
    if (!/^\S+@\S+\.\S+$/.test(f.email)) return setErr('Enter a valid email address.')
    set(m => [...m, { id: crypto.randomUUID(), name: f.email.split('@')[0], email: f.email, role: f.role, status: 'Pending' }]); setOpen(false); setF({ email: '', role: 'Editor' }); setErr('')
  }
  return (
    <div className="space-y-6"><TripHeader trip={trip} active="Members">{canEdit && <button className="btn-primary" onClick={() => setOpen(true)}><UserPlus size={16} />Invite Members</button>}</TripHeader>
      <p className="text-sm text-muted">{trip.members.length} members · {trip.members.filter(m => m.status === 'Pending').length} pending</p>
      <div className="card divide-y divide-line">{trip.members.map(m => (
        <div key={m.id} className="flex items-center gap-4 p-4"><span className="grid h-10 w-10 place-items-center rounded-full bg-brand-100 font-semibold text-brand-900">{m.name[0].toUpperCase()}</span>
          <div className="flex-1"><p className="font-medium">{m.name}</p><p className="text-sm text-muted">{m.email ?? 'Joined'}</p></div>
          <span className={`rounded-full px-2 py-0.5 text-xs ${m.status === 'Pending' ? 'bg-warn/20' : 'bg-ok/15'}`}>{m.status ?? 'Accepted'}</span>
          {canEdit && m.role !== 'Owner' ? <><select className="input w-28" value={m.role} onChange={e => set(l => l.map(x => x.id === m.id ? { ...x, role: e.target.value as Member['role'] } : x))}><option>Editor</option><option>Viewer</option></select>
            <button className="text-sm text-bad" onClick={() => confirm(`Remove ${m.name}?`) && set(l => l.filter(x => x.id !== m.id))}>Remove</button></> : <span className="w-28 text-sm text-muted">{m.role}</span>}</div>))}</div>
      {open && <div className="fixed inset-0 z-20 grid place-items-center bg-ink/40"><div className="card w-[420px] space-y-3 p-6"><h2 className="text-lg font-semibold">Invite a member</h2>
        <input className="input" placeholder="Email address" value={f.email} onChange={e => setF({ ...f, email: e.target.value })} />
        <select className="input" value={f.role} onChange={e => setF({ ...f, role: e.target.value as Member['role'] })}><option>Editor</option><option>Viewer</option></select>
        {err && <p className="text-sm text-bad">{err}</p>}
        <div className="flex justify-between"><button className="btn-ghost" onClick={() => navigator.clipboard?.writeText(`https://onehop.demo/join/${trip.id}`)}>Copy link</button>
          <div className="flex gap-2"><button className="btn-ghost" onClick={() => setOpen(false)}>Cancel</button><button className="btn-primary" onClick={invite}>Send invitation</button></div></div></div></div>}
    </div>
  )
}
