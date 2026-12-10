'use client'
import { useState } from 'react'
import { UserPlus } from 'lucide-react'
import { TripHeader, NoTrip, Loading } from '@/components/trips/TripTabs'
import { useTrip } from '@/hooks/useTrip'
import { changeMemberRole, inviteMember, removeMember } from '@/services/trip.service'
export default function Members() {
  const { trip, loading, isOwner, user, mutate } = useTrip(); const [open, setOpen] = useState(false); const [f, setF] = useState({ email: '', role: 'Editor' as 'Editor' | 'Viewer', message: '' }); const [err, setErr] = useState(''); const [copied, setCopied] = useState(false)
  if (loading && !trip?.members.length) return <Loading />
  if (!trip) return <NoTrip />
  const invite = async () => {
    if (!/^\S+@\S+\.\S+$/.test(f.email)) return setErr('Enter a valid email address.')
    if (await mutate(() => inviteMember(trip.id, f.email.trim(), f.role, f.message))) { setOpen(false); setF({ email: '', role: 'Editor', message: '' }); setErr('') }
  }
  const pending = trip.members.filter(m => m.status === 'Pending').length
  return (
    <div className="space-y-6"><TripHeader trip={trip} active="Members">{isOwner && <button className="btn-primary" onClick={() => setOpen(true)}><UserPlus size={16} />Invite Members</button>}</TripHeader>
      <p className="text-sm text-muted">{trip.memberCount} members · {pending} pending. Invited people can see the trip only after they accept.</p>
      <div className="card divide-y divide-line">{trip.members.map(m => (
        <div key={m.rowId} className="flex items-center gap-4 p-4"><span className="grid h-10 w-10 place-items-center rounded-full bg-brand-100 font-semibold text-brand-900">{m.name[0].toUpperCase()}</span>
          <div className="flex-1"><p className="font-medium">{m.name}{m.id === user?.id ? ' (you)' : ''}</p><p className="text-sm text-muted">{m.email ?? ''}</p></div>
          <span className={`rounded-full px-2 py-0.5 text-xs ${m.status === 'Pending' ? 'bg-warn/20' : 'bg-ok/15'}`}>{m.status}</span>
          {isOwner && m.role !== 'Owner' ? <><select className="input w-28" value={m.role} onChange={e => mutate(() => changeMemberRole(trip.id, m.rowId, e.target.value as 'Editor' | 'Viewer'))}><option>Editor</option><option>Viewer</option></select>
            <button className="text-sm text-bad" onClick={() => confirm(`Remove ${m.name}?`) && mutate(() => removeMember(trip.id, m.rowId))}>Remove</button></>
            : <><span className="w-28 text-sm text-muted">{m.role}</span>{m.id === user?.id && m.role !== 'Owner' && <button className="text-sm text-bad" onClick={() => confirm('Leave this trip?') && mutate(() => removeMember(trip.id, m.rowId))}>Leave</button>}</>}</div>))}</div>
      {open && <div className="fixed inset-0 z-20 grid place-items-center bg-ink/40"><div className="card w-[420px] space-y-3 p-6"><h2 className="text-lg font-semibold">Invite a member</h2>
        <input className="input" placeholder="Email address" value={f.email} onChange={e => setF({ ...f, email: e.target.value })} />
        <select className="input" value={f.role} onChange={e => setF({ ...f, role: e.target.value as 'Editor' | 'Viewer' })}><option>Editor</option><option>Viewer</option></select>
        <textarea className="input h-16 py-2" placeholder="Optional message" value={f.message} onChange={e => setF({ ...f, message: e.target.value })} />
        {err && <p className="text-sm text-bad">{err}</p>}
        <p className="text-xs text-muted">Registered users get an in-app notification. Emails are not sent to non-users in this version.</p>
        <div className="flex justify-between"><button className="btn-ghost" onClick={() => { navigator.clipboard?.writeText(`${location.origin}/signup`); setCopied(true) }}>{copied ? 'Copied signup link' : 'Copy signup link'}</button>
          <div className="flex gap-2"><button className="btn-ghost" onClick={() => setOpen(false)}>Cancel</button><button className="btn-primary" onClick={invite}>Send invitation</button></div></div></div></div>}
    </div>
  )
}
