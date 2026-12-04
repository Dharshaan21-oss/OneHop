'use client'
import Link from 'next/link'
import { useEffect, useMemo, useState } from 'react'
import clsx from 'clsx'
import { Img } from '@/components/ui/Img'
import { listDestinations } from '@/services/destination.service'
import { recommend } from '@/services/recommendation.service'
import { useApp } from '@/providers/AppProvider'
import { inr } from '@/lib/expenses'
import type { Destination } from '@/types'
const CATS = ['Beaches', 'Mountains', 'Nature', 'Cities']
export default function Recommendations() {
  const { saved, toggleSaved } = useApp(); const [all, setAll] = useState<Destination[]>([]); const [prefs, setPrefs] = useState(['Beaches', 'Nature']); const [max, setMax] = useState(50000)
  useEffect(() => { listDestinations().then(setAll) }, [])
  const rows = useMemo(() => recommend(all, prefs, max, saved), [all, prefs, max, saved])
  return (
    <div className="space-y-6"><h1 className="text-2xl font-bold">Destinations You Might Love</h1>
      <div className="card flex flex-wrap items-center gap-4 p-5"><div className="flex gap-2">{CATS.map(c => <button key={c} onClick={() => setPrefs(p => p.includes(c) ? p.filter(x => x !== c) : [...p, c])} className={clsx('rounded-full border px-4 py-1.5 text-sm', prefs.includes(c) ? 'border-brand-500 bg-brand-500 text-white' : 'border-line')}>{c}</button>)}</div>
        <label className="ml-auto flex items-center gap-3 text-sm">Budget up to {inr(max)}<input type="range" min={10000} max={200000} step={5000} value={max} onChange={e => setMax(Number(e.target.value))} /></label></div>
      <p className="text-xs text-muted">Scores come from simple demo rules: matching interests, budget fit and saved places. No AI model is connected.</p>
      <div className="grid grid-cols-3 gap-6">{rows.map(({ d, score, reason }) => (
        <div key={d.id} className="card overflow-hidden"><Img src={d.img} alt={d.name} className="h-40 w-full" />
          <div className="space-y-2 p-4"><div className="flex justify-between"><p className="font-semibold">{d.name}, {d.country}</p><span className="rounded-full bg-brand-100 px-2 py-0.5 text-xs font-semibold text-brand-900">{score}% match</span></div>
            <p className="text-sm text-muted">{reason}</p><p className="text-sm">From {inr(d.budget)} · ★ {d.rating}</p>
            <div className="flex gap-2"><button className="btn-ghost flex-1" onClick={() => toggleSaved(d.id)}>{saved.includes(d.id) ? 'Saved' : 'Save'}</button><Link href={`/destinations/${d.id}`} className="btn-primary flex-1">View Details</Link></div></div></div>))}</div></div>
  )
}
