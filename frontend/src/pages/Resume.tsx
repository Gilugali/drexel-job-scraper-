import { useEffect, useRef, useState } from 'react'
import { Upload, FileText, Download, Save } from 'lucide-react'
import { api } from '../api/client'
import { toast } from '../components/Toast'
import type { Resume as ResumeType } from '../types'

function fmtBytes(b: number) {
  if (b < 1024) return `${b} B`
  if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`
  return `${(b / 1024 / 1024).toFixed(1)} MB`
}

export function Resume() {
  const [resume, setResume] = useState<ResumeType | null>(null)
  const [coverLetter, setCoverLetter] = useState('')
  const [uploading, setUploading] = useState(false)
  const [savingCl, setSavingCl] = useState(false)
  const [dragging, setDragging] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    api.resume().then(setResume).catch(() => toast('Could not reach API server'))
    api.coverLetter().then(d => setCoverLetter(d.text)).catch(() => {})
  }, [])

  async function uploadFile(file: File) {
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      toast('Only PDF files are accepted')
      return
    }
    setUploading(true)
    try {
      const res = await api.uploadResume(file)
      if (res.status === 'ok') {
        toast('Resume uploaded successfully')
        api.resume().then(setResume)
      }
    } catch (err) {
      console.error('[resume upload]', err)
      toast('Upload failed — is the API server running?')
    } finally {
      setUploading(false)
    }
  }

  async function saveCoverLetter() {
    setSavingCl(true)
    try {
      await api.saveCoverLetter(coverLetter)
      toast('Cover letter saved')
    } finally {
      setSavingCl(false)
    }
  }

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-slate-900">Resume &amp; Cover Letter</h1>
        <p className="text-slate-500 text-sm mt-1">Manage the documents used for auto-apply</p>
      </div>

      <div className="grid grid-cols-2 gap-6">
        {/* Resume upload */}
        <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6">
          <h2 className="font-semibold text-slate-800 mb-4">Resume (PDF)</h2>

          {/* Current resume */}
          {resume?.filename && (
            <div className="flex items-center gap-3 p-3 bg-slate-50 rounded-xl border border-slate-200 mb-4">
              <FileText className="w-8 h-8 text-red-500 shrink-0" />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-slate-800 truncate">{resume.filename}</p>
                {resume.size && (
                  <p className="text-xs text-slate-400">{fmtBytes(resume.size)}</p>
                )}
              </div>
              <a
                href="/api/resume/download"
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-slate-800 hover:bg-slate-100 px-3 py-1.5 rounded-lg transition-colors"
              >
                <Download className="w-3 h-3" /> Download
              </a>
            </div>
          )}

          {/* Drop zone */}
          <div
            className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-colors ${
              dragging
                ? 'border-blue-400 bg-blue-50'
                : 'border-slate-200 hover:border-blue-400 hover:bg-blue-50'
            }`}
            onClick={() => fileInputRef.current?.click()}
            onDragOver={e => { e.preventDefault(); setDragging(true) }}
            onDragLeave={() => setDragging(false)}
            onDrop={e => {
              e.preventDefault()
              setDragging(false)
              const file = e.dataTransfer.files[0]
              if (file) uploadFile(file)
            }}
          >
            <Upload className="w-10 h-10 text-slate-300 mx-auto mb-3" />
            <p className="text-sm font-medium text-slate-600">
              {uploading ? 'Uploading…' : 'Drop your PDF here'}
            </p>
            <p className="text-xs text-slate-400 mt-1">or click to browse</p>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf"
              className="hidden"
              onChange={e => {
                const file = e.target.files?.[0]
                if (file) uploadFile(file)
              }}
            />
          </div>
        </div>

        {/* Cover letter */}
        <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6 flex flex-col">
          <div className="flex items-center justify-between mb-3">
            <h2 className="font-semibold text-slate-800">Cover Letter Template</h2>
            <button
              onClick={saveCoverLetter}
              disabled={savingCl}
              className="inline-flex items-center gap-1.5 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-xs font-medium px-3 py-1.5 rounded-lg transition-colors"
            >
              <Save className="w-3 h-3" />
              {savingCl ? 'Saving…' : 'Save'}
            </button>
          </div>
          <p className="text-xs text-slate-400 mb-3">
            Used as the default when auto-applying. Use{' '}
            <code className="bg-slate-100 px-1 rounded">{'{job_title}'}</code> and{' '}
            <code className="bg-slate-100 px-1 rounded">{'{employer}'}</code> as placeholders.
          </p>
          <textarea
            value={coverLetter}
            onChange={e => setCoverLetter(e.target.value)}
            placeholder={`Dear Hiring Manager,\n\nI am writing to express my interest in the {job_title} position at {employer}...`}
            className="flex-1 resize-none border border-slate-200 rounded-xl px-3 py-2.5 text-xs font-mono focus:outline-none focus:ring-2 focus:ring-blue-500"
            style={{ minHeight: 280 }}
          />
        </div>
      </div>
    </div>
  )
}
