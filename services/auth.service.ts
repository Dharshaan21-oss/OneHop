import { API_BASE_URL, api, json, setAccessToken } from './api-client'
import type { User } from '@/types'

type ApiUser = { id: string; full_name: string; email: string; phone: string | null; country: string | null; bio: string | null; is_email_verified: boolean }
export const mapUser = (u: ApiUser): User => ({ id: u.id, name: u.full_name, email: u.email, phone: u.phone ?? '', country: u.country ?? '', bio: u.bio ?? '', verified: u.is_email_verified })

export async function login(email: string, password: string): Promise<User> {
  const r = await api<{ access_token: string; user: ApiUser }>('/auth/login', { method: 'POST', body: json({ email, password }) })
  setAccessToken(r.access_token)
  return mapUser(r.user)
}
export async function signup(name: string, email: string, password: string): Promise<void> {
  await api('/auth/signup', { method: 'POST', body: json({ full_name: name, email, password }) })
}
/** On page load: if the HttpOnly cookie is still valid we get a fresh session without asking for a password. */
export async function restoreSession(): Promise<User | null> {
  try {
    const r = await api<{ access_token: string; user: ApiUser }>('/auth/refresh', { method: 'POST' }, false)
    setAccessToken(r.access_token)
    return mapUser(r.user)
  } catch { return null }
}
export async function logout(): Promise<void> {
  try { await api('/auth/logout', { method: 'POST' }, false) } finally { setAccessToken(null) }
}
export const forgotPassword = (email: string) => api('/auth/forgot-password', { method: 'POST', body: json({ email }) })
export const resetPassword = (token: string, new_password: string) => api('/auth/reset-password', { method: 'POST', body: json({ token, new_password }) })
export const verifyEmail = (token: string) => api('/auth/verify-email', { method: 'POST', body: json({ token }) })

export async function updateProfile(p: { name: string; phone: string; country: string; bio: string }): Promise<User> {
  return mapUser(await api<ApiUser>('/users/me', { method: 'PATCH', body: json({ full_name: p.name, phone: p.phone || null, country: p.country || null, bio: p.bio || null }) }))
}
export const changePassword = (current_password: string, new_password: string) => api('/users/me/change-password', { method: 'POST', body: json({ current_password, new_password }) })

export type Prefs = { preferred_categories: string[]; preferred_travel_styles: string[]; default_budget: number | null; trip_updates_enabled: boolean; expense_alerts_enabled: boolean; invitations_enabled: boolean; booking_alerts_enabled: boolean; marketing_emails_enabled: boolean }
export const getPrefs = () => api<Prefs>('/users/me/preferences')
export const savePrefs = (p: Partial<Prefs>) => api<Prefs>('/users/me/preferences', { method: 'PATCH', body: json(p) })

export const googleLoginUrl = () => `${API_BASE_URL}/auth/google/login`
export const authProviders = () => api<{ google: boolean }>('/auth/providers').catch(() => ({ google: false }))
export const logoutAll = () => api('/auth/logout-all', { method: 'POST' })
export const resendVerification = () => api('/auth/resend-verification', { method: 'POST' })
