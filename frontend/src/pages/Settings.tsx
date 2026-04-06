import { useEffect, useState } from 'react'
import { api } from '../api/client'
import { toast } from '../components/Toast'
import type { Settings as SettingsType, BrowserStatus } from '../types'

interface FieldProps {
  label: string
  id: keyof SettingsType
  type?: string
  placeholder?: string
  values: Partial<SettingsType>
  onChange: (key: keyof SettingsType, val: string) => void
}

function Field({ label, id, type = 'text', placeholder, values, onChange }: FieldProps) {
  return (
    <div>
      <label className="block text-xs font-medium text-slate-500 mb-1">{label}</label>
      <input
        type={type}
        value={values[id] ?? ''}
        onChange={e => onChange(id, e.target.value)}
        placeholder={placeholder}
        className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
      />
    </div>
  )
}

export function Settings() {
  const [values, setValues] = useState<Partial<SettingsType>>({})
  const [saving, setSaving] = useState(false)
  const [browser, setBrowser] = useState<BrowserStatus>({ session_saved: false, setting_up: false })

  useEffect(() => {
    api.settings().then(setValues)
    api.browserStatus().then(setBrowser)
  }, [])

  // Poll while setup is running
  useEffect(() => {
    if (!browser.setting_up) return
    const id = setInterval(() => {
      api.browserStatus().then(status => {
        setBrowser(status)
        if (!status.setting_up) {
          clearInterval(id)
          toast(status.session_saved ? 'Session saved!' : 'Setup finished')
        }
      })
    }, 2000)
    return () => clearInterval(id)
  }, [browser.setting_up])

  async function startSetup() {
    await api.browserSetup()
    setBrowser(prev => ({ ...prev, setting_up: true }))
    toast('Browser window opened — log in to DrexelOne, then click Done.')
  }

  async function signalDone() {
    await api.browserDone()
  }

  async function clearSession() {
    await api.browserClear()
    setBrowser({ session_saved: false, setting_up: false })
    toast('Session cleared')
  }

  function handleChange(key: keyof SettingsType, val: string) {
    setValues(prev => ({ ...prev, [key]: val }))
  }

  async function save() {
    setSaving(true)
    try {
      await api.saveSettings(values as SettingsType)
      toast('Settings saved')
    } catch {
      toast('Failed to save settings')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-slate-900">Settings</h1>
        <p className="text-slate-500 text-sm mt-1">
          Configure the bot — saved to your <code className="bg-slate-100 px-1 rounded text-xs">.env</code> file
        </p>
      </div>

      <div className="grid grid-cols-2 gap-6">

        <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6 space-y-4">
          <h2 className="font-semibold text-slate-800 border-b border-slate-100 pb-3">Drexel Account</h2>
          <Field label="Drexel Username (email)" id="DREXEL_USERNAME" placeholder="abc123@drexel.edu" values={values} onChange={handleChange} />
          <Field label="Drexel Password" id="DREXEL_PASSWORD" type="password" placeholder="••••••••" values={values} onChange={handleChange} />
        </div>

        <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6 space-y-4">
          <h2 className="font-semibold text-slate-800 border-b border-slate-100 pb-3">Email Notifications</h2>
          <Field label="Notify Email" id="NOTIFY_EMAIL" type="email" placeholder="you@example.com" values={values} onChange={handleChange} />
          <div className="grid grid-cols-2 gap-3">
            <Field label="SMTP Host" id="SMTP_HOST" placeholder="smtp.gmail.com" values={values} onChange={handleChange} />
            <Field label="SMTP Port" id="SMTP_PORT" type="number" placeholder="587" values={values} onChange={handleChange} />
          </div>
          <Field label="SMTP User (from email)" id="SMTP_USER" values={values} onChange={handleChange} />
          <Field label="SMTP App Password" id="SMTP_PASSWORD" type="password" placeholder="••••••••" values={values} onChange={handleChange} />
        </div>

        <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6 space-y-4">
          <h2 className="font-semibold text-slate-800 border-b border-slate-100 pb-3">Job Filters</h2>
          <div>
            <Field label="Off-Campus SWE Keywords (comma-separated)" id="SWE_KEYWORDS" placeholder="software engineer,backend engineer,software developer" values={values} onChange={handleChange} />
            <p className="text-xs text-slate-400 mt-1">Used by Indeed, LinkedIn, BuiltIn, and Wellfound scrapers.</p>
          </div>
          <div>
            <Field label="On-Campus Keywords (comma-separated, leave blank for all)" id="JOB_KEYWORDS" placeholder="tutor, lab, research" values={values} onChange={handleChange} />
            <p className="text-xs text-slate-400 mt-1">Filters Handshake and Drexel on-campus listings only.</p>
          </div>
          <Field label="Minimum Pay Rate ($/hr)" id="MIN_PAY_RATE" type="number" placeholder="15" values={values} onChange={handleChange} />
        </div>

        <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6 space-y-4">
          <h2 className="font-semibold text-slate-800 border-b border-slate-100 pb-3">Bot Behavior</h2>
          <Field label="Check Interval (minutes)" id="CHECK_INTERVAL_MINUTES" type="number" placeholder="30" values={values} onChange={handleChange} />
          <div className="p-3 bg-amber-50 rounded-lg border border-amber-100 text-xs text-amber-700">
            <strong>Gmail tip:</strong> Use an App Password (not your regular password).<br />
            Go to myaccount.google.com → Security → 2-Step Verification → App passwords.
          </div>
        </div>

        <div className="col-span-2 bg-white rounded-2xl shadow-sm border border-slate-100 p-6 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h2 className="font-semibold text-slate-800">DrexelOne Browser Session</h2>
            <span className={`text-xs font-medium px-2.5 py-1 rounded-full ${
              browser.session_saved
                ? 'bg-green-100 text-green-700'
                : 'bg-slate-100 text-slate-500'
            }`}>
              {browser.setting_up ? 'Setting up…' : browser.session_saved ? 'Session active' : 'No session'}
            </span>
          </div>
          <p className="text-sm text-slate-600">
            Save your DrexelOne login so the bot can access <strong>Work-Study listings</strong> and skip Duo 2FA on every scan.
            A browser window will open — log in once, then it's saved permanently.
          </p>
          {browser.setting_up ? (
            <div className="space-y-3">
              <div className="p-3 bg-blue-50 rounded-lg border border-blue-100 text-sm text-blue-800">
                A browser window is open. Log in to DrexelOne (including Duo), then click <strong>Done</strong> below.
              </div>
              <button
                onClick={signalDone}
                className="bg-green-600 hover:bg-green-700 text-white text-sm font-medium px-5 py-2 rounded-lg transition-colors"
              >
                Done — I'm logged in
              </button>
            </div>
          ) : (
            <div className="flex gap-3">
              <button
                onClick={startSetup}
                className="bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium px-4 py-2 rounded-lg transition-colors"
              >
                {browser.session_saved ? 'Re-setup Session' : 'Setup Session'}
              </button>
              {browser.session_saved && (
                <button
                  onClick={clearSession}
                  className="text-sm font-medium px-4 py-2 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50 transition-colors"
                >
                  Clear Session
                </button>
              )}
            </div>
          )}
        </div>

      </div>

      <div className="mt-6 flex items-center gap-3">
        <button
          onClick={save}
          disabled={saving}
          className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-medium px-5 py-2.5 rounded-lg transition-colors"
        >
          {saving ? 'Saving…' : 'Save Settings'}
        </button>
      </div>
    </div>
  )
}
