'use client'
import { useRouter } from 'next/navigation'
import { useState } from 'react'
import { useApp } from '@/providers/AppProvider'
export default function Profile() {
  const { user, logout } = useApp(); const router = useRouter(); const [msg, setMsg] = useState('')
  const [f, setF] = useState({ name: user ?? 'Traveller', email: 'traveller@onehop.demo', phone: '+91 98765 43210', country: 'India', bio: 'Weekend trekker and beach person.' })
  const [sw, setSw] = useState<Record<string, boolean>>({ 'Trip updates': true, 'Expense alerts': true, 'Invitations': true, 'Marketing emails': false })
  const save = () => setMsg(!f.name.trim() ? 'Name is required.' : /^\S+@\S+\.\S+$/.test(f.email) ? 'Changes saved.' : 'Enter a valid email.')
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setF({ ...f, [k]: e.target.value })
  return (
    <div className="space-y-6"><h1 className="text-2xl font-bold">Profile & Settings</h1>
      <div className="grid grid-cols-2 gap-6">
        <section className="card space-y-3 p-6"><p className="font-semibold">Profile</p>
          {(['name', 'email', 'phone', 'country'] as const).map(k => <input key={k} className="input" placeholder={k} value={f[k]} onChange={set(k)} />)}
          <textarea className="input h-20 py-2" value={f.bio} onChange={set('bio')} /><div className="flex items-center gap-3"><button className="btn-primary" onClick={save}>Save changes</button>{msg && <span className="text-sm text-muted">{msg}</span>}</div></section>
        <section className="card space-y-3 p-6"><p className="font-semibold">Notification preferences</p>
          {Object.entries(sw).map(([k, v]) => <label key={k} className="flex items-center justify-between text-sm">{k}<input type="checkbox" checked={v} onChange={() => setSw({ ...sw, [k]: !v })} /></label>)}
          <button className="btn-ghost mt-4 text-bad" onClick={() => { logout(); router.push('/') }}>Log out</button></section></div></div>
  )
}
