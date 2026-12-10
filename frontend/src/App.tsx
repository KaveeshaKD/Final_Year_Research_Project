import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './api'
import ForecastPage from './pages/ForecastPage'
import { Icon } from './ui'

export default function App() {
  const [refreshKey, setRefreshKey] = useState(0)
  const [running, setRunning] = useState(false)
  const lastStatus = useRef<string | undefined>(undefined)

  // Quietly refresh the forecast when a background training run finishes (e.g. the first run on an empty database).
  const poll = useCallback(async () => {
    try {
      const j = await api.job()
      const prev = lastStatus.current
      lastStatus.current = j.status
      setRunning(j.status === 'running' || j.status === 'queued')
      if ((prev === 'running' || prev === 'queued') && j.status === 'done') setRefreshKey(k => k + 1)
    } catch { /* backend not reachable yet */ }
  }, [])
  useEffect(() => {
    poll()
    const id = window.setInterval(poll, running ? 2000 : 10000)
    return () => window.clearInterval(id)
  }, [poll, running])

  return (
    <>
      <header className="top">
        <div className="brand"><img src="/logo.jpg" alt="CeylonGo" /><div>CeylonGo<div className="badge">Demand Forecasting · Company-level</div></div></div>
      </header>
      <div className="wa">
        <nav className="side" aria-label="Main">
          <h5>Demand Intelligence</h5>
          <button className="on" aria-current="page"><Icon n="trend" />Demand Forecast</button>
        </nav>
        <main className="main">
          <ForecastPage refreshKey={refreshKey} />
        </main>
      </div>
      <div id="toast" className="toast" role="status" aria-live="polite" />
    </>
  )
}
