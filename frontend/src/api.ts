import type { Evaluation, ForecastPayload, Job } from './types'

const KEY_STORE = 'cg_api_key'
export const apiKey = {
  get: () => { try { return localStorage.getItem(KEY_STORE) || '' } catch { return '' } },
  set: (k: string) => { try { localStorage.setItem(KEY_STORE, k) } catch { /* private mode */ } },
}

async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  const k = apiKey.get()
  if (k) headers.set('X-API-Key', k)
  const r = await fetch('/api' + path, { ...init, headers })
  if (!r.ok) {
    let msg = r.statusText
    try {
      const j = await r.json()
      msg = typeof j.detail === 'string' ? j.detail : Array.isArray(j.detail) ? j.detail.map((d: { msg: string }) => d.msg).join('; ') : JSON.stringify(j)
    } catch { /* not json */ }
    throw new Error(msg || `Request failed (${r.status})`)
  }
  return r.json() as Promise<T>
}

const json = (body: unknown, method = 'POST'): RequestInit => ({ method, body: JSON.stringify(body), headers: { 'Content-Type': 'application/json' } })

function upload<T>(path: string, file: File): Promise<T> {
  const fd = new FormData()
  fd.append('file', file)
  return req<T>(path, { method: 'POST', body: fd })
}

export const api = {
  health: () => req<{ status: string; mongo: string; bookings: number; sltda_months: number; latest_run: unknown }>('/health'),
  forecast: () => req<ForecastPayload>('/forecast/latest'),
  forecastById: (id: string) => req<ForecastPayload>('/forecast/' + id),
  history: () => req<HistoryItem[]>('/forecast/history'),
  evaluation: () => req<Evaluation>('/evaluation/latest'),
  eda: () => req<{ eda: Eda; ops_profile: unknown }>('/data/eda'),
  dataSummary: () => req<DataSummary>('/data/summary'),
  monthly: () => req<Record<string, unknown>[]>('/data/monthly'),
  uploadBookings: (f: File, mode: 'replace' | 'append') => upload<Record<string, unknown>>('/data/bookings?mode=' + mode, f),
  uploadSltda: (f: File) => upload<Record<string, unknown>>('/data/sltda', f),
  seed: () => req<Record<string, unknown>>('/data/seed', { method: 'POST' }),
  train: (body: Record<string, unknown> = {}) => req<{ job_id: string }>('/pipeline/train', json(body)),
  job: () => req<Job>('/pipeline/status'),
  settings: () => req<SettingsDoc>('/settings'),
  saveSettings: (s: Partial<SettingsDoc>) => req<SettingsDoc>('/settings', json(s, 'PUT')),
  summary: () => req<{ tourist_app_message: string; months: unknown[] }>('/integration/demand-summary'),
}

export interface SettingsDoc {
  low_upper: number; high_lower: number; horizon: number | null; coverage: number; tune: boolean; n_trials: number
  include_foundation: boolean; ensemble_top_k: number; top_countries: number
  suggestions?: Record<string, { low_upper: number; high_lower: number; method: string }>
}

export interface HistoryItem {
  id: string; created_at: string; origin: string; horizon: number; champion_label: string; data_range: string[]
  realised_mae: number | null
  months: { period: string; label: string; pred: number; lo: number; hi: number; class: string; actual: number | null; actual_class: string | null }[]
}

export interface Share { name: string; value: number; share: number }
export interface Eda {
  seasonality: { month: string; company_avg: number; company_index: number; national_index: number; season: string }[]
  lag_correlation: { lag: number; corr_all: number | null; corr_recent: number | null }[]
  annual: { year: number; tourists: number; months: number; national: number; cancel_rate: number }[]
  cancel_reasons: Share[]; tour_types: Share[]; channels: Share[]; vehicles: Share[]; customer_types: Share[]
  lead_time: { median: number; p90: number }
  disruptions: { label: string; start: string; end: string; months: number }[]
  summary: { months: number; first: string; last: string; bookings: number; tourists: number; mean_monthly_recent: number; corr_recent_lag0: number }
}

export interface DataSummary {
  bookings: { count: number; first_service_date: string; last_service_date: string; by_status: Record<string, { bookings: number; passengers: number }> }
  sltda: { months: number; first: string; last: string }
  uploads: { id: string; kind: string; created_at: string; report: Record<string, unknown> }[]
}
