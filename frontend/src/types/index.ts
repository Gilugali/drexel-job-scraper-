export interface Job {
  id: string
  title: string
  employer: string
  location: string
  pay_rate: string
  job_type: string
  posted_date: string
  deadline: string
  description: string
  url: string
  source: string
  category: 'on_campus' | 'off_campus'
  seen_at: string
  applied: 0 | 1
  applied_at: string | null
  emailed: 0 | 1
}

export interface Stats {
  total: number
  applied: number
  pending: number
  this_week: number
  on_campus: number
  off_campus: number
}

export interface Resume {
  filename: string | null
  path?: string
  size?: number
}

export interface Settings {
  DREXEL_USERNAME: string
  DREXEL_PASSWORD: string
  NOTIFY_EMAIL: string
  SMTP_HOST: string
  SMTP_PORT: string
  SMTP_USER: string
  SMTP_PASSWORD: string
  JOB_KEYWORDS: string
  SWE_KEYWORDS: string
  MIN_PAY_RATE: string
  CHECK_INTERVAL_MINUTES: string
}

export interface ScanStatus {
  running: boolean
  log: string[]
}

export interface BrowserStatus {
  session_saved: boolean
  setting_up: boolean
}

export type JobFilter = 'all' | 'pending' | 'applied'
export type CategoryFilter = '' | 'on_campus' | 'off_campus'
