'use client'
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import { Suspense, useEffect, useState } from 'react'
import { Logo } from '@/components/ui/Logo'
import * as auth from '@/services/auth.service'
import { ApiError } from '@/services/api-client'
const msg = (e: unknown) => (e instanceof ApiError ? e.message : 'Something went wrong.')
function Inner({ kind }: { kind: 'forgot' | 'reset' | 'verify' }) {
  const token = useSearchParams().get('token') ?? ''
  const [v, setV] = useState(''); const [state, setState] = useState<'idle' | 'busy' | 'done' | 'error'>('idle'); const [err, setErr] = useState('')
  useEffect(() => { if (kind === 'verify' && token) { setState('busy'); auth.verifyEmail(token).then(() => setState('done')).catch(e => { setErr(msg(e)); setState('error') }) } }, [kind, token])
  const submit = async (ev: React.FormEvent) => {
    ev.preventDefault(); setState('busy'); setErr('')
    try { await (kind === 'forgot' ? auth.forgotPassword(v) : auth.resetPassword(token, v)); setState('done') } catch (e) { setErr(msg(e)); setState('error') }
  }
  const title = { forgot: 'Forgot your password?', reset: 'Choose a new password', verify: 'Verifying your email' }[kind]
  return (
    <div className="grid min-h-screen place-items-center p-6"><div className="card w-[420px] space-y-4 p-8"><Logo /><h1 className="text-xl font-bold">{title}</h1>
      {state === 'done' ? <p className="text-sm text-ok">{kind === 'forgot' ? 'If an account exists for that email, a reset link has been sent.' : kind === 'reset' ? 'Password updated. You can log in now.' : 'Email verified. Thank you!'}</p>
        : kind === 'verify' ? <p className="text-sm text-muted">{state === 'error' ? '' : token ? 'Please wait…' : 'This link is missing its token.'}</p>
        : <form onSubmit={submit} className="space-y-3"><input className="input" type={kind === 'forgot' ? 'email' : 'password'} placeholder={kind === 'forgot' ? 'Your email' : 'New password (8+ characters, letter and number)'} value={v} onChange={e => setV(e.target.value)} required />
          <button className="btn-primary w-full" disabled={state === 'busy'}>{kind === 'forgot' ? 'Send reset link' : 'Update password'}</button></form>}
      {err && <p role="alert" className="text-sm text-bad">{err}</p>}
      <Link href="/login" className="block text-center text-sm text-brand-500">Back to login</Link></div></div>
  )
}
export const AccountLinkPage = ({ kind }: { kind: 'forgot' | 'reset' | 'verify' }) => <Suspense><Inner kind={kind} /></Suspense>
