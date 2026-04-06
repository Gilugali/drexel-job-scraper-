import type { Job, Stats, Resume, Settings, ScanStatus, BrowserStatus, JobFilter, CategoryFilter } from '../types'

const BASE = '/api'

async function req<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, options)
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
  return res.json()
}

export const api = {
  // Stats
  stats: (): Promise<Stats> => req('/stats'),

  // Jobs
  jobs: (status: JobFilter = 'all', category: CategoryFilter = '', q = ''): Promise<Job[]> =>
    req(`/jobs?status=${status}&category=${category}&q=${encodeURIComponent(q)}`),

  applyJob: (id: string): Promise<{ status: string }> =>
    req(`/jobs/${id}/apply`, { method: 'POST' }),

  // Scan
  scan: (): Promise<{ status: string }> =>
    req('/scan', { method: 'POST' }),

  scanStatus: (): Promise<ScanStatus> => req('/scan/status'),

  // Resume
  resume: (): Promise<Resume> => req('/resume'),

  uploadResume: (file: File): Promise<{ status: string; filename: string; size: number }> => {
    const form = new FormData()
    form.append('file', file)
    return req('/resume', { method: 'POST', body: form })
  },

  // Cover letter
  coverLetter: (): Promise<{ text: string }> => req('/cover-letter'),

  saveCoverLetter: (text: string): Promise<{ status: string }> =>
    req('/cover-letter', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text }),
    }),

  // Settings
  settings: (): Promise<Settings> => req('/settings'),

  saveSettings: (settings: Partial<Settings>): Promise<{ status: string }> =>
    req('/settings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ settings }),
    }),

  // Browser session
  browserStatus: (): Promise<BrowserStatus> => req('/browser/status'),

  browserSetup: (): Promise<{ status: string }> =>
    req('/browser/setup', { method: 'POST' }),

  browserDone: (): Promise<{ status: string }> =>
    req('/browser/done', { method: 'POST' }),

  browserClear: (): Promise<{ status: string }> =>
    req('/browser/clear', { method: 'POST' }),
}
