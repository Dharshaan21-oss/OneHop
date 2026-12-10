'use client'
import Link from 'next/link'
import { useEffect, useState } from 'react'
import { Star } from 'lucide-react'
import { Img } from '@/components/ui/Img'
import { listDestinations } from '@/services/destination.service'
import type { Destination } from '@/types'
export function PopularDestinations() {
  const [d, setD] = useState<Destination[]>([])
  useEffect(() => { listDestinations().then(l => setD(l.slice(0, 3))).catch(() => setD([])) }, [])
  if (!d.length) return <p className="text-muted">Destinations will appear here once the server is running.</p>
  return <div className="grid grid-cols-3 gap-6">{d.map(x => (
    <Link key={x.id} href="/explore" className="card overflow-hidden transition-shadow hover:shadow-lg"><Img src={x.img} alt={x.name} className="h-48 w-full" />
      <div className="flex items-center justify-between p-4"><div><p className="font-semibold">{x.name}</p><p className="text-sm text-muted">{x.country}</p></div>
        {x.rating ? <span className="flex items-center gap-1 text-sm"><Star size={14} className="fill-warn text-warn" />{x.rating}</span> : <span className="text-xs text-muted">{x.category}</span>}</div></Link>))}</div>
}
