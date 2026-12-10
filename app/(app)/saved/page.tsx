'use client'
import Link from 'next/link'
import { useEffect, useState } from 'react'
import { Heart, LayoutGrid, List } from 'lucide-react'
import { Img } from '@/components/ui/Img'
import { listDestinations } from '@/services/destination.service'
import { useApp } from '@/providers/AppProvider'
import type { Destination } from '@/types'
export default function Saved() {
  const { saved, toggleSaved } = useApp(); const [all, setAll] = useState<Destination[]>([]); const [q, setQ] = useState(''); const [grid, setGrid] = useState(true)
  useEffect(() => { listDestinations().then(setAll) }, [])
  const shown = all.filter(d => saved.includes(d.id) && `${d.name} ${d.country} ${d.category}`.toLowerCase().includes(q.toLowerCase()))
  return (
    <div className="space-y-6"><div className="flex items-center justify-between"><h1 className="text-2xl font-bold">Your Travel Wishlist</h1>
      <div className="flex gap-2"><input className="input w-64" placeholder="Search saved places" value={q} onChange={e => setQ(e.target.value)} />
        <button className="btn-ghost px-3" aria-label="Toggle view" onClick={() => setGrid(g => !g)}>{grid ? <List size={16} /> : <LayoutGrid size={16} />}</button></div></div>
      {shown.length === 0 && <div className="card p-10 text-center"><p className="font-semibold">No saved places yet</p><p className="mb-4 text-sm text-muted">Tap the heart on any destination to save it here.</p><Link href="/explore" className="btn-primary">Explore destinations</Link></div>}
      <div className={grid ? 'grid grid-cols-3 gap-6' : 'space-y-3'}>{shown.map(d => (
        <div key={d.id} className={`card overflow-hidden ${grid ? '' : 'flex'}`}><Img src={d.img} alt={d.name} className={grid ? 'h-44 w-full' : 'h-28 w-40'} />
          <div className="flex-1 space-y-1 p-4"><p className="font-semibold">{d.name}, {d.country}</p><p className="text-sm text-muted">{d.category}{d.rating ? ` · ★ ${d.rating}` : ''}</p><p className="text-sm text-muted">{d.desc}</p>
            <button className="btn-ghost mt-2" onClick={() => toggleSaved(d.id)}><Heart size={15} className="fill-bad text-bad" />Remove</button></div></div>))}</div>
    </div>
  )
}
