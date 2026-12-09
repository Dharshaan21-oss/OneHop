'use client'
import { useMemo, useState } from 'react'
import { Pencil, Plus, Trash2, HandCoins, X } from 'lucide-react'
import { TripHeader, NoTrip, Loading } from '@/components/trips/TripTabs'
import { useTrip } from '@/hooks/useTrip'
import { addExpense, deleteExpense, updateExpense } from '@/services/trip.service'
import { balances, settle, inr } from '@/lib/expenses'
import type { Expense, Member } from '@/types'
const CATS = ['Food', 'Accommodation', 'Transport', 'Activities', 'Shopping', 'Other']
export default function Expenses() {
  const { trip, loading, user, canEdit, mutate } = useTrip()
  const [filter, setFilter] = useState('All'); const [open, setOpen] = useState<Expense | 'new' | null>(null); const [showSettle, setShowSettle] = useState(false)
  const people = useMemo(() => (trip?.members ?? []).filter(m => m.status === 'Accepted'), [trip])
  const list = trip?.expenses ?? []
  const bal = useMemo(() => balances(people, list), [people, list])
  if (loading && !trip?.members.length) return <Loading />
  if (!trip) return <NoTrip />
  const name = (id: string) => people.find(m => m.id === id)?.name ?? 'Former member'
  const total = list.reduce((s, e) => s + e.amount, 0)
  const me = bal.find(b => b.id === user?.id) ?? { paid: 0, share: 0, net: 0 }
  const shown = list.filter(e => filter === 'All' || e.category === filter)
  const cards = [['Total expenses', inr(total)], ['Your contribution', inr(me.paid)], ['Your share', inr(me.share)], [me.net >= 0 ? 'Others owe you' : 'You owe', inr(Math.abs(me.net))]]
  return (
    <div className="space-y-6">
      <TripHeader trip={trip} active="Expenses"><div className="flex gap-2"><button className="btn-ghost" onClick={() => setShowSettle(s => !s)}><HandCoins size={16} />Settle Up</button>
        {canEdit && <button className="btn-primary" onClick={() => setOpen('new')}><Plus size={16} />Add Expense</button>}</div></TripHeader>
      <p className="text-sm text-muted">{inr(total)} spent of {inr(trip.budget)} budget by {people.length} travellers</p>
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
                <p className="text-xs text-muted">Split between {e.split.map(name).join(', ')} · about {inr(e.amount / e.split.length)} each</p></div>
              <div className="flex items-center gap-3"><b>{inr(e.amount)}</b>
                {canEdit && (trip.role === 'Owner' || e.paidBy === user?.id) && <><button aria-label="Edit expense" className="text-muted hover:text-brand-500" onClick={() => setOpen(e)}><Pencil size={16} /></button>
                  <button aria-label="Delete expense" className="text-muted hover:text-bad" onClick={() => confirm(`Delete "${e.title}"?`) && mutate(() => deleteExpense(e.id))}><Trash2 size={16} /></button></>}</div>
            </div>))}
          {shown.length === 0 && <div className="card p-8 text-center text-muted">No expenses here yet.</div>}
        </section>
        <aside className="card h-fit p-5"><p className="mb-3 font-semibold">Group balances</p>
          {bal.map(b => (
            <div key={b.id} className="flex items-center justify-between border-t border-line py-3 first:border-0">
              <div><p className="text-sm font-medium">{b.name}</p><p className="text-xs text-muted">Paid {inr(b.paid)} · Share {inr(b.share)}</p></div>
              <b className={b.net > 0.5 ? 'text-ok' : b.net < -0.5 ? 'text-bad' : 'text-muted'}>{b.net > 0 ? '+' : ''}{inr(b.net)}</b>
            </div>))}</aside>
      </div>
      {open && <AddExpense people={people} me={user?.id ?? ''} initial={open === 'new' ? undefined : open} onClose={() => setOpen(null)}
        onSave={async e => { if (await mutate(() => open === 'new' ? addExpense(trip.id, e) : updateExpense(open.id, e))) setOpen(null) }} />}
    </div>
  )
}
function AddExpense({ people, me, initial, onClose, onSave }: { people: Member[]; me: string; initial?: Expense; onClose: () => void; onSave: (e: { title: string; amount: number; category: string; paidBy: string; split: string[] }) => Promise<void> }) {
  const [f, setF] = useState({ title: initial?.title ?? '', amount: initial ? String(initial.amount) : '', category: initial?.category ?? 'Food', paidBy: initial?.paidBy ?? me })
  const [split, setSplit] = useState<string[]>(initial ? initial.split : people.map(m => m.id)); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false)
  const submit = async () => {
    const amount = Number(f.amount)
    if (!f.title.trim()) return setErr('Enter an expense name.')
    if (!(amount > 0)) return setErr('Enter an amount greater than zero.')
    if (split.length === 0) return setErr('Choose at least one person to split with.')
    setBusy(true); await onSave({ title: f.title.trim(), amount, category: f.category, paidBy: f.paidBy, split }); setBusy(false)
  }
  return (
    <div className="fixed inset-0 z-20 grid place-items-center bg-ink/40">
      <div className="card w-[460px] space-y-3 p-6">
        <div className="flex justify-between"><h2 className="text-lg font-semibold">{initial ? 'Edit expense' : 'Add expense'}</h2><button aria-label="Close" onClick={onClose}><X size={18} /></button></div>
        <input className="input" placeholder="Expense name" value={f.title} onChange={e => setF({ ...f, title: e.target.value })} />
        <input className="input" type="number" placeholder="Amount (₹)" value={f.amount} onChange={e => setF({ ...f, amount: e.target.value })} />
        <div className="grid grid-cols-2 gap-3">
          <select className="input" value={f.category} onChange={e => setF({ ...f, category: e.target.value })}>{CATS.map(c => <option key={c}>{c}</option>)}</select>
          <select className="input" value={f.paidBy} onChange={e => setF({ ...f, paidBy: e.target.value })}>{people.map(m => <option key={m.id} value={m.id}>Paid by {m.name}</option>)}</select></div>
        <p className="text-xs text-muted">Split equally between:</p>
        <div className="flex flex-wrap gap-3 text-sm">{people.map(m => (
          <label key={m.id} className="flex items-center gap-1.5"><input type="checkbox" checked={split.includes(m.id)}
            onChange={() => setSplit(s => s.includes(m.id) ? s.filter(x => x !== m.id) : [...s, m.id])} />{m.name}</label>))}</div>
        {err && <p className="text-sm text-bad">{err}</p>}
        <div className="flex justify-end gap-2"><button className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn-primary" disabled={busy} onClick={submit}>Save expense</button></div>
      </div>
    </div>
  )
}
