'use client'
import { useEffect, useMemo, useState } from 'react'
import clsx from 'clsx'
import Link from 'next/link'
import { Heart, Search, Star } from 'lucide-react'
import { Img } from '@/components/ui/Img'
import { listDestinations } from '@/services/destination.service'
import { useApp } from '@/providers/AppProvider'
import { inr } from '@/lib/expenses'
import type { Destination } from '@/types'
const cats = ['All', 'Beaches', 'Mountains', 'Nature', 'Cities']
const sorts = { popular: 'Popular', rating: 'Highest rated', budget: 'Budget friendly' } as const
export default function Explore() {
  const [all, setAll] = useState<Destination[]>([])
  const [q, setQ] = useState(''); const [cat, setCat] = useState('All'); const [sort, setSort] = useState<keyof typeof sorts>('popular')
  const { saved, toggleSaved } = useApp(); const favs = new Set(saved)
  useEffect(() => { listDestinations().then(setAll).catch(() => setAll([])) }, [])
  const shown = useMemo(() => all
    .filter(d => (cat === 'All' || d.category === cat) && `${d.name} ${d.country}`.toLowerCase().includes(q.toLowerCase()))
    .sort((a, b) => sort === 'popular' ? b.popularity - a.popularity : sort === 'rating' ? (b.rating ?? 0) - (a.rating ?? 0) : a.budget - b.budget), [all, q, cat, sort])
  const toggle = toggleSaved
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Discover Your Next Adventure</h1>
      <div className="flex gap-3">
        <div className="relative flex-1"><Search size={16} className="absolute left-3 top-3 text-muted" />
          <input className="input pl-9" placeholder="Search destinations, cities or attractions" value={q} onChange={e => setQ(e.target.value)} /></div>
        <select className="input w-48" value={sort} onChange={e => setSort(e.target.value as keyof typeof sorts)}>
          {Object.entries(sorts).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
      </div>
      <div className="flex gap-2">{cats.map(c => (
        <button key={c} onClick={() => setCat(c)} className={clsx('rounded-full border px-4 py-1.5 text-sm', cat === c ? 'border-brand-500 bg-brand-500 text-white' : 'border-line bg-white text-muted hover:bg-brand-50')}>{c}</button>))}</div>
      {shown.length === 0 && <div className="card p-10 text-center text-muted">No destinations match. Try a different search or category.</div>}
      <div className="grid grid-cols-3 gap-6">
        {shown.map(d => (
          <article key={d.id} className="card overflow-hidden">
            <div className="relative"><Img src={d.img} alt={d.name} className="h-48 w-full" />
              <button aria-label="Favourite" onClick={() => toggle(d.id)} className="absolute right-3 top-3 grid h-9 w-9 place-items-center rounded-full bg-white shadow">
                <Heart size={17} className={favs.has(d.id) ? 'fill-bad text-bad' : 'text-muted'} /></button></div>
            <div className="space-y-2 p-4">
              <div className="flex justify-between"><div><p className="font-semibold">{d.name}</p><p className="text-sm text-muted">{d.country}</p></div>
                {d.rating ? <span className="flex items-center gap-1 text-sm"><Star size={14} className="fill-warn text-warn" />{d.rating}</span> : <span className="text-xs text-muted">No ratings yet</span>}</div>
              <p className="text-sm text-muted">{d.desc}</p>
              <p className="text-sm">From <b>{inr(d.budget)}</b> per person</p>
              <Link href={`/destinations/${d.id}`} className="btn-ghost w-full">View Details</Link>
            </div>
          </article>
        ))}
      </div>
    </div>
  )
}
