'use client'
import { useRouter } from 'next/navigation'
import { useEffect } from 'react'
import { useApp } from '@/providers/AppProvider'
/** Google sends the browser back here. The server already set the HttpOnly session cookie; the provider restores the session from it. */
export default function GoogleCallback() {
  const { status } = useApp(); const router = useRouter()
  useEffect(() => { if (status === 'authed') router.replace('/dashboard'); if (status === 'anon') router.replace('/login?error=google_failed') }, [status, router])
  return <div className="grid min-h-screen place-items-center text-muted">Signing you in…</div>
}
