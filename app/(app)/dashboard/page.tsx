'use client'
import Link from 'next/link'
import { useEffect, useState } from 'react'
import { Plane, CheckCircle2, Heart, Wallet } from 'lucide-react'
import { Img } from '@/components/ui/Img'
import { useApp } from '@/providers/AppProvider'
import { inr } from '@/lib/expenses'
import type { Trip } from '@/types'
export default function Dashboard() {
  const { trips, saved } = useApp()
  const spend = trips.reduce((s, t) => s + t.expenses.reduce((a, e) => a + e.amount, 0), 0)
  const stats = [[Plane, 'Upcoming trips', trips.filter(t => t.status === 'Upcoming').length], [CheckCircle2, 'Completed trips', trips.filter(t => t.status === 'Completed').length], [Heart, 'Saved destinations', saved.length], [Wallet, 'Total travel expenses', inr(spend)]] as const
  return (
    <div className="space-y-8">
      <div><h1 className="text-2xl font-bold">Welcome back, Traveller!</h1><p className="text-muted">Here is what is coming up.</p></div>
      <div className="grid grid-cols-4 gap-5">
        {stats.map(([I, l, v]) => (
          <div key={l} className="card p-5"><I size={20} className="mb-3 text-brand-500" /><p className="text-2xl font-bold">{v}</p><p className="text-sm text-muted">{l}</p></div>
        ))}
      </div>
      <section>
        <div className="mb-4 flex items-center justify-between"><h2 className="text-lg font-semibold">Upcoming trips</h2><div className="flex gap-2"><Link href="/explore" className="btn-ghost">Explore destinations</Link><Link href="/trips/create" className="btn-primary">Create Trip</Link></div></div>
        <div className="grid grid-cols-2 gap-6">
          {trips.map(t => (
            <div key={t.id} className="card flex overflow-hidden">
              <Img src={t.img} alt={t.destination} className="h-36 w-40" />
              <div className="flex flex-1 flex-col justify-between p-4">
                <div><p className="font-semibold">{t.name}</p><p className="text-sm text-muted">{t.destination} · {t.dates}</p><p className="text-sm text-muted">{t.members.length} travellers</p></div>
                <Link href={`/trips/${t.id}`} className="btn-ghost self-start">View Trip</Link>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
