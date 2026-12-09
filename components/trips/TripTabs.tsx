import Link from 'next/link'
import type { Trip } from '@/types'
const TABS = [['Itinerary', ''], ['Map', '/map'], ['Expenses', '/expenses'], ['Members', '/members'], ['Bookings', '/bookings']]
export function TripHeader({ trip, active, children }: { trip: Trip; active: string; children?: React.ReactNode }) {
  return <div className="space-y-4"><div className="flex items-center justify-between"><div><h1 className="text-2xl font-bold">{trip.name}</h1><p className="text-muted">{trip.destination} · {trip.dates} · your role: {trip.role}</p></div>{children}</div>
    <div className="flex gap-2 border-b border-line">{TABS.map(([l, p]) => <Link key={l} href={`/trips/${trip.id}${p}`} className={`px-4 py-2 text-sm font-medium ${l === active ? 'border-b-2 border-brand-500 text-brand-900' : 'text-muted hover:text-ink'}`}>{l}</Link>)}</div></div>
}
export const NoTrip = () => <div className="card p-10 text-center"><p className="mb-4 font-semibold">Trip not found</p><p className="mb-4 text-sm text-muted">It may have been deleted, or you may not be a member.</p><Link href="/trips" className="btn-primary">Back to My Trips</Link></div>
export const Loading = () => <p className="text-muted">Loading…</p>
