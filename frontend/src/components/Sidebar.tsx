import { NavLink } from 'react-router-dom'
import { LayoutDashboard, Briefcase, FileText, Settings, RefreshCw, Loader2 } from 'lucide-react'
import { useState } from 'react'
import { api } from '../api/client'
import { toast } from './Toast'

const links = [
  { to: '/',         label: 'Dashboard',            Icon: LayoutDashboard },
  { to: '/jobs',     label: 'Jobs',                 Icon: Briefcase },
  { to: '/resume',   label: 'Resume & Cover Letter', Icon: FileText },
  { to: '/settings', label: 'Settings',             Icon: Settings },
]

interface Props {
  onScanComplete: () => void
}

export function Sidebar({ onScanComplete }: Props) {
  const [scanning, setScanning] = useState(false)

  async function triggerScan() {
    if (scanning) return
    setScanning(true)
    try {
      const res = await api.scan()
      if (res.status === 'already_running') {
        toast('Scan is already running')
        return
      }
      toast('Scan started — check Dashboard for progress')
      // Poll until done
      const interval = setInterval(async () => {
        const status = await api.scanStatus()
        if (!status.running) {
          clearInterval(interval)
          setScanning(false)
          onScanComplete()
          toast('Scan complete!')
        }
      }, 2500)
    } catch {
      toast('Failed to start scan')
      setScanning(false)
    }
  }

  return (
    <aside className="w-64 min-h-screen bg-slate-900 flex flex-col fixed left-0 top-0 bottom-0">
      {/* Logo */}
      <div className="p-6 border-b border-white/10">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-blue-600 flex items-center justify-center text-white font-bold text-lg select-none">
            D
          </div>
          <div>
            <p className="text-white font-semibold text-sm">Drexel Jobs Bot</p>
            <p className="text-slate-400 text-xs">On-Campus Finder</p>
          </div>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 p-4 space-y-1">
        {links.map(({ to, label, Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              `flex items-center gap-3 px-4 py-2.5 rounded-lg text-sm font-medium transition-all ${
                isActive
                  ? 'text-white bg-blue-600'
                  : 'text-slate-400 hover:text-white hover:bg-white/10'
              }`
            }
          >
            <Icon className="w-4 h-4 shrink-0" />
            {label}
          </NavLink>
        ))}
      </nav>

      {/* Scan button */}
      <div className="p-4 border-t border-white/10">
        <button
          onClick={triggerScan}
          disabled={scanning}
          className="w-full flex items-center justify-center gap-2 bg-blue-600 hover:bg-blue-500 disabled:opacity-60 text-white text-sm font-medium py-2.5 rounded-lg transition-colors"
        >
          {scanning
            ? <><Loader2 className="w-4 h-4 animate-spin" /> Scanning…</>
            : <><RefreshCw className="w-4 h-4" /> Scan for Jobs</>
          }
        </button>
      </div>
    </aside>
  )
}
