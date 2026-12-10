'use client'
import Link from 'next/link'
import { useRouter, useSearchParams } from 'next/navigation'
import { useEffect, useState } from 'react'
import { Eye, EyeOff } from 'lucide-react'
import { Logo } from '@/components/ui/Logo'
import { Img } from '@/components/ui/Img'
import { useApp } from '@/providers/AppProvider'
import { ApiError } from '@/services/api-client'
import { authProviders, googleLoginUrl } from '@/services/auth.service'
export function AuthForm({ mode }: { mode: 'login' | 'signup' }) {
  const router = useRouter(); const { login, signup, status } = useApp(); const isSignup = mode === 'signup'
  const [f, setF] = useState({ name: '', email: '', password: '', confirm: '', terms: false })
  const [show, setShow] = useState(false); const [busy, setBusy] = useState(false); const [e, setE] = useState<Record<string, string>>({}); const [formErr, setFormErr] = useState('')
  const [google, setGoogle] = useState(false); const params = useSearchParams()
  useEffect(() => { if (status === 'authed') router.replace('/dashboard') }, [status, router])
  useEffect(() => { authProviders().then(p => setGoogle(p.google)); if (params.get('error') === 'google_failed') setFormErr('Google sign-in did not complete. Please try again or use your email.') }, [params])
  const submit = async (ev: React.FormEvent) => {
    ev.preventDefault(); const x: Record<string, string> = {}
    if (isSignup && !f.name.trim()) x.name = 'Enter your full name.'
    if (!/^\S+@\S+\.\S+$/.test(f.email)) x.email = 'Enter a valid email address.'
    if (isSignup ? (f.password.length < 8 || !/[A-Za-z]/.test(f.password) || !/\d/.test(f.password)) : !f.password) x.password = isSignup ? 'Use 8+ characters with a letter and a number.' : 'Enter your password.'
    if (isSignup && f.confirm !== f.password) x.confirm = 'Passwords do not match.'
    if (isSignup && !f.terms) x.terms = 'Accept the terms to continue.'
    setE(x); setFormErr(''); if (Object.keys(x).length) return
    setBusy(true)
    try { await (isSignup ? signup(f.name.trim(), f.email, f.password) : login(f.email, f.password)) /* the effect above redirects once the session is ready */ }
    catch (err) { setFormErr(err instanceof ApiError ? err.message : 'Something went wrong.'); setBusy(false) }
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
          <h1 className="pt-4 text-2xl font-bold">{isSignup ? 'Create your account' : 'Welcome back'}</h1>
          {isSignup && field('name', 'Full name')}{field('email', 'Email', 'email')}{field('password', 'Password', 'password')}{isSignup && field('confirm', 'Confirm password', 'password')}
          {isSignup ? <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.terms} onChange={ev => setF({ ...f, terms: ev.target.checked })} />I agree to the terms and conditions</label>
            : <div className="flex justify-end text-sm"><Link className="text-brand-500" href="/forgot-password">Forgot password?</Link></div>}
          {e.terms && <p className="text-xs text-bad">{e.terms}</p>}
          {formErr && <p role="alert" className="rounded-xl bg-bad/10 px-3 py-2 text-sm text-bad">{formErr}</p>}
          <button className="btn-primary w-full" disabled={busy}>{busy ? 'Please wait…' : isSignup ? 'Create account' : 'Log in'}</button>
          <div className="flex items-center gap-3 text-xs text-muted"><span className="h-px flex-1 bg-line" />or<span className="h-px flex-1 bg-line" /></div>
          <button type="button" className="btn-ghost w-full" disabled={!google} title={google ? '' : 'Google sign-in is not configured on this server'} onClick={() => { window.location.href = googleLoginUrl() }}>Continue with Google{!google && ' (not configured)'}</button>
          <p className="text-center text-sm text-muted">{isSignup ? 'Already have an account?' : 'New to OneHop?'} <Link className="text-brand-500" href={isSignup ? '/login' : '/signup'}>{isSignup ? 'Log in' : 'Sign up'}</Link></p>
        </form></div>
      <Img src="https://images.unsplash.com/photo-1507525428034-b723cf961d3e?auto=format&fit=crop&w=1200&q=70" alt="Beach" className="h-full w-full" />
    </div>
  )
}
