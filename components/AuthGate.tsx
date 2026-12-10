'use client'
import { useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { useApp } from '@/providers/AppProvider'
export function AuthGate({ children }: { children: React.ReactNode }) {
  const { status, toast } = useApp(); const router = useRouter()
  useEffect(() => { if (status === 'anon') router.replace('/login') }, [status, router])
  if (status !== 'authed') return <div className="grid min-h-screen place-items-center text-muted">Loading…</div>
  return <>{children}{toast && <div role="alert" className="fixed bottom-6 right-6 z-50 max-w-sm rounded-xl bg-ink px-4 py-3 text-sm text-white shadow-card">{toast}</div>}</>
}
