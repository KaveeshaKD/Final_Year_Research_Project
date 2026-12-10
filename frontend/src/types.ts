export type Cls = 'Low' | 'Medium' | 'High'

export interface FcMonth {
  period: string; label: string; h: number; pred: number; pred_raw: number; lo: number; hi: number
  class: Cls; probs: Record<Cls, number>; by_model: Record<string, number>
  countries: Record<string, number>; countries_lo: Record<string, number>; countries_hi: Record<string, number>
}

export interface HistMonth {
  period: string; label: string; y: number; national: number; completed_bookings: number
  cancelled_bookings: number; cancel_rate: number; foreign_share: number; avg_group_size: number
  season: string; disruption: string; dis_any: number; class: Cls; countries: Record<string, number>
}

export interface Metrics { n: number; mae: number; rmse: number; mape: number | null; smape: number; bias: number; mase?: number }

export interface ExplainFactor { feature: string; label: string; value: number | null; effect_pct: number }
export interface Explain {
  model: string
  global: { feature: string; label: string; importance: number }[]
  per_month: { h: number; factors: ExplainFactor[] }[]
}

export interface OpsProfile { avg_group_size: number; avg_tour_days: number; vehicle_mix: Record<string, number>; window_months: number }

export interface Thresholds { low_upper: number; high_lower: number; suggested?: { low_upper: number; high_lower: number } }

export interface ForecastPayload {
  id: string; created_at: string; origin: string; horizon: number; champion: string; champion_label: string
  champion_metrics: { test: Metrics; test_h1: Metrics; interval: { coverage: number; mean_width: number; nominal: number }; classification: { accuracy: number; f1_macro: number } } | null
  ensemble_weights: Record<string, number>
  thresholds: Thresholds; coverage: number
  months: FcMonth[]; history: HistMonth[]; countries: string[]
  explain: Explain | null; ops_profile: OpsProfile | null
  split: { train: string[]; validation: string[]; test: string[] } | null
}

/** One month on the unified actual + forecast timeline. */
export interface Point {
  period: string; year: number; month: number; v: number; lo: number; hi: number; act: boolean
  cls: Cls; c: Record<string, number>; clo?: Record<string, number>; chi?: Record<string, number>
  fc?: FcMonth; hist?: HistMonth
}

export interface LeaderRow {
  key: string; label: string; family: string; group: string; baseline: boolean; description: string
  val: Metrics; test: Metrics; test_h1: Metrics; test_all: Metrics
  interval: { coverage: number; mean_width: number; winkler: number; nominal: number }
  classification: { accuracy: number; f1_macro: number; precision_macro: number; recall_macro: number }
  selected: boolean; ensemble_weight: number | null
}

export interface DM { stat: number | null; p_value: number | null; n: number }

export interface Evaluation {
  leaderboard: LeaderRow[]
  per_horizon: Record<string, { h: number; mae: number; n: number }[]>
  group_comparison: { family: string; rows: { key: string; label: string; group: string; group_name: string; test_mae: number; test_rmse: number; improvement_vs_g1_pct: number | null; dm_vs_g1_h1: DM | null }[] }[]
  dm_vs_seasonal_naive: ({ key: string; label: string } & DM)[]
  champion: string
  champion_classification: unknown
  classification_by_model: Record<string, { accuracy: number; f1_macro: number; per_class: Record<Cls, { precision: number; recall: number; f1: number; support: number }>; confusion_matrix: { labels: Cls[]; matrix: number[][] } }>
  tuning: { params: Record<string, number>; val_mae: number; trials: number } | null
  groups: Record<string, string>
  split: { train: string[]; validation: string[]; test: string[]; eval_horizon: number; headline_h: number; description: string }
  meta: { created_at: string; duration_sec: number; data_range: string[]; months: number; bookings: number; packages: Record<string, string>; python: string; engine_version: string }
  thresholds: Thresholds
  backtest: { model: string; split: string; origin: string; h: number; target: string; y_true: number; y_pred: number }[]
  feature_importance: { feature: string; label: string; importance: number }[] | null
  chart_models: string[]
}

export interface Job { id?: string; status: string; progress?: number; message?: string; error?: string; summary?: { champion: string; duration_sec: number }; created_at?: string; finished_at?: string }
