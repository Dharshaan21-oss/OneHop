export type Destination = { id: string; name: string; country: string; category: string; rating: number; budget: number; popularity: number; desc: string; img: string }
export type Member = { id: string; name: string; role: 'Owner' | 'Editor' | 'Viewer'; email?: string; status?: 'Accepted' | 'Pending' }
export type Expense = { id: string; title: string; category: string; amount: number; paidBy: string; date: string; split: string[] }
export type Activity = { id: string; day: number; title: string; location: string; start: string; end: string; cost: number; category: string }
export type TripStatus = 'Upcoming' | 'Ongoing' | 'Completed' | 'Cancelled'
export type Trip = { id: string; name: string; destination: string; dates: string; img: string; budget: number; status: TripStatus; members: Member[]; expenses: Expense[]; activities: Activity[]; bookings: Booking[] }
export type Booking = { id: string; title: string; category: string; provider: string; ref: string; amount: number; date: string; status: 'Confirmed' | 'Pending' | 'Cancelled'; url: string }
export type Note = { id: string; cat: 'Trips' | 'Invitations' | 'Expenses' | 'Bookings' | 'System'; title: string; desc: string; time: string; read: boolean; href: string }
