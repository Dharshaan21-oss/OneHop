'use client'
import Link from 'next/link'
import { useState } from 'react'
import clsx from 'clsx'
import { Trash2 } from 'lucide-react'
import { useApp } from '@/providers/AppProvider'
const CATS = ['All', 'Trips', 'Invitations', 'Expenses', 'Bookings', 'System']
export default function Notifications() {
  const { notes, markRead, markAll, markUnread, delNote } = useApp(); const [cat, setCat] = useState('All')
  const shown = notes.filter(n => cat === 'All' || n.cat === cat)
  return (
    <div className="space-y-6"><div className="flex items-center justify-between"><h1 className="text-2xl font-bold">Notifications</h1><button className="btn-ghost" onClick={markAll}>Mark all as read</button></div>
      <div className="flex gap-2">{CATS.map(c => <button key={c} onClick={() => setCat(c)} className={clsx('rounded-full border px-4 py-1.5 text-sm', cat === c ? 'border-brand-500 bg-brand-500 text-white' : 'border-line bg-white text-muted')}>{c}</button>)}</div>
      {shown.length === 0 && <div className="card p-10 text-center text-muted">You are all caught up.</div>}
      <div className="space-y-2">{shown.map(n => (
        <div key={n.id} className={clsx('card flex items-center gap-4 p-4', !n.read && 'border-brand-400 bg-brand-100/60')}>
          <Link href={n.href} onClick={() => markRead(n.id)} className="flex-1"><p className="font-medium">{n.title}</p><p className="text-sm text-muted">{n.desc} · {n.time} · {n.cat}</p></Link>
          {!n.read ? <button className="text-sm text-brand-500" onClick={() => markRead(n.id)}>Mark as read</button> : <button className="text-sm text-muted" onClick={() => markUnread(n.id)}>Mark unread</button>}
          <button aria-label="Delete" className="text-muted hover:text-bad" onClick={() => delNote(n.id)}><Trash2 size={16} /></button></div>))}</div></div>
  )
}
