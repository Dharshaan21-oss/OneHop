'use client'
import Link from 'next/link'
import { useEffect, useState } from 'react'
import clsx from 'clsx'
import { Img } from '@/components/ui/Img'
import { getRecommendations, type RecResult } from '@/services/recommendation.service'
import { getPrefs, savePrefs } from '@/services/auth.service'
import { listDestinations } from '@/services/destination.service'
import { useApp } from '@/providers/AppProvider'
import { ApiError } from '@/services/api-client'
import { inr } from '@/lib/expenses'
const CATS = ['Beaches', 'Mountains', 'Nature', 'Cities', 'Historical', 'Adventure', 'Food']
export default function Recommendations() {
  const { saved, toggleSaved, showToast } = useApp()
  const [res, setRes] = useState<RecResult | null>(null); const [prefs, setPrefs] = useState<string[]>([]); const [max, setMax] = useState(50000)
  const [travellers, setTravellers] = useState(1); const [start, setStart] = useState(''); const [end, setEnd] = useState(''); const [country, setCountry] = useState(''); const [minRating, setMinRating] = useState(0)
  const [strict, setStrict] = useState(true); const [countries, setCountries] = useState<string[]>([]); const [ready, setReady] = useState(false); const [busy, setBusy] = useState(false); const [showWhy, setShowWhy] = useState(false)
  useEffect(() => {
    getPrefs().then(p => { setPrefs(p.preferred_categories); if (p.default_budget) setMax(p.default_budget) }).catch(() => {}).finally(() => setReady(true))
    listDestinations().then(d => setCountries(Array.from(new Set(d.map(x => x.country))).sort())).catch(() => {})
  }, [])
  const badDates = !!start && !!end && end < start
  useEffect(() => { // re-rank (and store a run server-side) whenever the inputs change
    if (!ready || badDates) return
    setBusy(true)
    const t = setTimeout(() => getRecommendations({ categories: prefs, budget: max, travellers, start, end, country, minRating: minRating || undefined, strictBudget: strict })
      .then(setRes).catch(e => showToast(e instanceof ApiError ? e.message : 'Could not load recommendations.')).finally(() => setBusy(false)), 350)
    return () => clearTimeout(t)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [prefs, max, travellers, start, end, country, minRating, strict, ready])
  const days = start && end && !badDates ? Math.round((+new Date(end) - +new Date(start)) / 86400000) + 1 : null
  return (
    <div className="space-y-6"><h1 className="text-2xl font-bold">Destinations You Might Love</h1>
      <div className="card space-y-4 p-5">
        <div className="flex flex-wrap gap-2">{CATS.map(c => <button key={c} onClick={() => setPrefs(p => p.includes(c) ? p.filter(x => x !== c) : [...p, c])} className={clsx('rounded-full border px-4 py-1.5 text-sm', prefs.includes(c) ? 'border-brand-500 bg-brand-500 text-white' : 'border-line')}>{c}</button>)}</div>
        <div className="grid grid-cols-4 gap-4 text-sm">
          <label>Group budget: {inr(max)}<input className="w-full" type="range" min={10000} max={1000000} step={10000} value={max} onChange={e => setMax(Number(e.target.value))} /><span className="text-xs text-muted">{inr(max / travellers)} per person</span></label>
          <label>Travellers<input className="input" type="number" min={1} max={50} value={travellers} onChange={e => setTravellers(Math.max(1, Number(e.target.value) || 1))} /></label>
          <label>From<input className="input" type="date" value={start} onChange={e => setStart(e.target.value)} /></label>
          <label>To<input className="input" type="date" value={end} onChange={e => setEnd(e.target.value)} />{badDates && <span className="text-xs text-bad">End must be after start</span>}</label>
          <label>Country<select className="input" value={country} onChange={e => setCountry(e.target.value)}><option value="">Any</option>{countries.map(c => <option key={c}>{c}</option>)}</select></label>
          <label>Min rating<select className="input" value={minRating} onChange={e => setMinRating(Number(e.target.value))}><option value={0}>Any</option><option value={3}>3+</option><option value={4}>4+</option></select></label>
          <label className="flex items-end gap-2 pb-2"><input type="checkbox" checked={strict} onChange={e => setStrict(e.target.checked)} />Hide places far over budget</label>
          <button className="btn-ghost self-end" onClick={() => savePrefs({ preferred_categories: prefs, default_budget: max }).then(() => showToast('Saved as your travel preferences.')).catch(() => showToast('Could not save preferences.'))}>Save as my preferences</button></div>
        {days && <p className="text-xs text-muted">Trip length: {days} day{days > 1 ? 's' : ''}. Season and duration are matched where destination data exists.</p>}
      </div>
      <p className="text-xs text-muted">Scores come from transparent rules on the server (interests, budget per person, season, duration, popularity, your saved and past trips). No machine-learning model is connected.</p>
      {res?.message && <div className="card p-8 text-center text-muted">{res.message}</div>}
      <div className={clsx('grid grid-cols-3 gap-6', busy && 'opacity-60')}>{res?.items.map(({ d, score, reason, warnings }) => (
        <div key={d.id} className="card overflow-hidden"><Img src={d.img} alt={d.name} className="h-40 w-full" />
          <div className="space-y-2 p-4"><div className="flex justify-between"><p className="font-semibold">{d.name}, {d.country}</p><span className="rounded-full bg-brand-100 px-2 py-0.5 text-xs font-semibold text-brand-900">{score}% match</span></div>
            <p className="text-sm text-muted">{reason}</p>{warnings.slice(1).map(w => <p key={w} className="text-xs text-warn">Note: {w}</p>)}
            <p className="text-sm">From {inr(d.budget)} per person{d.rating ? ` · ★ ${d.rating}` : ''}</p>
            <div className="flex gap-2"><button className="btn-ghost flex-1" onClick={() => toggleSaved(d.id)}>{saved.includes(d.id) ? 'Saved' : 'Save'}</button><Link href={`/destinations/${d.id}`} className="btn-primary flex-1">View Details</Link></div></div></div>))}</div>
      {!!res?.excludedCount && <div className="text-sm"><button className="text-brand-500" onClick={() => setShowWhy(s => !s)}>{showWhy ? 'Hide' : 'Why were'} {res.excludedCount} destinations left out?</button>
        {showWhy && <ul className="card mt-2 space-y-1 p-4 text-muted">{res.excluded.map(x => <li key={x.name}><b className="text-ink">{x.name}</b>: {x.reason}</li>)}{res.excludedCount > res.excluded.length && <li>…and {res.excludedCount - res.excluded.length} more</li>}</ul>}</div>}</div>
  )
}
