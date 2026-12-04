'use client'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useState } from 'react'
import { Eye, EyeOff } from 'lucide-react'
import { Logo } from '@/components/ui/Logo'
import { Img } from '@/components/ui/Img'
import { useApp } from '@/providers/AppProvider'
export function AuthForm({ mode }: { mode: 'login' | 'signup' }) {
  const router = useRouter(); const { login } = useApp(); const signup = mode === 'signup'
  const [f, setF] = useState({ name: '', email: '', password: '', confirm: '', terms: false })
  const [show, setShow] = useState(false); const [busy, setBusy] = useState(false); const [e, setE] = useState<Record<string, string>>({})
  const submit = (ev: React.FormEvent) => {
    ev.preventDefault(); const x: Record<string, string> = {}
    if (signup && !f.name.trim()) x.name = 'Enter your full name.'
    if (!/^\S+@\S+\.\S+$/.test(f.email)) x.email = 'Enter a valid email address.'
    if (f.password.length < 6) x.password = 'Use at least 6 characters.'
    if (signup && f.confirm !== f.password) x.confirm = 'Passwords do not match.'
    if (signup && !f.terms) x.terms = 'Accept the terms to continue.'
    setE(x); if (Object.keys(x).length) return
    setBusy(true); setTimeout(() => { login(f.name.trim() || f.email.split('@')[0]); router.push('/dashboard') }, 700) // mock auth
  }
  const field = (k: 'name' | 'email' | 'password' | 'confirm', label: string, type = 'text') => (
    <label className="block text-sm font-medium">{label}
      <div className="relative mt-1"><input className="input" type={type === 'password' && show ? 'text' : type} value={f[k]} onChange={ev => setF({ ...f, [k]: ev.target.value })} />
        {k === 'password' && <button type="button" aria-label="Toggle password" className="absolute right-3 top-3 text-muted" onClick={() => setShow(s => !s)}>{show ? <EyeOff size={16} /> : <Eye size={16} />}</button>}</div>
      {e[k] && <span className="text-xs text-bad">{e[k]}</span>}</label>)
  return (
    <div className="grid min-h-screen grid-cols-2">
      <div className="flex items-center justify-center p-10">
        <form onSubmit={submit} className="w-[400px] space-y-4"><Logo />
          <h1 className="pt-4 text-2xl font-bold">{signup ? 'Create your account' : 'Welcome back'}</h1>
          {signup && field('name', 'Full name')}{field('email', 'Email', 'email')}{field('password', 'Password', 'password')}{signup && field('confirm', 'Confirm password', 'password')}
          {signup ? <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.terms} onChange={ev => setF({ ...f, terms: ev.target.checked })} />I agree to the terms and conditions</label>
            : <div className="flex justify-between text-sm"><label className="flex items-center gap-2"><input type="checkbox" />Remember me</label><a className="text-brand-500" href="#">Forgot password?</a></div>}
          {e.terms && <p className="text-xs text-bad">{e.terms}</p>}
          <button className="btn-primary w-full" disabled={busy}>{busy ? 'Please wait…' : signup ? 'Create account' : 'Log in'}</button>
          <p className="text-center text-sm text-muted">{signup ? 'Already have an account?' : 'New to OneHop?'} <Link className="text-brand-500" href={signup ? '/login' : '/signup'}>{signup ? 'Log in' : 'Sign up'}</Link></p>
        </form></div>
      <Img src="https://images.unsplash.com/photo-1507525428034-b723cf961d3e?auto=format&fit=crop&w=1200&q=70" alt="Beach" className="h-full w-full" />
    </div>
  )
}
