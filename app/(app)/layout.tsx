import { Sidebar } from '@/components/layout/Sidebar'
export default function AppLayout({ children }: { children: React.ReactNode }) {
  return <div className="min-h-screen"><Sidebar /><main className="ml-60 p-8 max-w-[1200px]">{children}</main></div>
}
