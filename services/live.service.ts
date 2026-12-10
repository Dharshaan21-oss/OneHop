import { API_BASE_URL, getAccessToken, refreshAccessToken } from './api-client'

export type LiveEvent = { type: string; trip_id?: string; actor_id?: string; at?: string; category?: string }
type Listener = (e: LiveEvent) => void

/** One WebSocket per signed-in tab. Authenticates with a message (the token is never put in the URL), re-subscribes to trips after a
 *  reconnect, and reconnects with backoff. Events are tiny hints: listeners re-fetch data over REST, where permissions are enforced. */
export class LiveClient {
  private ws: WebSocket | null = null
  private listeners = new Set<Listener>()
  private trips = new Set<string>()
  private retry = 0
  private stopped = false
  private timer: ReturnType<typeof setTimeout> | null = null

  start() { this.stopped = false; this.open() }
  stop() { this.stopped = true; if (this.timer) clearTimeout(this.timer); this.ws?.close(); this.ws = null }
  on(l: Listener) { this.listeners.add(l); return () => { this.listeners.delete(l) } }
  watch(tripId: string) {
    this.trips.add(tripId)
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify({ type: 'subscribe', trip_id: tripId }))
    return () => { this.trips.delete(tripId); if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify({ type: 'unsubscribe', trip_id: tripId })) }
  }

  private open() {
    const token = getAccessToken()
    if (!token || this.stopped) return
    const ws = new WebSocket(API_BASE_URL.replace(/^http/, 'ws') + '/ws')
    this.ws = ws
    ws.onopen = () => ws.send(JSON.stringify({ type: 'auth', token }))
    ws.onmessage = m => {
      const e: LiveEvent = JSON.parse(m.data)
      if (e.type === 'auth.ok') { this.retry = 0; this.trips.forEach(t => ws.send(JSON.stringify({ type: 'subscribe', trip_id: t }))); return }
      this.listeners.forEach(l => l(e))
    }
    ws.onclose = async () => {
      if (this.stopped) return
      this.retry = Math.min(this.retry + 1, 6)
      this.timer = setTimeout(async () => { await refreshAccessToken(); this.open() }, Math.min(30000, 1000 * 2 ** this.retry)) // fresh token, then try again
    }
  }
}
