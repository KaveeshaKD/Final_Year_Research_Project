import { useEffect, useRef, useState, type ReactNode } from 'react'
import type { Cls } from './types'

export const C = { n: '#023047', t: '#219EBC', s: '#8ECAE6', y: '#FFB703', o: '#FB8500', m: '#4A6575', line: '#EDF2F5', bg: '#F3F7F9' }
export const COUNTRY_COLORS = ['#023047', '#219EBC', '#FFB703', '#FB8500', '#8ECAE6', '#0E5A70', '#B85000', '#5B7F95', '#6A4C93', '#D1495B', '#B9CBD5', '#2A9D8F', '#E9C46A', '#8D99AE', '#9C6644']
export const MN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
export const MNL = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
export const DCS: Record<Cls, { background: string; color: string }> = {
  High: { background: '#023047', color: '#fff' },
  Medium: { background: '#FFB703', color: '#023047' },
  Low: { background: '#8ECAE6', color: '#023047' },
}

export const fmt = (v: number | null | undefined, d = 0) => v == null || Number.isNaN(v) ? '—' : v.toLocaleString('en-US', { maximumFractionDigits: d, minimumFractionDigits: d })
export const pct = (v: number | null | undefined, d = 1) => v == null ? '—' : `${v.toFixed(d)}%`
export const periodLabel = (p: string, long = false) => { const [y, m] = p.split('-'); return `${(long ? MNL : MN)[+m - 1]} ${y}` }

const P: Record<string, string> = {
  trend: '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  cpu: '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
  chart: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  file: '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16h.01"/>',
  alert: '<path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17h.01"/>',
  sliders: '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12"/><circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
  upload: '<path d="M12 16V4M6 10l6-6 6 6M4 20h16"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  check: '<path d="M5 12l5 5L20 7"/>',
  car: '<rect x="3" y="11" width="18" height="7" rx="2"/><path d="M5 11l2-5h10l2 5"/><circle cx="7.5" cy="18" r="1.5"/><circle cx="16.5" cy="18" r="1.5"/>',
  users: '<circle cx="9" cy="8" r="3.5"/><path d="M2 21c1-4 3.5-6 7-6s6 2 7 6"/><path d="M16 4a3.5 3.5 0 0 1 0 7M18 15c2 .8 3.4 2.7 4 6"/>',
  swap: '<path d="M7 4 3 8l4 4"/><path d="M3 8h14"/><path d="m17 20 4-4-4-4"/><path d="M21 16H7"/>',
  pin: '<path d="M12 21s7-6 7-12a7 7 0 1 0-14 0c0 6 7 12 7 12z"/><circle cx="12" cy="9" r="2.5"/>',
}
export const Icon = ({ n, s = 18 }: { n: string; s?: number }) => (
  <svg width={s} height={s} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" dangerouslySetInnerHTML={{ __html: P[n] || '' }} />
)

export const ClassTag = ({ c, suffix }: { c: Cls; suffix?: string }) => <span className="tag" style={DCS[c]}>{c.toUpperCase()}{suffix}</span>

export function Kpi({ k, v, tag, cls = '', tagStyle }: { k: string; v: ReactNode; tag?: ReactNode; cls?: string; tagStyle?: React.CSSProperties }) {
  return <div className={`wc ${cls}`}><div className="k">{k}</div><div className="v">{v}</div>{tag != null && <span className="tag" style={tagStyle}>{tag}</span>}</div>
}

export const Legend = ({ items }: { items: [string, string][] }) => (
  <div className="row wrap sm" style={{ gap: 16, fontWeight: 700 }}>{items.map(([c, l]) => <span key={l}><span className="lg" style={{ background: c }} />{l}</span>)}</div>
)

export const PageHead = ({ c, t, children }: { c: string; t: string; children?: ReactNode }) => (
  <div className="ph"><div><div className="k">{c}</div><h1>{t}</h1></div><div className="row wrap">{children}</div></div>
)

export const Loading = ({ text = 'Loading…' }: { text?: string }) => <div className="empty"><div className="spin" />{text}</div>
/** Shown instead of an error while no model has been trained yet (the first run starts automatically). */
export const notTrained = (e: string | null) => !!e && /no (trained run|forecast) yet/i.test(e)
export const NotReady = () => <div className="wc empty"><div className="spin" />The first forecast is being prepared.<br />
  <span className="k">Models train in the background (about 2 minutes on a laptop CPU) · this page refreshes by itself when they finish.</span></div>
export const ErrorBox = ({ e, children }: { e: string; children?: ReactNode }) => <div className="banner err"><Icon n="alert" />{e}{children}</div>

export function useAsync<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [tick, setTick] = useState(0)
  useEffect(() => {
    let alive = true
    setLoading(true)
    fn().then(d => { if (alive) { setData(d); setError(null) } }).catch(e => { if (alive) setError(String(e.message || e)) }).finally(() => alive && setLoading(false))
    return () => { alive = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick])
  return { data, error, loading, reload: () => setTick(t => t + 1) }
}

let toastTimer: number | undefined
export function toast(text: string) {
  const el = document.getElementById('toast')
  if (!el) return
  el.textContent = text
  el.classList.add('on')
  window.clearTimeout(toastTimer)
  toastTimer = window.setTimeout(() => el.classList.remove('on'), 2800)
}

export function DropFile({ label, accept, onFile, busy }: { label: string; accept: string; onFile: (f: File) => void; busy?: boolean }) {
  const [over, setOver] = useState(false)
  const ref = useRef<HTMLInputElement>(null)
  return (
    <div className={`drop ${over ? 'over' : ''}`} onDragOver={e => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
      onDrop={e => { e.preventDefault(); setOver(false); const f = e.dataTransfer.files?.[0]; if (f) onFile(f) }}>
      <Icon n="upload" s={22} />
      <div style={{ margin: '6px 0 10px' }}>{label}</div>
      <input ref={ref} type="file" accept={accept} hidden onChange={e => { const f = e.target.files?.[0]; if (f) onFile(f); e.target.value = '' }} />
      <button className="btn sm" disabled={busy} onClick={() => ref.current?.click()}>{busy ? 'Uploading…' : 'Choose file'}</button>
    </div>
  )
}
