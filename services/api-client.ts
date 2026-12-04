// Single place to point the app at a real backend (e.g. FastAPI) later.
export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? ''
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, { headers: { 'Content-Type': 'application/json' }, ...init })
  if (!res.ok) throw new Error(`API ${res.status}`)
  return res.json()
}
