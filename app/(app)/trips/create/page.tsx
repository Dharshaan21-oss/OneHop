'use client'
import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import clsx from 'clsx'
import { Minus, Plus } from 'lucide-react'
import { listDestinations } from '@/services/destination.service'
import { useApp } from '@/providers/AppProvider'
import { inr } from '@/lib/expenses'
import type { Destination } from '@/types'
const PREFS = ['Adventure', 'Relaxation', 'Food', 'Beaches', 'Mountains', 'Historical places', 'Nature']
const TYPES = ['Solo', 'Friends', 'Family', 'Couple']
export default function CreateTrip() {
  const router = useRouter(); const { createTrip } = useApp(); const [busy, setBusy] = useState(false)
  const [dests, setDests] = useState<Destination[]>([]); useEffect(() => { listDestinations().then(setDests).catch(() => setDests([])) }, [])
  const [f, setF] = useState({ name: '', from: '', dest: '', start: '', end: '', budget: '', n: 4, type: 'Friends', desc: '' })
  const [prefs, setPrefs] = useState<string[]>([]); const [err, setErr] = useState('')
  const submit = async () => {
    if (!f.name.trim() || !f.dest.trim()) return setErr('Enter a trip name and a destination.')
    if (!f.start || !f.end || f.end < f.start) return setErr('Choose a start date and an end date on or after it.')
    if (!(Number(f.budget) > 0)) return setErr('Enter an estimated budget greater than zero.')
    const d = dests.find(x => x.name.toLowerCase() === f.dest.trim().toLowerCase())
    setBusy(true); setErr('')
    const t = await createTrip({ name: f.name.trim(), destinationName: d ? d.name : f.dest.trim(), destinationId: d?.uuid, country: d?.country, cover: d?.img || undefined,
      start: f.start, end: f.end, budget: Number(f.budget), description: f.desc.trim() || undefined })
    setBusy(false)
    if (t) router.push(`/trips/${t.id}`)
  }
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setF({ ...f, [k]: e.target.value })
  return (
    <div className="space-y-6"><h1 className="text-2xl font-bold">Create a trip</h1>
      <div className="grid grid-cols-[1fr_320px] gap-6">
        <div className="card space-y-4 p-6">
          <input className="input" placeholder="Trip name (e.g. Goa Summer Trip)" value={f.name} onChange={set('name')} />
          <div className="grid grid-cols-2 gap-3"><input className="input" placeholder="Starting location" value={f.from} onChange={set('from')} />
            <input className="input" list="dests" placeholder="Destination" value={f.dest} onChange={set('dest')} /><datalist id="dests">{dests.map(d => <option key={d.id} value={d.name} />)}</datalist>
            <input className="input" type="date" value={f.start} onChange={set('start')} /><input className="input" type="date" value={f.end} onChange={set('end')} /></div>
          <input className="input" type="number" placeholder="Estimated total budget (₹)" value={f.budget} onChange={set('budget')} />
          <div className="flex items-center gap-3 text-sm">Expected travellers <span className="text-xs text-muted">(planning only: invite real members after creating the trip)</span>
            <button className="btn-ghost h-8 px-2" onClick={() => setF({ ...f, n: Math.max(1, f.n - 1) })}><Minus size={14} /></button><b>{f.n}</b>
            <button className="btn-ghost h-8 px-2" onClick={() => setF({ ...f, n: Math.min(12, f.n + 1) })}><Plus size={14} /></button></div>
          <div className="flex gap-2">{TYPES.map(t => <button key={t} onClick={() => setF({ ...f, type: t })} className={clsx('rounded-full border px-4 py-1.5 text-sm', f.type === t ? 'border-brand-500 bg-brand-500 text-white' : 'border-line')}>{t}</button>)}</div>
          <div className="grid grid-cols-4 gap-2">{PREFS.map(p => <button key={p} onClick={() => setPrefs(s => s.includes(p) ? s.filter(x => x !== p) : [...s, p])}
            className={clsx('rounded-xl border p-3 text-sm', prefs.includes(p) ? 'border-brand-500 bg-brand-100 text-brand-900' : 'border-line hover:bg-brand-50')}>{p}</button>)}</div>
          <textarea className="input h-20 py-2" placeholder="Description (optional)" value={f.desc} onChange={set('desc')} />
          {err && <p className="text-sm text-bad">{err}</p>}
          <div className="flex justify-end gap-2"><Link href="/dashboard" className="btn-ghost">Cancel</Link><button className="btn-primary" disabled={busy} onClick={submit}>{busy ? 'Creating…' : 'Create trip'}</button></div>
        </div>
        <aside className="card h-fit space-y-2 p-5 text-sm"><p className="font-semibold">Trip summary</p>
          <p>{f.name || 'Untitled trip'}</p><p className="text-muted">{f.from || 'Start'} → {f.dest || 'Destination'}</p>
          <p className="text-muted">{f.start || '—'} to {f.end || '—'}</p><p>{f.n} travellers · {f.type}</p><p>Budget {f.budget ? inr(Number(f.budget)) : '—'}</p>
          <p className="text-muted">{prefs.join(', ') || 'No preferences selected'}</p></aside>
      </div></div>
  )
}
