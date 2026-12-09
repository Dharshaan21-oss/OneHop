// UI -> FastAPI -> PostgreSQL workflow test. Renders the REAL page components in jsdom (not a real browser: no layout, no Leaflet map).
// Needs the backend running on :8000 against a TEST database.   Run: npx vitest run
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import React, { useEffect, useReducer } from 'react'
import { afterAll, describe, expect, it } from 'vitest'
import { AppProvider } from '@/providers/AppProvider'
import AppLayout from '@/app/(app)/layout'
import Login from '@/app/login/page'
import Signup from '@/app/signup/page'
import Dashboard from '@/app/(app)/dashboard/page'
import Explore from '@/app/(app)/explore/page'
import Saved from '@/app/(app)/saved/page'
import Trips from '@/app/(app)/trips/page'
import CreateTrip from '@/app/(app)/trips/create/page'
import TripPage from '@/app/(app)/trips/[tripId]/page'
import Expenses from '@/app/(app)/trips/[tripId]/expenses/page'
import Bookings from '@/app/(app)/trips/[tripId]/bookings/page'
import Members from '@/app/(app)/trips/[tripId]/members/page'
import Recommendations from '@/app/(app)/recommendations/page'
import Notifications from '@/app/(app)/notifications/page'
import Profile from '@/app/(app)/profile/page'
import { nav } from './nav'

const API = 'http://localhost:8000/api'
type R = { re: RegExp; Page: React.ComponentType; app: boolean }
const routes: R[] = [
  { re: /^\/login$/, Page: Login, app: false }, { re: /^\/signup$/, Page: Signup, app: false },
  { re: /^\/dashboard$/, Page: Dashboard, app: true }, { re: /^\/explore$/, Page: Explore, app: true }, { re: /^\/saved$/, Page: Saved, app: true },
  { re: /^\/trips$/, Page: Trips, app: true }, { re: /^\/trips\/create$/, Page: CreateTrip, app: true }, { re: /^\/trips\/[^/]+$/, Page: TripPage, app: true },
  { re: /^\/trips\/[^/]+\/expenses$/, Page: Expenses, app: true }, { re: /^\/trips\/[^/]+\/bookings$/, Page: Bookings, app: true },
  { re: /^\/trips\/[^/]+\/members$/, Page: Members, app: true }, { re: /^\/recommendations$/, Page: Recommendations, app: true },
  { re: /^\/notifications$/, Page: Notifications, app: true }, { re: /^\/profile$/, Page: Profile, app: true },
]
function Harness() {
  const [, tick] = useReducer((x: number) => x + 1, 0)
  useEffect(() => nav.subscribe(tick), [])
  const r = routes.find(x => x.re.test(nav.path))
  if (!r) return <div data-testid="blank" />
  return <AppProvider>{r.app ? <AppLayout><r.Page /></AppLayout> : <r.Page />}</AppProvider>
}

// ---- a second person ("Bala") acting through the raw API, as if from another computer
async function raw(path: string, token: string | null, method = 'GET', body?: unknown) {
  const res = await fetch(API + path, { method, headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) }, body: body ? JSON.stringify(body) : undefined })
  return { status: res.status, body: res.status === 204 ? null : await res.json().catch(() => null) }
}
const PW = 'Passw0rd!x'
let balaToken = ''
let tripId = ''
const go = (p: string) => act(() => { nav.push(p) })
const user = userEvent.setup()
const dateInputs = () => Array.from(document.querySelectorAll('input[type=date]')) as HTMLInputElement[]
afterAll(cleanup)

describe('OneHop UI workflow against the real backend and PostgreSQL', () => {
  it('Bala registers (separate person, via API)', async () => {
    expect((await raw('/auth/signup', null, 'POST', { full_name: 'Bala Raj', email: 'bala@example.com', password: PW })).status).toBe(201)
    balaToken = (await raw('/auth/login', null, 'POST', { email: 'bala@example.com', password: PW })).body.access_token
    expect(balaToken.length).toBeGreaterThan(20)
  })

  it('protected pages send a signed-out visitor to the login page', async () => {
    nav.push('/dashboard'); render(<Harness />)
    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeTruthy()
  })

  it('signup form validates, then creates the account and lands on the dashboard', async () => {
    await go('/signup')
    await user.click(await screen.findByRole('button', { name: 'Create account' }))
    expect(await screen.findByText('Enter your full name.')).toBeTruthy()
    await user.type(screen.getByLabelText(/^Full name/), 'Asha Kumar'); await user.type(screen.getByLabelText(/^Email/), 'asha@example.com')
    await user.type(screen.getByLabelText(/^Password/), 'weak'); await user.type(screen.getByLabelText(/^Confirm password/), 'weak')
    await user.click(screen.getByLabelText(/I agree/)); await user.click(screen.getByRole('button', { name: 'Create account' }))
    expect(await screen.findByText(/8\+ characters/)).toBeTruthy()
    await user.clear(screen.getByLabelText(/^Password/)); await user.type(screen.getByLabelText(/^Password/), PW)
    await user.clear(screen.getByLabelText(/^Confirm password/)); await user.type(screen.getByLabelText(/^Confirm password/), PW)
    await user.click(screen.getByRole('button', { name: 'Create account' }))
    expect(await screen.findByText('Welcome back, Asha!', {}, { timeout: 15000 })).toBeTruthy()
  })

  it('explore loads real destinations; saving one persists and shows on Saved Places', async () => {
    await go('/explore')
    expect(await screen.findByText('Discover Your Next Adventure')).toBeTruthy()
    expect((await screen.findAllByText('Bali', {}, { timeout: 10000 })).length).toBeGreaterThan(0)
    await user.type(screen.getByPlaceholderText(/Search destinations/), 'goa')
    await waitFor(() => expect(screen.queryByText('Bali')).toBeNull())
    await user.click(screen.getAllByLabelText('Favourite')[0])
    await go('/saved')
    expect(await screen.findByText('Goa, India')).toBeTruthy()
    const token = (await raw('/auth/login', null, 'POST', { email: 'asha@example.com', password: PW })).body.access_token
    expect((await raw('/saved-places', token)).body.map((s: any) => s.destination.slug)).toEqual(['goa'])   // really in PostgreSQL
  })

  it('create trip: validation, then it appears on Dashboard and My Trips', async () => {
    await go('/trips/create')
    await user.click(await screen.findByRole('button', { name: 'Create trip' }))
    expect(await screen.findByText('Enter a trip name and a destination.')).toBeTruthy()
    await user.type(screen.getByPlaceholderText(/Trip name/), 'Goa Summer Trip'); await user.type(screen.getByPlaceholderText('Destination'), 'Goa')
    fireEvent.change(dateInputs()[0], { target: { value: '2027-01-12' } }); fireEvent.change(dateInputs()[1], { target: { value: '2027-01-16' } })
    await user.type(screen.getByPlaceholderText(/Estimated total budget/), '40000')
    await user.click(screen.getByRole('button', { name: 'Create trip' }))
    await waitFor(() => expect(nav.path).toMatch(/^\/trips\/[0-9a-f-]{36}$/), { timeout: 15000 })   // redirected to the new trip
    tripId = nav.path.split('/')[2]
    expect(await screen.findByRole('heading', { name: 'Goa Summer Trip' })).toBeTruthy()
    await go('/dashboard'); expect(await screen.findByText('Goa Summer Trip')).toBeTruthy()
    await go('/trips'); expect(await screen.findByText(/1 travellers · Budget ₹40,000/)).toBeTruthy()
  })

  it('itinerary: add, edit and see the result', async () => {
    await go(`/trips/${tripId}`)
    await user.click(await screen.findByRole('button', { name: 'Add Activity' }))
    await user.type(screen.getByPlaceholderText('Activity name'), 'Baga Beach'); await user.type(screen.getByPlaceholderText('Location'), 'Baga')
    await user.type(screen.getByPlaceholderText(/Estimated cost/), '500')
    await user.click(screen.getByRole('button', { name: 'Add activity' }))
    expect(await screen.findByText('Baga Beach')).toBeTruthy()
    await user.click(screen.getByLabelText('Edit activity'))
    const title = screen.getByPlaceholderText('Activity name'); await user.clear(title); await user.type(title, 'Baga Beach sunset')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))
    expect(await screen.findByText('Baga Beach sunset')).toBeTruthy()
    expect(screen.queryByText('Baga Beach')).toBeNull()
  })

  it('edit trip details through the dialog', async () => {
    await user.click(await screen.findByRole('button', { name: 'Edit Trip' }))
    const name = screen.getByPlaceholderText('Trip name'); await user.clear(name); await user.type(name, 'Goa Summer Trip 2027')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))
    expect(await screen.findByRole('heading', { name: 'Goa Summer Trip 2027' })).toBeTruthy()
  })

  it('expenses: add updates totals and balances, edit changes them', async () => {
    await user.click(screen.getByRole('link', { name: 'Expenses' }))
    await user.click(await screen.findByRole('button', { name: 'Add Expense' }))
    await user.type(screen.getByPlaceholderText('Expense name'), 'Seafood dinner'); await user.type(screen.getByPlaceholderText('Amount (₹)'), '3000')
    await user.click(screen.getByRole('button', { name: 'Save expense' }))
    expect(await screen.findByText('Seafood dinner')).toBeTruthy()
    const totalCard = screen.getByText('Total expenses').parentElement!
    await waitFor(() => expect(within(totalCard).getByText('₹3,000')).toBeTruthy())
    await user.click(screen.getByLabelText('Edit expense'))
    const amt = screen.getByPlaceholderText('Amount (₹)'); await user.clear(amt); await user.type(amt, '3600')
    await user.click(screen.getByRole('button', { name: 'Save expense' }))
    await waitFor(() => expect(within(screen.getByText('Total expenses').parentElement!).getByText('₹3,600')).toBeTruthy())
  })

  it('bookings: add a record, cancel it; it is labelled as not verified', async () => {
    await user.click(screen.getByRole('link', { name: 'Bookings' }))
    await user.click(await screen.findByRole('button', { name: 'Add Booking' }))
    await user.type(screen.getByPlaceholderText('Title'), 'Flight BLR-GOI'); await user.type(screen.getByPlaceholderText('Provider'), 'IndiGo')
    await user.type(screen.getByPlaceholderText('Reference'), '6E123'); await user.type(screen.getByPlaceholderText('Amount (₹)'), '14800')
    await user.click(screen.getByRole('button', { name: 'Save booking' }))
    expect(await screen.findByText('Flight BLR-GOI')).toBeTruthy()
    expect(screen.getByText(/Not verified with the provider/)).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Cancel record' }))
    await waitFor(() => expect(screen.getAllByText('Cancelled').length).toBeGreaterThan(0))
  })

  it('members: invite Bala; Bala accepts and edits from another computer; Asha sees it LIVE without reloading', async () => {
    await user.click(screen.getByRole('link', { name: 'Members' }))
    await user.click(await screen.findByRole('button', { name: 'Invite Members' }))
    await user.type(screen.getByPlaceholderText('Email address'), 'not-an-email'); await user.click(screen.getByRole('button', { name: 'Send invitation' }))
    expect(await screen.findByText('Enter a valid email address.')).toBeTruthy()
    await user.clear(screen.getByPlaceholderText('Email address')); await user.type(screen.getByPlaceholderText('Email address'), 'bala@example.com')
    await user.click(screen.getByRole('button', { name: 'Send invitation' }))
    expect(await screen.findByText('Bala Raj')).toBeTruthy(); expect(screen.getByText('Pending')).toBeTruthy()
    expect((await raw(`/trips/${tripId}`, balaToken)).status).toBe(404)                         // invited but not yet accepted: no access

    await user.click(screen.getByRole('link', { name: 'Itinerary' }))                          // Asha stays on the itinerary page
    expect(await screen.findByText('Baga Beach sunset')).toBeTruthy()
    await new Promise(r => setTimeout(r, 1500))                                                // let the WebSocket connect and subscribe
    const inv = (await raw('/invitations', balaToken)).body[0]
    expect((await raw(`/invitations/${inv.id}/accept`, balaToken, 'POST')).status).toBe(200)
    expect((await raw(`/trips/${tripId}/itinerary`, balaToken, 'POST', { day_number: 1, title: 'Fort Aguada', start_time: '15:00', end_time: '17:00' })).status).toBe(201)
    expect(await screen.findByText('Fort Aguada', {}, { timeout: 10000 })).toBeTruthy()         // appeared by itself: live collaboration
  })

  it('notifications arrive live, filter by category and can be marked unread', async () => {
    await go('/notifications')
    expect(await screen.findByText(/accepted your invitation/, {}, { timeout: 10000 })).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Invitations' }))
    expect(screen.getByText(/accepted your invitation/)).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Mark all as read' }))
    await user.click(await screen.findAllByRole('button', { name: 'Mark unread' }).then(b => b[0]))
    expect((await screen.findAllByRole('button', { name: 'Mark as read' })).length).toBe(1)
  })

  it('recommendations: preferences produce explained, budget-aware results', async () => {
    await go('/recommendations')
    await user.click(await screen.findByRole('button', { name: 'Beaches' }))
    expect((await screen.findAllByText(/Recommended because/, {}, { timeout: 10000 })).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/% match/).length).toBeGreaterThan(0)
  })

  it('log out clears the session and protected pages are closed again', async () => {
    await go('/profile')
    await user.click(await screen.findByRole('button', { name: 'Log out' }))
    await waitFor(() => expect(nav.path).toBe('/'))
    await go('/dashboard')
    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeTruthy()
    const ashaCannotCallApi = await raw('/trips', null)
    expect(ashaCannotCallApi.status).toBe(401)
  })
})
