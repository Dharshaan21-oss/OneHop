import Link from 'next/link'
import { MapPin } from 'lucide-react'
export function Logo({ className = '' }: { className?: string }) {
  return (
    <Link href="/" className={`flex items-center gap-2 font-bold text-xl text-brand-900 ${className}`}>
      <span className="grid h-8 w-8 place-items-center rounded-xl bg-brand-500 text-white"><MapPin size={18} /></span>
      OneHop
    </Link>
  )
}
