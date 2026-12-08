import { useState } from 'react'
import { Navigate } from 'react-router-dom'
import {
  ClipboardList,
  Cpu,
  Fingerprint,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Menu,
  Settings2,
  Shield,
  UserRound,
  X,
} from 'lucide-react'
import { useAuth } from '../auth/AuthContext'
import { AccountTab } from './tabs/AccountTab'
import { AttendanceTab } from './tabs/AttendanceTab'
import { DevicesTab } from './tabs/DevicesTab'
import { HrmsApiTab } from './tabs/HrmsApiTab'
import { PunchesTab } from './tabs/PunchesTab'
import { SetupTab } from './tabs/SetupTab'

const NAV = [
  { id: 'attendance', label: 'Attendance', icon: ClipboardList },
  { id: 'devices', label: 'Devices', icon: Cpu },
  { id: 'punches', label: 'Punches', icon: Fingerprint },
  { id: 'setup', label: 'Setup', icon: Settings2 },
  { id: 'api', label: 'API', icon: KeyRound },
  { id: 'account', label: 'Account', icon: Shield },
] as const

type TabId = (typeof NAV)[number]['id']

export function AdminPage() {
  const { user, loading, logout } = useAuth()
  const [tab, setTab] = useState<TabId>('attendance')
  const [open, setOpen] = useState(false)

  if (loading) {
    return <div className="grid min-h-screen place-items-center text-muted">Loading…</div>
  }
  if (!user) return <Navigate to="/login" replace />

  const active = NAV.find((n) => n.id === tab)
  const initial = (user.username || 'A').slice(0, 1).toUpperCase()

  function selectTab(id: TabId) {
    setTab(id)
    setOpen(false)
  }

  return (
    <div className="h-screen overflow-hidden">
      {open && (
        <button
          type="button"
          aria-label="Close menu"
          className="fixed inset-0 z-30 bg-black/50 md:hidden"
          onClick={() => setOpen(false)}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex h-screen w-[240px] flex-col overflow-hidden border-r border-line bg-panel transition-transform md:translate-x-0 ${
          open ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center gap-3 border-b border-line px-4 py-5">
          <div className="grid h-9 w-9 place-items-center rounded-lg bg-accent/15 text-accent">
            <LayoutDashboard size={18} />
          </div>
          <div>
            <p className="m-0 text-sm font-semibold tracking-tight">Biometric</p>
            <p className="m-0 text-xs text-muted">Attendance</p>
          </div>
          <button
            type="button"
            className="ml-auto rounded-lg border border-line p-1.5 text-muted md:hidden"
            onClick={() => setOpen(false)}
          >
            <X size={16} />
          </button>
        </div>

        <nav className="flex flex-1 flex-col gap-1 overflow-y-auto p-3" aria-label="Main">
          {NAV.map((item) => {
            const Icon = item.icon
            const isActive = tab === item.id
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => selectTab(item.id)}
                className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm transition ${
                  isActive
                    ? 'bg-accent/15 font-medium text-ink'
                    : 'text-muted hover:bg-panel-2 hover:text-ink'
                }`}
              >
                <Icon size={18} className={isActive ? 'text-accent' : ''} />
                {item.label}
              </button>
            )
          })}
        </nav>

        <div className="mt-auto border-t border-line p-3">
          <button
            type="button"
            onClick={() => selectTab('account')}
            className="mb-2 flex w-full items-center gap-3 rounded-lg bg-panel-2 px-3 py-3 text-left transition hover:ring-1 hover:ring-accent/30"
          >
            <div className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-accent/20 text-sm font-semibold text-accent">
              {initial}
            </div>
            <div className="min-w-0 flex-1">
              <p className="m-0 truncate text-sm font-medium text-ink">{user.username}</p>
              <p className="m-0 flex items-center gap-1 truncate text-xs text-muted">
                <UserRound size={12} />
                {user.role} · password
              </p>
            </div>
          </button>
          <button
            type="button"
            onClick={() => void logout()}
            className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-muted transition hover:bg-panel-2 hover:text-danger"
          >
            <LogOut size={18} />
            Log out
          </button>
        </div>
      </aside>

      <div className="flex h-screen min-w-0 flex-col overflow-y-auto md:ml-[240px]">
        <header className="sticky top-0 z-20 flex shrink-0 items-center gap-3 border-b border-line bg-bg/90 px-4 py-3 backdrop-blur md:px-6">
          <button
            type="button"
            className="rounded-lg border border-line p-2 text-muted md:hidden"
            onClick={() => setOpen(true)}
          >
            <Menu size={18} />
          </button>
          <div className="flex items-center gap-2">
            {active && <active.icon size={18} className="text-accent" />}
            <h1 className="m-0 text-lg font-semibold tracking-tight">{active?.label}</h1>
          </div>
        </header>

        <main className="p-4 md:p-6">
          <div className={tab === 'attendance' ? '' : 'hidden'}>
            <AttendanceTab />
          </div>
          <div className={tab === 'devices' ? '' : 'hidden'}>
            <DevicesTab />
          </div>
          <div className={tab === 'punches' ? '' : 'hidden'}>
            <PunchesTab />
          </div>
          {tab === 'setup' && <SetupTab />}
          {tab === 'api' && <HrmsApiTab />}
          {tab === 'account' && <AccountTab />}
        </main>
      </div>
    </div>
  )
}
