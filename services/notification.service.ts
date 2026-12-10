import { api } from './api-client'
import type { Note } from '@/types'

type ApiNote = { id: string; category: string; title: string; message: string; target_url: string | null; is_read: boolean; created_at: string }
const ago = (iso: string) => {
  const m = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000))
  return m < 1 ? 'Just now' : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} hours ago` : `${Math.round(m / 1440)} days ago`
}
const map = (n: ApiNote): Note => ({ id: n.id, cat: (n.category[0].toUpperCase() + n.category.slice(1)) as Note['cat'], title: n.title, desc: n.message, time: ago(n.created_at), read: n.is_read, href: n.target_url ?? '/notifications' })

export async function listNotifications(): Promise<Note[]> { return (await api<{ items: ApiNote[] }>('/notifications?page_size=100')).items.map(map) }
export const markRead = (id: string) => api(`/notifications/${id}/read`, { method: 'PATCH' })
export const markAllRead = () => api('/notifications/read-all', { method: 'POST' })
export const deleteNotification = (id: string) => api(`/notifications/${id}`, { method: 'DELETE' })
export const markUnread = (id: string) => api(`/notifications/${id}/unread`, { method: 'PATCH' })
