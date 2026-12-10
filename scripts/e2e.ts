// End-to-end check of the frontend service layer against a running backend.  Run: npx tsx scripts/e2e.ts
import * as auth from '../services/auth.service'
import * as T from '../services/trip.service'
import * as D from '../services/destination.service'
import * as N from '../services/notification.service'
import { getRecommendations } from '../services/recommendation.service'
import { roadRoute, geocode } from '../services/map.service'
import { ApiError } from '../services/api-client'
import { balances, settle } from '../lib/expenses'

let pass = 0
const ok = (cond: boolean, label: string) => { if (!cond) { console.error('FAIL:', label); process.exitCode = 1 } else { pass++; console.log('ok  ', label) } }
const rejects = async (p: Promise<unknown>, status: number, label: string) => { try { await p; ok(false, label + ' (did not fail)') } catch (e) { ok(e instanceof ApiError && e.status === status, `${label} -> ${(e as ApiError).status}: ${(e as ApiError).message}`) } }

async function main() {
  const pw = 'Passw0rd!x'
  await auth.signup('Asha Kumar', 'asha@example.com', pw); await auth.signup('Bala Raj', 'bala@example.com', pw)
  await rejects(auth.login('asha@example.com', 'wrong-password1'), 401, 'wrong password rejected')
  await rejects(auth.signup('Dup', 'asha@example.com', pw), 409, 'duplicate email rejected with a readable message')
  await rejects(auth.signup('Weak', 'w@example.com', 'abc'), 422, 'weak password rejected with a readable message')

  const asha = await auth.login('asha@example.com', pw); ok(asha.name === 'Asha Kumar', 'login returns mapped user')
  const dests = await D.listDestinations(); const goa = dests.find(d => d.id === 'goa')!
  ok(dests.length === 15 && goa.uuid.length === 36 && goa.rating === null && goa.budget === 18000, 'destinations mapped (slug id, real uuid, no invented ratings)')
  await D.saveDestination('goa'); ok((await D.listSaved()).join() === 'goa', 'saved place persisted and listed by slug')

  const trip = await T.createTrip({ name: 'Goa Summer Trip', destinationName: 'Goa', destinationId: goa.uuid, country: 'India', cover: goa.img, start: '2027-01-12', end: '2027-01-16', budget: 40000 })
  ok(trip.status === 'Upcoming' && trip.role === 'Owner' && trip.dates.includes('Jan 2027') && trip.img === goa.img, 'trip created + mapped')
  await T.addActivity(trip.id, { day: 1, title: 'Baga Beach', location: 'Baga', start: '11:00', end: '13:00', cost: 500, category: 'Sightseeing', lat: 15.5553, lng: 73.7517 })
  await T.addActivity(trip.id, { day: 1, title: 'Fort Aguada', location: 'Candolim', start: '15:00', end: '17:00', cost: 400, category: 'Sightseeing', lat: 15.4925, lng: 73.7737 })
  let full = await T.getTripFull(trip.id)
  ok(full.activities.length === 2 && full.activities[0].start === '11:00' && full.activities[0].lat === 15.5553 && full.memberCount === 1, 'itinerary saved + HH:MM mapping')

  await T.inviteMember(trip.id, 'bala@example.com', 'Editor', 'Join us!')
  await rejects(T.inviteMember(trip.id, 'bala@example.com', 'Editor'), 409, 'duplicate invite rejected')
  full = await T.getTripFull(trip.id); ok(full.members.some(m => m.name === 'Bala Raj' && m.status === 'Pending'), 'pending member appears in member list')

  const bala = await auth.login('bala@example.com', pw)
  await rejects(T.getTripFull(trip.id), 404, 'pending invitee cannot open the trip')
  const inv = await T.listInvitations(); ok(inv.length === 1 && inv[0].trip_name === 'Goa Summer Trip' && inv[0].invited_by_name === 'Asha Kumar', 'invitee sees the invitation')
  ok((await N.listNotifications()).some(n => n.cat === 'Invitations' && n.desc.includes('Join us!')), 'invitee notified (with message)')
  await T.respondInvitation(inv[0].id, true)
  full = await T.getTripFull(trip.id); ok(full.role === 'Editor' && full.memberCount === 2 && full.activities.length === 2, 'after accepting, B sees the shared trip (role Editor)')

  await T.addExpense(trip.id, { title: 'Beach resort', amount: 3000, category: 'Accommodation', paidBy: bala.id, split: [asha.id, bala.id] })
  await T.addBooking(trip.id, { title: 'Flight BLR-GOI', category: 'Flights', provider: 'IndiGo', ref: '6E123', amount: 14800, date: '2026-11-20', status: 'Confirmed', url: 'https://www.goindigo.in' })
  await rejects(T.addBooking(trip.id, { title: 'x', category: 'Hotels', provider: 'y', ref: '', amount: 0, date: '', status: 'Pending', url: 'javascript:alert(1)' }), 422, 'unsafe booking URL rejected')

  await auth.login('asha@example.com', pw)
  full = await T.getTripFull(trip.id)
  ok(full.activities.length === 2 && full.expenses.length === 1 && full.bookings[0].category === 'Flights' && full.bookings[0].status === 'Confirmed', "A sees B's expense + booking (shared in PostgreSQL)")
  const people = full.members.filter(m => m.status === 'Accepted'); const bal = balances(people, full.expenses)
  const a = bal.find(b => b.id === asha.id)!, b = bal.find(b => b.id === bala.id)!
  ok(a.net === -1500 && b.net === 1500 && settle(bal)[0].from === 'Asha Kumar', 'group balances: Asha owes Bala ₹1,500')
  await T.changeMemberRole(trip.id, full.members.find(m => m.name === 'Bala Raj')!.rowId, 'Viewer')
  ok((await N.listNotifications()).some(n => n.title === 'Invitation accepted'), 'owner notified that the invitation was accepted')

  await auth.login('bala@example.com', pw)
  await rejects(T.addActivity(trip.id, { day: 1, title: 'Nope', location: '', start: '', end: '', cost: 0, category: 'Food' }), 403, 'viewer cannot add itinerary items')
  await rejects(T.addExpense(trip.id, { title: 'Nope', amount: 10, category: 'Food', paidBy: bala.id, split: [bala.id] }), 403, 'viewer cannot add expenses')

  const rr = await getRecommendations({ categories: ['Beaches'], budget: 15000 }); const recs = rr.items
  ok(['goa', 'pondicherry'].includes(recs[0].d.id) && recs[0].reason.startsWith('Recommended because') && !recs.some(r => r.d.id === 'bali') && rr.excluded.some(x => x.name === 'Bali' && x.reason.includes('well above')), `recommendations: top=${recs[0].d.name} (${recs[0].score}%), Bali left out with a stated reason`)

  await rejects(roadRoute([[15.5553, 73.7517], [15.4925, 73.7737]]), 502, 'road route: provider unreachable in this sandbox -> honest error, no fake line')
  await rejects(geocode('Baga Beach'), 502, 'geocode: provider unreachable -> honest error')

  await auth.logout()
  await rejects(T.listTrips(), 401, 'after logout the API refuses requests')
  console.log(`\n${pass} checks passed`)
}
main().catch(e => { console.error('CRASH', e); process.exit(1) })
