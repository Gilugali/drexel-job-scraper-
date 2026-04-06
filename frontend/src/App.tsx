import { useState } from 'react'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { Sidebar } from './components/Sidebar'
import { ToastContainer } from './components/Toast'
import { Dashboard } from './pages/Dashboard'
import { Jobs } from './pages/Jobs'
import { Resume } from './pages/Resume'
import { Settings } from './pages/Settings'

export default function App() {
  const [refreshKey, setRefreshKey] = useState(0)

  return (
    <BrowserRouter>
      <div className="flex min-h-screen bg-slate-50">
        <Sidebar onScanComplete={() => setRefreshKey(k => k + 1)} />
        <main className="flex-1 ml-64 p-8">
          <Routes>
            <Route path="/"         element={<Dashboard refreshKey={refreshKey} />} />
            <Route path="/jobs"     element={<Jobs />} />
            <Route path="/resume"   element={<Resume />} />
            <Route path="/settings" element={<Settings />} />
          </Routes>
        </main>
      </div>
      <ToastContainer />
    </BrowserRouter>
  )
}
