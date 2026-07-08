import { useEffect, useState, useCallback } from 'react'
import { Search, ExternalLink, Building2, Globe } from 'lucide-react'
import { api } from '../api/client'
import { StatusBadge } from '../components/StatusBadge'
import { toast } from '../components/Toast'
import type { Job, JobFilter, CategoryFilter } from '../types'

const STATUS_FILTERS: { label: string; value: JobFilter }[] = [
  { label: 'All',     value: 'all'     },
  { label: 'Pending', value: 'pending' },
  { label: 'Applied', value: 'applied' },
]

const CATEGORY_FILTERS: { label: string; value: CategoryFilter; icon?: 'campus' | 'globe' }[] = [
  { label: 'All',         value: ''           },
  { label: 'On-Campus',   value: 'on_campus',  icon: 'campus' },
  { label: 'Off-Campus',  value: 'off_campus', icon: 'globe'  },
]

const SOURCE_LABELS: Record<string, string> = {
  handshake:         'Handshake',
  drexel_careers:    'Drexel Careers',
  workstudy:         'Work-Study',
  drexel_recreation: 'Recreation',
  acc:               'ACC',
  indeed:            'Indeed',
  linkedin:          'LinkedIn',
  builtin:           'BuiltIn',
  wellfound:         'Wellfound',
}

const SOURCE_COLORS: Record<string, string> = {
  handshake:         'bg-blue-100 text-blue-700',
  drexel_careers:    'bg-blue-100 text-blue-700',
  workstudy:         'bg-purple-100 text-purple-700',
  drexel_recreation: 'bg-teal-100 text-teal-700',
  acc:               'bg-teal-100 text-teal-700',
  indeed:            'bg-violet-100 text-violet-700',
  linkedin:          'bg-sky-100 text-sky-700',
  builtin:           'bg-orange-100 text-orange-700',
  wellfound:         'bg-emerald-100 text-emerald-700',
}

function SourceBadge({ source }: { source: string }) {
  const label = SOURCE_LABELS[source] ?? source.replace(/_/g, ' ')
  const colors = SOURCE_COLORS[source] ?? 'bg-slate-100 text-slate-600'
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${colors}`}>
      {label}
    </span>
  )
}

export function Jobs() {
  const [statusFilter, setStatusFilter]     = useState<JobFilter>('all')
  const [categoryFilter, setCategoryFilter] = useState<CategoryFilter>('')
  const [query, setQuery]                   = useState('')
  const [jobs, setJobs]                     = useState<Job[]>([])
  const [applying, setApplying]             = useState<string | null>(null)

  function handleCategoryChange(cat: CategoryFilter) {
    setCategoryFilter(cat)
    if (cat === 'on_campus') setStatusFilter('all')
  }

  const effectiveStatus = categoryFilter === 'on_campus' ? 'all' : statusFilter

  const load = useCallback(() => {
    api.jobs(effectiveStatus, categoryFilter, query).then(setJobs)
  }, [effectiveStatus, categoryFilter, query])

  useEffect(() => { load() }, [load])

  async function handleApply(job: Job) {
    setApplying(job.id)
    try {
      const res = await api.applyJob(job.id)
      if (res.status === 'queued') {
        toast('Application queued — browser will open shortly')
        setTimeout(load, 5000)
      } else if (res.status === 'already_applied') {
        toast('Already applied to this job')
      }
    } finally {
      setApplying(null)
    }
  }

  const onCampusCount  = jobs.filter(j => j.category === 'on_campus').length
  const offCampusCount = jobs.filter(j => j.category === 'off_campus').length

  return (
    <div>
      {/* Header */}
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Jobs</h1>
          <p className="text-slate-500 text-sm mt-1">
            {jobs.length} listing{jobs.length !== 1 ? 's' : ''}
            {onCampusCount  > 0 && <span className="ml-2 text-blue-500">· {onCampusCount} on-campus</span>}
            {offCampusCount > 0 && <span className="ml-2 text-emerald-600">· {offCampusCount} off-campus</span>}
          </p>
        </div>
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
          <input
            type="text"
            value={query}
            onChange={e => setQuery(e.target.value)}
            placeholder="Search title or employer…"
            className="pl-9 pr-4 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 w-64"
          />
        </div>
      </div>

      {/* Category filter */}
      <div className={`flex gap-2 ${categoryFilter === 'on_campus' ? 'mb-5' : 'mb-2'}`}>
        {CATEGORY_FILTERS.map(f => {
          const active = categoryFilter === f.value
          const activeClass =
            f.value === 'on_campus'  ? 'bg-blue-600 text-white' :
            f.value === 'off_campus' ? 'bg-emerald-600 text-white' :
                                       'bg-slate-800 text-white'
          return (
            <button
              key={f.value}
              onClick={() => handleCategoryChange(f.value)}
              className={`inline-flex items-center gap-1.5 px-4 py-2 text-sm font-medium rounded-lg transition-colors ${
                active ? activeClass : 'text-slate-500 hover:text-slate-800 hover:bg-slate-100'
              }`}
            >
              {f.icon === 'campus' && <Building2 className="w-3.5 h-3.5" />}
              {f.icon === 'globe'  && <Globe      className="w-3.5 h-3.5" />}
              {f.label}
            </button>
          )
        })}
      </div>

      {/* Status filter — hidden for on-campus (all on-campus jobs are always shown) */}
      {categoryFilter !== 'on_campus' && (
        <div className="flex gap-2 mb-5">
          {STATUS_FILTERS.map(f => (
            <button
              key={f.value}
              onClick={() => setStatusFilter(f.value)}
              className={`px-4 py-2 text-sm font-medium rounded-lg transition-colors ${
                statusFilter === f.value
                  ? 'bg-blue-600 text-white'
                  : 'text-slate-500 hover:text-slate-800 hover:bg-slate-100'
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
      )}

      {/* Table */}
      <div className="bg-white rounded-2xl shadow-sm border border-slate-100 overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-slate-400 text-xs uppercase tracking-wide border-b border-slate-100 bg-slate-50">
              <th className="px-6 py-3 font-medium">Job</th>
              <th className="px-6 py-3 font-medium">Employer</th>
              <th className="px-6 py-3 font-medium">Location</th>
              <th className="px-6 py-3 font-medium">Pay</th>
              <th className="px-6 py-3 font-medium">Source</th>
              <th className="px-6 py-3 font-medium">Status</th>
              <th className="px-6 py-3 font-medium"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {jobs.length === 0 ? (
              <tr>
                <td colSpan={7} className="py-12 text-center text-slate-400">
                  No jobs found. Run a scan to get started.
                </td>
              </tr>
            ) : jobs.map(j => (
              <tr key={j.id} className="hover:bg-slate-50 transition-colors">
                <td className="px-6 py-4">
                  <a href={j.url} target="_blank" rel="noreferrer"
                     className="font-medium text-slate-800 hover:text-blue-600 hover:underline">
                    {j.title}
                  </a>
                  {j.description && (
                    <p className="text-xs text-slate-400 mt-0.5 max-w-xs truncate">
                      {j.description.slice(0, 80)}…
                    </p>
                  )}
                </td>
                <td className="px-6 py-4 text-slate-600">{j.employer}</td>
                <td className="px-6 py-4 text-slate-500 text-xs">{j.location || '—'}</td>
                <td className="px-6 py-4 font-medium text-slate-700">{j.pay_rate}</td>
                <td className="px-6 py-4">
                  <SourceBadge source={j.source ?? ''} />
                </td>
                <td className="px-6 py-4"><StatusBadge job={j} /></td>
                <td className="px-6 py-4">
                  <div className="flex items-center gap-2">
                    <a
                      href={j.url} target="_blank" rel="noreferrer"
                      className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-slate-800 hover:bg-slate-100 px-3 py-1.5 rounded-lg transition-colors"
                    >
                      <ExternalLink className="w-3 h-3" /> View
                    </a>
                    {!j.applied && j.category === 'on_campus' && (
                      <button
                        onClick={() => handleApply(j)}
                        disabled={applying === j.id}
                        className="text-xs font-medium px-3 py-1.5 rounded-lg bg-green-50 text-green-700 hover:bg-green-100 disabled:opacity-50 transition-colors"
                      >
                        {applying === j.id ? 'Queuing…' : 'Apply'}
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {jobs.length > 0 && (
          <div className="px-6 py-3 border-t border-slate-100 text-xs text-slate-400">
            {jobs.length} job{jobs.length !== 1 ? 's' : ''}
          </div>
        )}
      </div>
    </div>
  )
}
