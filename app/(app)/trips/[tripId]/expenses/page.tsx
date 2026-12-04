'use client'
import { useEffect, useMemo, useState } from 'react'
import { useParams } from 'next/navigation'
import { Plus, Trash2, HandCoins, X } from 'lucide-react'
import { useApp } from '@/providers/AppProvider'
import { balances, settle, inr } from '@/lib/expenses'
import type { Expense, Trip } from '@/types'
const CATS = ['Food', 'Accommodation', 'Transport', 'Activities', 'Shopping', 'Other']
const ME = 'u1'
export default function Expenses() {
  const { tripId } = useParams<{ tripId: string }>()
  const { trips, updateTrip } = useApp()
  const trip = trips.find(t => t.id === tripId) ?? null
  const list = trip?.expenses ?? []
  const setList = (fn: (l: Expense[]) => Expense[]) => { if (trip) updateTrip(trip.id, t => ({ ...t, expenses: fn(t.expenses) })) }
  const [filter, setFilter] = useState('All'); const [open, setOpen] = useState(false); const [showSettle, setShowSettle] = useState(false)
  const bal = useMemo(() => trip ? balances(trip.members, list) : [], [trip, list])
  if (!trip) return <p className="text-muted">Loading trip…</p>
  const name = (id: string) => trip.members.find(m => m.id === id)?.name ?? id
  const total = list.reduce((s, e) => s + e.amount, 0)
  const me = bal.find(b => b.id === ME)!
  const shown = list.filter(e => filter === 'All' || e.category === filter)
  const cards = [['Total expenses', inr(total)], ['Your contribution', inr(me.paid)], ['Your share', inr(me.share)],
    [me.net >= 0 ? 'Others owe you' : 'You owe', inr(Math.abs(me.net))]]
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div><h1 className="text-2xl font-bold">{trip.name} · Expenses</h1><p className="text-muted">{inr(total)} spent by {trip.members.length} travellers</p></div>
        <div className="flex gap-2"><button className="btn-ghost" onClick={() => setShowSettle(s => !s)}><HandCoins size={16} />Settle Up</button>
          <button className="btn-primary" onClick={() => setOpen(true)}><Plus size={16} />Add Expense</button></div>
      </div>
      <div className="grid grid-cols-4 gap-5">{cards.map(([l, v]) => <div key={l} className="card p-5"><p className="text-sm text-muted">{l}</p><p className="text-2xl font-bold">{v}</p></div>)}</div>
      {showSettle && (
        <div className="card border-brand-400 bg-brand-100 p-5"><p className="mb-2 font-semibold">Suggested payments</p>
          {settle(bal).length === 0 ? <p className="text-sm">Everyone is settled up.</p> :
            settle(bal).map((s, i) => <p key={i} className="text-sm"><b>{s.from}</b> pays <b>{s.to}</b> {inr(s.amount)}</p>)}</div>)}
      <div className="grid grid-cols-[1fr_360px] gap-6">
        <section className="space-y-3">
          <select className="input w-52" value={filter} onChange={e => setFilter(e.target.value)}><option>All</option>{CATS.map(c => <option key={c}>{c}</option>)}</select>
          {shown.map(e => (
            <div key={e.id} className="card flex items-center justify-between p-4">
              <div><p className="font-semibold">{e.title}</p>
                <p className="text-sm text-muted">{e.category} · Paid by {name(e.paidBy)} · {e.date}</p>
                <p className="text-xs text-muted">Split between {e.split.map(name).join(', ')} · {inr(e.amount / e.split.length)} each</p></div>
              <div className="flex items-center gap-3"><b>{inr(e.amount)}</b>
                <button aria-label="Delete expense" className="text-muted hover:text-bad" onClick={() => { if (confirm(`Delete "${e.title}"?`)) setList(l => l.filter(x => x.id !== e.id)) }}><Trash2 size={16} /></button></div>
            </div>))}
          {shown.length === 0 && <div className="card p-8 text-center text-muted">No expenses in this category yet.</div>}
        </section>
        <aside className="card h-fit p-5"><p className="mb-3 font-semibold">Group balances</p>
          {bal.map(b => (
            <div key={b.id} className="flex items-center justify-between border-t border-line py-3 first:border-0">
              <div><p className="text-sm font-medium">{b.name}</p><p className="text-xs text-muted">Paid {inr(b.paid)} · Share {inr(b.share)}</p></div>
              <b className={b.net > 0.5 ? 'text-ok' : b.net < -0.5 ? 'text-bad' : 'text-muted'}>{b.net > 0 ? '+' : ''}{inr(b.net)}</b>
            </div>))}</aside>
      </div>
      {open && <AddExpense trip={trip} onClose={() => setOpen(false)} onSave={e => { setList(l => [e, ...l]); setOpen(false) }} />}
    </div>
  )
}
function AddExpense({ trip, onClose, onSave }: { trip: Trip; onClose: () => void; onSave: (e: Expense) => void }) {
  const [f, setF] = useState({ title: '', amount: '', category: 'Food', paidBy: ME })
  const [split, setSplit] = useState<string[]>(trip.members.map(m => m.id)); const [err, setErr] = useState('')
  const submit = () => {
    const amount = Number(f.amount)
    if (!f.title.trim()) return setErr('Enter an expense name.')
    if (!(amount > 0)) return setErr('Enter an amount greater than zero.')
    if (split.length === 0) return setErr('Choose at least one person to split with.')
    onSave({ id: crypto.randomUUID(), title: f.title.trim(), amount, category: f.category, paidBy: f.paidBy, date: new Date().toISOString().slice(0, 10), split })
  }
  return (
    <div className="fixed inset-0 z-20 grid place-items-center bg-ink/40">
      <div className="card w-[460px] space-y-3 p-6">
        <div className="flex justify-between"><h2 className="text-lg font-semibold">Add expense</h2><button aria-label="Close" onClick={onClose}><X size={18} /></button></div>
        <input className="input" placeholder="Expense name" value={f.title} onChange={e => setF({ ...f, title: e.target.value })} />
        <input className="input" type="number" placeholder="Amount (₹)" value={f.amount} onChange={e => setF({ ...f, amount: e.target.value })} />
        <div className="grid grid-cols-2 gap-3">
          <select className="input" value={f.category} onChange={e => setF({ ...f, category: e.target.value })}>{CATS.map(c => <option key={c}>{c}</option>)}</select>
          <select className="input" value={f.paidBy} onChange={e => setF({ ...f, paidBy: e.target.value })}>{trip.members.map(m => <option key={m.id} value={m.id}>Paid by {m.name}</option>)}</select></div>
        <div className="flex flex-wrap gap-3 text-sm">{trip.members.map(m => (
          <label key={m.id} className="flex items-center gap-1.5"><input type="checkbox" checked={split.includes(m.id)}
            onChange={() => setSplit(s => s.includes(m.id) ? s.filter(x => x !== m.id) : [...s, m.id])} />{m.name}</label>))}</div>
        {err && <p className="text-sm text-bad">{err}</p>}
        <div className="flex justify-end gap-2"><button className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn-primary" onClick={submit}>Save expense</button></div>
      </div>
    </div>
  )
}
