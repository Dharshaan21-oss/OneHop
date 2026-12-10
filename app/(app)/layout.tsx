import { Sidebar } from '@/components/layout/Sidebar'
import { AuthGate } from '@/components/AuthGate'
export default function AppLayout({ children }: { children: React.ReactNode }) {
  return <AuthGate><div className="min-h-screen"><Sidebar /><main className="ml-60 p-8 max-w-[1200px]">{children}</main></div></AuthGate>
}
