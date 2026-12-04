'use client'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import clsx from 'clsx'
import { LayoutDashboard, Compass, Sparkles, Briefcase, Heart, Bell, User, Wallet } from 'lucide-react'
import { useApp } from '@/providers/AppProvider'
import { Logo } from '@/components/ui/Logo'
const nav = [
  { href: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { href: '/explore', label: 'Explore', icon: Compass },
  { href: '/recommendations', label: 'Recommendations', icon: Sparkles },
  { href: '/trips', label: 'My Trips', icon: Briefcase },
  { href: '/trips/goa-summer/expenses', label: 'Expenses', icon: Wallet },
  { href: '/saved', label: 'Saved Places', icon: Heart },
  { href: '/notifications', label: 'Notifications', icon: Bell },
  { href: '/profile', label: 'Profile', icon: User },
]
export function Sidebar() {
  const path = usePathname(); const unread = useApp().notes.filter(n => !n.read).length
  return (
    <aside className="fixed inset-y-0 left-0 w-60 border-r border-line bg-white p-4 flex flex-col gap-6">
      <Logo className="px-2 pt-1" />
      <nav className="flex flex-col gap-1">
        {nav.map(({ href, label, icon: I }) => (
          <Link key={href} href={href} className={clsx('flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors',
            path === href ? 'bg-brand-100 text-brand-900' : 'text-muted hover:bg-brand-50 hover:text-ink')}>
            <I size={18} /> {label}{label === 'Notifications' && unread > 0 && <span className="ml-auto rounded-full bg-brand-500 px-2 text-xs text-white">{unread}</span>}
          </Link>
        ))}
      </nav>
    </aside>
  )
}
