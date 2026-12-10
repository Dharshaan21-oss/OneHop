// The single place that talks HTTP to the FastAPI backend.
// NEXT_PUBLIC_API_URL is preferred; NEXT_PUBLIC_API_BASE_URL (the original variable name) still works.
let accessToken: string | null = null // memory only: never written to localStorage
export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://localhost:8000/api'
export const getAccessToken = () => accessToken

export const setAccessToken = (t: string | null) => { accessToken = t }

export class ApiError extends Error {
  constructor(public status: number, message: string, public code?: string) { super(message) }
}

async function toError(res: Response): Promise<ApiError> {
  try {
    const body = await res.json()
    if (body?.error) return new ApiError(res.status, body.error.message, body.error.code)
    if (typeof body?.detail === 'string') return new ApiError(res.status, body.detail)
  } catch { /* not JSON */ }
  return new ApiError(res.status, res.status >= 500 ? 'The server had a problem. Please try again.' : 'Request failed.')
}

let refreshing: Promise<boolean> | null = null
/** Uses the HttpOnly refresh cookie to get a new short-lived access token. */
export function refreshAccessToken(): Promise<boolean> {
  refreshing ??= fetch(`${API_BASE_URL}/auth/refresh`, { method: 'POST', credentials: 'include' })
    .then(async r => { if (!r.ok) return false; setAccessToken((await r.json()).access_token); return true })
    .catch(() => false)
    .finally(() => { refreshing = null })
  return refreshing
}

export async function api<T = unknown>(path: string, init: RequestInit = {}, retry = true): Promise<T> {
  let res: Response
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      ...init, credentials: 'include',
      headers: { ...(init.body ? { 'Content-Type': 'application/json' } : {}), ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}), ...init.headers },
    })
  } catch {
    throw new ApiError(0, 'Cannot reach the OneHop server. Is the backend running?', 'network')
  }
  if (res.status === 401 && retry && !path.startsWith('/auth/') && (await refreshAccessToken())) return api<T>(path, init, false)
  if (!res.ok) throw await toError(res)
  return (res.status === 204 ? undefined : await res.json()) as T
}

export const json = (body: unknown) => JSON.stringify(body)
