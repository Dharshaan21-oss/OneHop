import './globals.css'
import { AppProvider } from '@/providers/AppProvider'
export const metadata = { title: 'OneHop – Plan together. Travel better.' }
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body><AppProvider>{children}</AppProvider></body></html>
}
