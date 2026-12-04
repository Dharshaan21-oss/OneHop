import type { Booking, Note } from '@/types'
export const goaBookings: Booking[] = [
  { id: 'b1', title: 'Flight BLR → GOI', category: 'Flights', provider: 'IndiGo', ref: '6E-4F2K9', amount: 14800, date: '2026-11-20', status: 'Confirmed', url: 'https://www.goindigo.in' },
  { id: 'b2', title: 'Beach resort, Calangute', category: 'Hotels', provider: 'Booking.com', ref: 'BK-882134', amount: 12000, date: '2026-11-22', status: 'Pending', url: 'https://www.booking.com' },
]
export const notes: Note[] = [
  { id: 'n1', cat: 'Invitations', title: 'Arun invited you to Goa Summer Trip', desc: 'You were added as an editor.', time: '2 hours ago', read: false, href: '/trips/goa-summer/members' },
  { id: 'n2', cat: 'Expenses', title: 'A new expense was added', desc: 'Meera added Seafood dinner at Baga.', time: 'Yesterday', read: false, href: '/trips/goa-summer/expenses' },
  { id: 'n3', cat: 'Trips', title: 'Your itinerary was updated', desc: 'Day 2 now includes a Dudhsagar jeep safari.', time: '2 days ago', read: true, href: '/trips/goa-summer' },
  { id: 'n4', cat: 'Bookings', title: 'Resort booking is still pending', desc: 'Confirm Beach resort, Calangute.', time: '3 days ago', read: false, href: '/trips/goa-summer/bookings' },
  { id: 'n5', cat: 'System', title: 'Welcome to OneHop', desc: 'Create a trip to start planning.', time: 'Last week', read: true, href: '/trips/create' },
]
export const stopCatalogue = [
  { id: 's1', name: 'Baga Beach', desc: 'Busy beach with water sports and shacks.', pos: [15.5553, 73.7517] as [number, number] },
  { id: 's2', name: 'Fort Aguada', desc: '17th-century Portuguese fort and lighthouse.', pos: [15.4925, 73.7737] as [number, number] },
  { id: 's3', name: 'Calangute Beach', desc: 'Largest beach in North Goa.', pos: [15.544, 73.7553] as [number, number] },
  { id: 's4', name: 'Dudhsagar Falls', desc: 'Four-tiered waterfall on the Mandovi river.', pos: [15.3144, 74.3143] as [number, number] },
  { id: 's5', name: 'Anjuna Beach', desc: 'Cliffside beach known for its flea market.', pos: [15.5736, 73.7413] as [number, number] },
  { id: 's6', name: 'Palolem Beach', desc: 'Calm crescent beach in South Goa.', pos: [15.01, 74.0232] as [number, number] },
]
