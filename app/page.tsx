import Link from 'next/link'
import { Map, CalendarDays, Users, Wallet, Sparkles, Ticket, Star } from 'lucide-react'
import { Logo } from '@/components/ui/Logo'
import { Img } from '@/components/ui/Img'
import { destinations } from '@/data/mock-data/destinations'
const features = [
  [CalendarDays, 'Day-by-day itinerary', 'Drag activities into days and see timings and costs at a glance.'],
  [Sparkles, 'Recommendations', 'Places matched to your interests, budget and saved spots.'],
  [Users, 'Plan with friends', 'Invite members as owners, editors or viewers.'],
  [Map, 'Trip map', 'See every stop and the order you will visit them.'],
  [Wallet, 'Shared expenses', 'Log spending and see exactly who owes whom.'],
  [Ticket, 'Bookings in one place', 'Keep references, dates and links for every booking.'],
] as const
export default function Landing() {
  return (
    <div>
      <header className="sticky top-0 z-10 border-b border-line bg-white/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-[1200px] items-center justify-between px-8">
          <Logo />
          <nav className="flex items-center gap-7 text-sm font-medium text-muted">
            <Link href="/">Home</Link><Link href="/explore">Explore</Link><a href="#features">Features</a>
            <Link href="/login">Login</Link><Link href="/signup" className="btn-primary">Get Started</Link>
          </nav>
        </div>
      </header>
      <section className="relative h-[520px]">
        <Img src="https://images.unsplash.com/photo-1507525428034-b723cf961d3e?auto=format&fit=crop&w=1800&q=70" alt="Tropical beach" className="absolute inset-0 h-full w-full" />
        <div className="absolute inset-0 bg-gradient-to-r from-brand-900/80 to-brand-900/10" />
        <div className="relative mx-auto flex h-full max-w-[1200px] flex-col justify-center gap-5 px-8 text-white">
          <h1 className="max-w-xl text-5xl font-bold leading-tight">Plan Better. Explore More. Travel Together.</h1>
          <p className="max-w-lg text-lg text-white/90">Itineraries, maps, expenses and bookings for your whole group, in one place.</p>
          <div className="flex gap-3"><Link href="/signup" className="btn-primary h-11 px-6">Get Started</Link>
            <Link href="/explore" className="btn h-11 bg-white px-6 text-brand-900 hover:bg-brand-50">Explore Destinations</Link></div>
        </div>
      </section>
      <section className="mx-auto max-w-[1200px] px-8 py-16">
        <h2 className="mb-6 text-2xl font-bold">Popular destinations</h2>
        <div className="grid grid-cols-3 gap-6">
          {destinations.slice(0, 3).map(d => (
            <Link key={d.id} href="/explore" className="card overflow-hidden transition-shadow hover:shadow-lg">
              <Img src={d.img} alt={d.name} className="h-48 w-full" />
              <div className="flex items-center justify-between p-4">
                <div><p className="font-semibold">{d.name}</p><p className="text-sm text-muted">{d.country}</p></div>
                <span className="flex items-center gap-1 text-sm"><Star size={14} className="fill-warn text-warn" />{d.rating}</span>
              </div>
            </Link>
          ))}
        </div>
      </section>
      <section id="features" className="bg-white py-16">
        <div className="mx-auto max-w-[1200px] px-8">
          <h2 className="mb-8 text-2xl font-bold">Everything a group trip needs</h2>
          <div className="grid grid-cols-3 gap-6">
            {features.map(([I, t, d]) => (
              <div key={t} className="rounded-2xl bg-brand-50 p-6"><I className="mb-3 text-brand-500" /><p className="font-semibold">{t}</p><p className="mt-1 text-sm text-muted">{d}</p></div>
            ))}
          </div>
        </div>
      </section>
      <footer className="py-8 text-center text-sm text-muted">© 2026 OneHop · Privacy · Terms · Support</footer>
    </div>
  )
}
