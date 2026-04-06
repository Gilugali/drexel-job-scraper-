import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { StatusBadge } from '../components/StatusBadge'
import type { Stats, Job, ScanStatus } from '../types'

function StatCard({ label, value, color }: { label: string; value: number | undefined; color: string }) {
  return (
    <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6">
      <p className="text-xs font-medium text-slate-400 uppercase tracking-wide">{label}</p>
      <p className={`text-3xl font-bold mt-2 ${color}`}>{value ?? '—'}</p>
    </div>
  )
}

function fmtDate(ts: string) {
  if (!ts) return '—'
  return new Date(ts).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
}

interface Props {
  refreshKey: number
}

export function Dashboard({ refreshKey }: Props) {
  const [stats, setStats] = useState<Stats>()
  const [jobs, setJobs] = useState<Job[]>([])
  const [scanStatus, setScanStatus] = useState<ScanStatus>({ running: false, log: [] })

  useEffect(() => {
    api.stats().then(setStats)
    api.jobs().then(j => setJobs(j.slice(0, 8)))
    api.scanStatus().then(setScanStatus)
  }, [refreshKey])

  // Live poll scan log if running
  useEffect(() => {
    if (!scanStatus.running) return
    const id = setInterval(() => {
      api.scanStatus().then(setScanStatus)
    }, 2000)
    return () => clearInterval(id)
  }, [scanStatus.running])

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-900">Dashboard</h1>
        <p className="text-slate-500 text-sm mt-1">Overview of your on-campus job search</p>
      </div>

      {/* Stat cards */}
      <div className="grid grid-cols-6 gap-4 mb-8">
        <StatCard label="Total Found"  value={stats?.total}      color="text-slate-900" />
        <StatCard label="On-Campus"    value={stats?.on_campus}  color="text-blue-600"  />
        <StatCard label="Off-Campus"   value={stats?.off_campus} color="text-emerald-600" />
        <StatCard label="Applied"      value={stats?.applied}    color="text-green-600" />
        <StatCard label="Pending"      value={stats?.pending}    color="text-amber-500" />
        <StatCard label="This Week"    value={stats?.this_week}  color="text-violet-600" />
      </div>

      {/* Recent jobs */}
      <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6 mb-6">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-semibold text-slate-800">Recent Jobs</h2>
          <Link to="/jobs" className="text-blue-600 text-sm hover:underline">View all</Link>
        </div>
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-slate-400 text-xs uppercase tracking-wide border-b border-slate-100">
              <th className="pb-3 font-medium">Job</th>
              <th className="pb-3 font-medium">Employer</th>
              <th className="pb-3 font-medium">Pay</th>
              <th className="pb-3 font-medium">Status</th>
              <th className="pb-3 font-medium">Found</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-50">
            {jobs.length === 0 ? (
              <tr>
                <td colSpan={5} className="py-8 text-center text-slate-400">
                  No jobs yet — click <strong>Scan for Jobs</strong> to get started.
                </td>
              </tr>
            ) : jobs.map(j => (
              <tr key={j.id} className="hover:bg-slate-50 transition-colors">
                <td className="py-3 pr-4">
                  <a href={j.url} target="_blank" rel="noreferrer"
                     className="font-medium text-slate-800 hover:text-blue-600 hover:underline">
                    {j.title}
                  </a>
                </td>
                <td className="py-3 pr-4 text-slate-500">{j.employer}</td>
                <td className="py-3 pr-4 text-slate-500">{j.pay_rate}</td>
                <td className="py-3 pr-4"><StatusBadge job={j} /></td>
                <td className="py-3 text-slate-400 text-xs">{fmtDate(j.seen_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Scan log */}
      {(scanStatus.running || scanStatus.log.length > 0) && (
        <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6">
          <div className="flex items-center gap-2 mb-3">
            <h2 className="font-semibold text-slate-800">Scan Log</h2>
            {scanStatus.running && (
              <span className="inline-flex items-center gap-1 text-xs text-blue-600 font-medium">
                <span className="w-2 h-2 rounded-full bg-blue-500 animate-pulse" />
                Running
              </span>
            )}
          </div>
          <div className="bg-slate-900 text-green-400 font-mono text-xs rounded-lg p-4 h-40 overflow-y-auto whitespace-pre-wrap">
            {scanStatus.log.join('\n') || 'Waiting for output…'}
          </div>
        </div>
      )}
    </div>
  )
}
