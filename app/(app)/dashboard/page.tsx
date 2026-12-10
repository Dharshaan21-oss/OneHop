'use client'
import Link from 'next/link'
import { useEffect, useState } from 'react'
import { Plane, CheckCircle2, Heart, Wallet } from 'lucide-react'
import { Img } from '@/components/ui/Img'
import { useApp } from '@/providers/AppProvider'
import { listInvitations, respondInvitation, type Invitation } from '@/services/trip.service'
import { ApiError } from '@/services/api-client'
export default function Dashboard() {
  const { trips, tripsLoaded, saved, user, notes, refreshTrips, refreshNotes, showToast } = useApp()
  const [invites, setInvites] = useState<Invitation[]>([])
  // re-check invitations on load and whenever a live notification arrives
  useEffect(() => { listInvitations().then(setInvites).catch(() => setInvites([])) }, [notes.length])
  const respond = async (i: Invitation, accept: boolean) => {
    try { await respondInvitation(i.id, accept); setInvites(l => l.filter(x => x.id !== i.id)); if (accept) await refreshTrips(); refreshNotes() }
    catch (e) { showToast(e instanceof ApiError ? e.message : 'Something went wrong.') }
  }
  const upcoming = trips.filter(t => t.status === 'Upcoming' || t.status === 'Ongoing')
  const stats = [[Plane, 'Upcoming trips', upcoming.length], [CheckCircle2, 'Completed trips', trips.filter(t => t.status === 'Completed').length], [Heart, 'Saved destinations', saved.length], [Wallet, 'Total trip budgets', '₹' + trips.reduce((s, t) => s + t.budget, 0).toLocaleString('en-IN')]] as const
  return (
    <div className="space-y-8">
      <div><h1 className="text-2xl font-bold">Welcome back, {user?.name.split(' ')[0] ?? 'Traveller'}!</h1><p className="text-muted">Here is what is coming up.</p></div>
      {invites.length > 0 && <section className="card border-brand-400 bg-brand-100 p-5"><p className="mb-3 font-semibold">Trip invitations</p>
        {invites.map(i => <div key={i.id} className="flex items-center justify-between py-1 text-sm"><span><b>{i.invited_by_name ?? 'Someone'}</b> invited you to <b>{i.trip_name}</b> as {i.role}</span>
          <span className="flex gap-2"><button className="btn-primary h-8" onClick={() => respond(i, true)}>Accept</button><button className="btn-ghost h-8" onClick={() => respond(i, false)}>Decline</button></span></div>)}</section>}
      <div className="grid grid-cols-4 gap-5">
        {stats.map(([I, l, v]) => (<div key={l} className="card p-5"><I size={20} className="mb-3 text-brand-500" /><p className="text-2xl font-bold">{v}</p><p className="text-sm text-muted">{l}</p></div>))}
      </div>
      <section>
        <div className="mb-4 flex items-center justify-between"><h2 className="text-lg font-semibold">Upcoming trips</h2><div className="flex gap-2"><Link href="/explore" className="btn-ghost">Explore destinations</Link><Link href="/trips/create" className="btn-primary">Create Trip</Link></div></div>
        {tripsLoaded && upcoming.length === 0 && <div className="card p-8 text-center text-muted">No upcoming trips yet. Create one to get started.</div>}
        <div className="grid grid-cols-2 gap-6">
          {upcoming.map(t => (
            <div key={t.id} className="card flex overflow-hidden">
              <Img src={t.img} alt={t.destination} className="h-36 w-40" />
              <div className="flex flex-1 flex-col justify-between p-4">
                <div><p className="font-semibold">{t.name}</p><p className="text-sm text-muted">{t.destination} · {t.dates}</p><p className="text-sm text-muted">{t.memberCount} travellers</p></div>
                <Link href={`/trips/${t.id}`} className="btn-ghost self-start">View Trip</Link>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
