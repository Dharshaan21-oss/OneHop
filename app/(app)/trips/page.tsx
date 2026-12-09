'use client'
import Link from 'next/link'
import { useState } from 'react'
import clsx from 'clsx'
import { Copy, Plus, Trash2 } from 'lucide-react'
import { Img } from '@/components/ui/Img'
import { useApp } from '@/providers/AppProvider'
import { inr } from '@/lib/expenses'
const TABS = ['All', 'Upcoming', 'Ongoing', 'Completed', 'Cancelled'] as const
export default function Trips() {
  const { trips, tripsLoaded, createTrip, removeTrip } = useApp(); const [tab, setTab] = useState<(typeof TABS)[number]>('All'); const [q, setQ] = useState('')
  const shown = trips.filter(t => (tab === 'All' || t.status === tab) && `${t.name} ${t.destination}`.toLowerCase().includes(q.toLowerCase()))
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between"><h1 className="text-2xl font-bold">My Trips</h1><Link href="/trips/create" className="btn-primary"><Plus size={16} />Create New Trip</Link></div>
      <div className="flex items-center gap-4"><div className="flex gap-2">{TABS.map(t => <button key={t} onClick={() => setTab(t)} className={clsx('rounded-full border px-4 py-1.5 text-sm', tab === t ? 'border-brand-500 bg-brand-500 text-white' : 'border-line bg-white text-muted')}>{t}</button>)}</div>
        <input className="input ml-auto w-64" placeholder="Search trips" value={q} onChange={e => setQ(e.target.value)} /></div>
      {!tripsLoaded && <p className="text-muted">Loading trips…</p>}
      {tripsLoaded && shown.length === 0 && <div className="card p-10 text-center"><p className="font-semibold">{tab === 'Completed' ? 'No trip history yet' : 'No trips here'}</p><p className="mb-4 text-sm text-muted">{tab === 'Completed' ? 'Finished trips will appear here.' : 'Plan a trip with friends to get started.'}</p><Link href="/trips/create" className="btn-primary">Create a trip</Link></div>}
      <div className="grid grid-cols-3 gap-6">{shown.map(t => (
        <div key={t.id} className="card overflow-hidden"><Img src={t.img} alt={t.destination} className="h-40 w-full" />
          <div className="space-y-1 p-4"><div className="flex justify-between"><p className="font-semibold">{t.name}</p><span className="rounded-full bg-brand-100 px-2 py-0.5 text-xs text-brand-900">{t.status}</span></div>
            <p className="text-sm text-muted">{t.destination} · {t.dates}</p><p className="text-sm">{t.memberCount} travellers · Budget {inr(t.budget)}</p>
            <div className="flex gap-2 pt-2"><Link href={`/trips/${t.id}`} className="btn-primary flex-1">View Trip</Link>
              <button aria-label="Duplicate" className="btn-ghost px-3" onClick={() => createTrip({ name: `${t.name} (copy)`, destinationName: t.destination.split(',')[0], destinationId: t.destinationId ?? undefined, cover: t.img, start: t.start, end: t.end, budget: t.budget })}><Copy size={15} /></button>
              {t.role === 'Owner' && <button aria-label="Delete" className="btn-ghost px-3 hover:text-bad" onClick={() => confirm(`Delete "${t.name}" for everyone?`) && removeTrip(t.id)}><Trash2 size={15} /></button>}</div></div></div>))}</div>
    </div>
  )
}
