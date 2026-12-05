/* Typed client for the Component 1 FastAPI backend. All amounts are LKR. */

const BASE = (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(message: string, public status = 0) { super(message); }
}

/* Staff sign-in token (from POST /auth/login), sent with every request. */
const TOKEN_KEY = "ceylongo.staff.token";
export const auth = {
  token: () => localStorage.getItem(TOKEN_KEY),
  save: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};
/** Fired when the server rejects the token (expired, password changed, account disabled). */
export const SIGNED_OUT = "ceylongo:signed-out";

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  const token = auth.token();
  try {
    res = await fetch(BASE + path, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: "Bearer " + token } : {}),
        ...(init?.headers ?? {}),
      },
    });
  } catch {
    throw new ApiError("Can't reach the CeylonGo server. Start it with start-backend.bat, then try again.");
  }
  if (!res.ok) {
    let msg = `The server answered with error ${res.status}`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") msg = body.detail;
      else if (Array.isArray(body.detail)) msg = "Please check: " + body.detail.map((d: { loc: string[] }) => d.loc.at(-1)).join(", ");
    } catch { /* not JSON */ }
    if (res.status === 401 && token && !path.startsWith("/auth/")) {
      auth.clear();
      window.dispatchEvent(new Event(SIGNED_OUT));
      msg = "Your session has ended. Please sign in again.";
    }
    throw new ApiError(msg, res.status);
  }
  return res.json() as Promise<T>;
}

const json = (method: string, body: unknown): RequestInit => ({ method, body: JSON.stringify(body) });

export type Vehicle = "Car" | "Van" | "Mini Coach" | "Coach";
export const VEHICLES: { name: Vehicle; capacity: number }[] = [
  { name: "Car", capacity: 3 },
  { name: "Van", capacity: 8 },
  { name: "Mini Coach", capacity: 20 },
  { name: "Coach", capacity: 45 },
];

export interface Trip {
  pickup: string;
  destinations: string[];
  dropoff: string;
  start_date: string;
  days: number;
  group_size: number;
  vehicle: Vehicle;
}

export interface Place { name: string; lat: number; lng: number; region: string; district: string; kind: string; popular: boolean }
export interface StopInfo { name: string; role: "pickup" | "destination" | "dropoff"; lat: number; lng: number; region: string; district: string; date: string; day: number; season: string }
export interface Leg { start: string; end: string; km: number; hours: number; day?: number; path: [number, number][] }
export interface CostPart { key: string; label: string; lkr: number }
export interface BestOrder { destinations: string[]; km: number; saves_km: number }
export interface VehicleOption { vehicle: Vehicle; capacity: number; fits: boolean; cost_lkr: number | null; selling_price_lkr: number | null }

export interface Prediction {
  stops: StopInfo[];
  legs: Leg[];
  on_roads: boolean;
  best_order: BestOrder | null;
  season: string;
  distance_km: number;
  driving_hours: number;
  fuel_type: string;
  fuel_price_lkr: number;
  model: string;
  cost_lkr: number;
  range_pct: number;
  cost_low_lkr: number;
  cost_high_lkr: number;
  breakdown: CostPart[];
  margin: number;
  selling_price_lkr: number;
  profit_lkr: number;
  margin_ok: boolean;
  margin_warning: string | null;
  vehicles: VehicleOption[];
  all_models: Record<string, number> | null;
  lkr_per_usd: number;
}

export interface RouteResult { on_roads: boolean; distance_km: number; driving_hours: number; legs: Leg[]; best_order: BestOrder | null }

interface TripOut extends Trip {
  id: string;
  season: string;
  distance_km: number;
  fuel_type: string;
  fuel_price_lkr: number;
  predicted_cost_lkr: number;
  selling_price_lkr: number;
  profit_lkr: number;
  margin: number;
  model_name: string;
  breakdown: CostPart[];
  created_at: string;
}

export type BookingStatus = "Pending" | "Confirmed" | "Declined" | "Completed" | "Cancelled";
export interface Booking extends TripOut {
  customer_type: string;
  lead_traveller: string;
  email: string | null;
  phone: string | null;
  flight_no: string | null;
  country: string | null;
  payment_option: string;
  source: string;
  status: BookingStatus;
  quote_id: string | null;
  driver_name: string | null;
  driver_phone: string | null;
  vehicle_detail: string | null;
  actual_cost_lkr: number | null;
  notes: string | null;
  pickup_detail: string | null;
  client_message: string | null;
  handled_by: string | null;
  handled_at: string | null;
  last_contact: string | null;
}

export interface Decision { message?: string | null; driver_name?: string | null; driver_phone?: string | null; vehicle_detail?: string | null }
export type ContactChannel = "Email" | "WhatsApp" | "Phone call";

export type Role = "Admin" | "Staff";
export interface StaffUser { username: string; full_name: string; role: Role; active: boolean; last_login: string | null }
export interface LoginResult { token: string; expires_in: number; staff: StaffUser }

export type QuoteStatus = "Draft" | "Sent" | "Accepted" | "Expired";
export interface Quote extends TripOut {
  client_name: string;
  client_email: string | null;
  country: string | null;
  status: QuoteStatus;
  booking_id: string | null;
}

export interface QuoteInput extends Trip {
  client_name: string;
  client_email?: string | null;
  country?: string | null;
  status: "Draft" | "Sent";
}

export interface Totals { bookings: number; travellers: number; revenue_lkr: number; cost_lkr: number; profit_lkr: number; margin: number }
export interface Finance {
  margin: number;
  pending: number;
  min_margin: number;
  max_margin: number;
  totals: Totals;
  monthly: (Totals & { month: string })[];
  by_vehicle: (Totals & { vehicle: string })[];
  by_source: (Totals & { source: string })[];
  low_margin_bookings: { id: string; client: string; start_date: string; vehicle: string; revenue_lkr: number; cost_lkr: number; margin: number }[];
}

export interface ModelScores { mae: number; rmse: number; mape: number; r2: number; cv_mae?: number; best_params?: Record<string, unknown> }
export interface Metrics {
  trained_at: string;
  sklearn_version: string;
  dataset: string;
  rows: number;
  train_rows: number;
  test_rows: number;
  split: string;
  best_model: string;
  range_pct: number;
  targets: { mape_max: number; r2_min: number };
  models: Record<string, ModelScores>;
  feature_importance: { feature: string; importance: number }[];
  unseen_places?: (ModelScores & { held_out: string[]; trips: number })[];
  unseen_places_mape?: number;
}

export interface Config { lkr_per_usd: number; margin: number; default_margin: number; min_margin: number; max_margin: number; range_pct: number; model: string }

export const api = {
  health: () => call<{ status: string; model: string }>("/health"),
  config: () => call<Config>("/config"),
  places: (q: string, limit = 12) => call<Place[]>(`/places?q=${encodeURIComponent(q)}&limit=${limit}`),
  route: (places: string[]) => call<RouteResult>("/route?" + places.map(p => "places=" + encodeURIComponent(p)).join("&")),
  login: (username: string, password: string) => call<LoginResult>("/auth/login", json("POST", { username, password })),
  me: () => call<StaffUser>("/auth/me"),
  changePassword: (current_password: string, new_password: string) =>
    call<LoginResult>("/auth/password", json("POST", { current_password, new_password })),
  staffUsers: () => call<StaffUser[]>("/staff/users"),
  addStaff: (u: { username: string; full_name: string; role: Role; password: string }) => call<StaffUser>("/staff/users", json("POST", u)),
  updateStaff: (username: string, u: Partial<{ full_name: string; role: Role; active: boolean; password: string }>) =>
    call<StaffUser>(`/staff/users/${encodeURIComponent(username)}`, json("PATCH", u)),
  predict: (t: Trip) => call<Prediction>("/staff/budget/predict", json("POST", { ...t, all_models: true })),
  bookings: (params: Record<string, string> = {}) => call<Booking[]>("/bookings?" + new URLSearchParams(params)),
  updateBooking: (id: string, body: Partial<Pick<Booking, "status" | "driver_name" | "driver_phone" | "vehicle_detail" | "actual_cost_lkr" | "notes">>) =>
    call<Booking>(`/bookings/${id}`, json("PATCH", body)),
  cancelBooking: (id: string) => call<Booking>(`/bookings/${id}/cancel`, { method: "POST" }),
  confirmBooking: (id: string, d: Decision) => call<Booking>(`/bookings/${id}/confirm`, json("POST", d)),
  declineBooking: (id: string, d: Decision) => call<Booking>(`/bookings/${id}/decline`, json("POST", d)),
  logContact: (id: string, channel: ContactChannel, note?: string) => call<Booking>(`/bookings/${id}/contact`, json("POST", { channel, note })),
  quotes: () => call<Quote[]>("/quotes"),
  quote: (id: string) => call<Quote>(`/quotes/${id}`),
  createQuote: (q: QuoteInput) => call<Quote>("/quotes", json("POST", q)),
  replaceQuote: (id: string, q: QuoteInput) => call<Quote>(`/quotes/${id}`, json("PUT", q)),
  setQuoteStatus: (id: string, status: QuoteStatus) => call<Quote>(`/quotes/${id}`, json("PATCH", { status })),
  acceptQuote: (id: string) => call<Booking>(`/quotes/${id}/accept`, { method: "POST" }),
  finance: (from?: string, to?: string) =>
    call<Finance>("/finance/summary?" + new URLSearchParams({ ...(from ? { start_from: from } : {}), ...(to ? { start_to: to } : {}) })),
  metrics: () => call<Metrics>("/model/metrics"),
};
