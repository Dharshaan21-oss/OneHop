'use client'
import { useRouter } from 'next/navigation'
import { useEffect, useState } from 'react'
import { useApp } from '@/providers/AppProvider'
import { changePassword, getPrefs, logoutAll, resendVerification, savePrefs, updateProfile, type Prefs } from '@/services/auth.service'
import { ApiError } from '@/services/api-client'
const FLAGS: [keyof Prefs, string][] = [['trip_updates_enabled', 'Trip updates'], ['expense_alerts_enabled', 'Expense alerts'], ['invitations_enabled', 'Invitations'], ['booking_alerts_enabled', 'Booking alerts'], ['marketing_emails_enabled', 'Marketing emails']]
const err = (e: unknown) => (e instanceof ApiError ? e.message : 'Something went wrong.')
export default function Profile() {
  const { user, setUser, logout } = useApp(); const router = useRouter(); const [msg, setMsg] = useState('')
  const [f, setF] = useState({ name: user?.name ?? '', phone: user?.phone ?? '', country: user?.country ?? '', bio: user?.bio ?? '' })
  const [prefs, setPrefs] = useState<Prefs | null>(null); const [pw, setPw] = useState({ current: '', next: '' }); const [pwMsg, setPwMsg] = useState('')
  useEffect(() => { getPrefs().then(setPrefs).catch(() => {}) }, [])
  const save = async () => { if (!f.name.trim()) return setMsg('Name is required.'); try { setUser(await updateProfile(f)); setMsg('Changes saved.') } catch (e) { setMsg(err(e)) } }
  const flip = async (k: keyof Prefs) => { if (!prefs) return; const v = !prefs[k]; setPrefs({ ...prefs, [k]: v }); try { await savePrefs({ [k]: v }) } catch (e) { setPrefs(prefs); setMsg(err(e)) } }
  const changePw = async () => { try { await changePassword(pw.current, pw.next); setPw({ current: '', next: '' }); setPwMsg('Password updated.') } catch (e) { setPwMsg(err(e)) } }
  return (
    <div className="space-y-6"><h1 className="text-2xl font-bold">Profile & Settings</h1>
      <div className="grid grid-cols-2 gap-6">
        <section className="card space-y-3 p-6"><p className="font-semibold">Profile</p><p className="text-sm text-muted">{user?.email}{user?.verified ? ' · verified' : ' · not verified yet'}</p>
          {!user?.verified && <button className="btn-ghost h-8 w-fit" onClick={async () => { try { await resendVerification(); setMsg('Verification email requested. In development, open the file in backend/dev_outbox.') } catch (e) { setMsg(err(e)) } }}>Resend verification email</button>}
          <input className="input" placeholder="Full name" value={f.name} onChange={e => setF({ ...f, name: e.target.value })} /><input className="input" placeholder="Phone" value={f.phone} onChange={e => setF({ ...f, phone: e.target.value })} />
          <input className="input" placeholder="Country" value={f.country} onChange={e => setF({ ...f, country: e.target.value })} /><textarea className="input h-20 py-2" placeholder="Short bio" value={f.bio} onChange={e => setF({ ...f, bio: e.target.value })} />
          <div className="flex items-center gap-3"><button className="btn-primary" onClick={save}>Save changes</button>{msg && <span className="text-sm text-muted">{msg}</span>}</div></section>
        <div className="space-y-6">
          <section className="card space-y-3 p-6"><p className="font-semibold">Notification preferences</p>
            {FLAGS.map(([k, label]) => <label key={k} className="flex items-center justify-between text-sm">{label}<input type="checkbox" disabled={!prefs} checked={!!prefs?.[k]} onChange={() => flip(k)} /></label>)}</section>
          <section className="card space-y-3 p-6"><p className="font-semibold">Change password</p>
            <input className="input" type="password" placeholder="Current password" value={pw.current} onChange={e => setPw({ ...pw, current: e.target.value })} />
            <input className="input" type="password" placeholder="New password (8+ chars, letter and number)" value={pw.next} onChange={e => setPw({ ...pw, next: e.target.value })} />
            <div className="flex items-center gap-3"><button className="btn-ghost" onClick={changePw}>Update password</button>{pwMsg && <span className="text-sm text-muted">{pwMsg}</span>}</div></section>
          <div className="flex gap-3"><button className="btn-ghost text-bad" onClick={async () => { await logout(); router.push('/') }}>Log out</button>
            <button className="btn-ghost text-bad" onClick={async () => { if (confirm('Sign out on every device?')) { await logoutAll().catch(() => {}); await logout(); router.push('/') } }}>Log out everywhere</button></div></div></div></div>
  )
}
