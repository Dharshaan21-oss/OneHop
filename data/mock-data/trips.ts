import type { Trip } from '@/types'
const members = [
  { id: 'u1', name: 'You', role: 'Owner' as const }, { id: 'u2', name: 'Arun', role: 'Editor' as const },
  { id: 'u3', name: 'Meera', role: 'Editor' as const }, { id: 'u4', name: 'Karthik', role: 'Viewer' as const },
]
const all = members.map(m => m.id)
export const trips: Trip[] = [
  { id: 'goa-summer', name: 'Goa Summer Trip', destination: 'Goa, India', dates: '12 – 16 Jan 2027', budget: 40000, activities: [], bookings: [], status: 'Upcoming',
    img: 'https://images.unsplash.com/photo-1512343879784-a960bf40e7f2?auto=format&fit=crop&w=900&q=70', members,
    expenses: [
      { id: 'e1', title: 'Beach resort (4 nights)', category: 'Accommodation', amount: 12000, paidBy: 'u1', date: '2027-01-12', split: all },
      { id: 'e2', title: 'Scooter rentals', category: 'Transport', amount: 3200, paidBy: 'u2', date: '2027-01-13', split: all },
      { id: 'e3', title: 'Seafood dinner at Baga', category: 'Food', amount: 4800, paidBy: 'u3', date: '2027-01-13', split: all },
      { id: 'e4', title: 'Fort Aguada tickets', category: 'Activities', amount: 800, paidBy: 'u1', date: '2027-01-14', split: ['u1', 'u2'] },
      { id: 'e5', title: 'Airport taxi', category: 'Transport', amount: 2400, paidBy: 'u4', date: '2027-01-12', split: all },
    ] },
  { id: 'munnar-weekend', name: 'Munnar Weekend', destination: 'Munnar, India', dates: '5 – 7 Mar 2027', budget: 15000, activities: [], bookings: [], status: 'Upcoming',
    img: 'https://images.unsplash.com/photo-1602216056096-3b40cc0c9944?auto=format&fit=crop&w=900&q=70', members: members.slice(0, 3), expenses: [] },
]
