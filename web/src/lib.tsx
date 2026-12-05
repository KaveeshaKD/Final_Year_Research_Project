import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router";
import { api, VEHICLES, type Trip, type Vehicle } from "./api";

/* ---------------- icons (Material Symbols shapes, inline so no icon font is needed) ---------------- */
const PATHS: Record<string, string> = {
  grid: "M3 3h8v8H3zm10 0h8v8h-8zM3 13h8v8H3zm10 0h8v8h-8z",
  calc: "M7 2h10a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2zm0 2v4h10V4zm1 7v2h2v-2zm4 0v2h2v-2zm4 0v6h2v-6zM8 15v2h2v-2zm4 0v2h2v-2z",
  file: "M6 2h8l6 6v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2zm7 1.5V9h5.5zM8 13v2h8v-2zm0 4v2h5v-2z",
  map: "M15 5.1 9 3 3 5v16l6-2.1 6 2.1 6-2V3zM15 19l-6-2.1V5l6 2.1z",
  book: "M6 2h12a2 2 0 0 1 2 2v18l-8-4-8 4V4a2 2 0 0 1 2-2z",
  chart: "M4 20h16v2H2V4h2zm3-3V10h3v7zm5 0V6h3v11zm5 0v-4h3v4z",
  cpu: "M9 9h6v6H9zm-2-6h2v2h2V3h2v2h2V3h2v2a2 2 0 0 1 2 2v2h2v2h-2v2h2v2h-2v2a2 2 0 0 1-2 2v2h-2v-2h-2v2h-2v-2H9v2H7v-2a2 2 0 0 1-2-2v-2H3v-2h2v-2H3V9h2V7a2 2 0 0 1 2-2zm0 4v10h10V7z",
  plus: "M11 5h2v6h6v2h-6v6h-2v-6H5v-2h6z",
  x: "M6.4 5 12 10.6 17.6 5 19 6.4 13.4 12l5.6 5.6-1.4 1.4-5.6-5.6L6.4 19 5 17.6 10.6 12 5 6.4z",
  search: "M10 3a7 7 0 0 1 5.6 11.2l5.1 5.1-1.4 1.4-5.1-5.1A7 7 0 1 1 10 3zm0 2a5 5 0 1 0 0 10 5 5 0 0 0 0-10z",
  pin: "M12 2a7 7 0 0 1 7 7c0 5-7 13-7 13S5 14 5 9a7 7 0 0 1 7-7zm0 4.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z",
  ext: "M14 3h7v7h-2V6.4l-9.3 9.3-1.4-1.4L17.6 5H14zM5 5h6v2H5v12h12v-6h2v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z",
  alert: "M12 2 1 21h22zm-1 7h2v6h-2zm0 8h2v2h-2z",
  info: "M12 2a10 10 0 1 1 0 20 10 10 0 0 1 0-20zm-1 8v7h2v-7zm0-4v2h2V6z",
  route: "M6 3a3 3 0 0 1 1 5.8V15a3 3 0 0 0 6 0V9a5 5 0 0 1 10 0v6.2a3 3 0 1 1-2 0V9a3 3 0 0 0-6 0v6a5 5 0 0 1-10 0V8.8A3 3 0 0 1 6 3z",
  refresh: "M17.6 6.4A8 8 0 1 0 20 12h-2a6 6 0 1 1-1.8-4.2L13 11h7V4z",
  check: "M9 16.2 4.8 12l-1.4 1.4L9 19 21 7l-1.4-1.4z",
  download: "M11 3h2v10l3.5-3.5 1.4 1.4L12 16.8l-5.9-5.9 1.4-1.4L11 13zM4 18h16v2H4z",
  swap: "M7 3 3 7l4 4V8h11V6H7zm10 10v3H6v2h11v3l4-4z",
  logout: "M5 3h8v2H5v14h8v2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zm11 4.6 4.4 4.4-4.4 4.4-1.4-1.4 2-2H9v-2h7.6l-2-2z",
  lock: "M12 2a5 5 0 0 1 5 5v3h1a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h1V7a5 5 0 0 1 5-5zm0 2a3 3 0 0 0-3 3v3h6V7a3 3 0 0 0-3-3zm0 10a2 2 0 0 0-1 3.7V19h2v-1.3a2 2 0 0 0-1-3.7z",
  users: "M9 4a4 4 0 1 1 0 8 4 4 0 0 1 0-8zm0 10c4 0 7 2 7 4.5V20H2v-1.5C2 16 5 14 9 14zm7.5-9.8a4 4 0 0 1 0 7.6 6 6 0 0 0 0-7.6zM18 14.3c2.4.6 4 2.1 4 4.2V20h-4v-1.5c0-1.6-.7-3-2-4.2z",
  mail: "M4 4h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zm0 4v10h16V8l-8 5zm.5-2 7.5 4.7L19.5 6z",
  phone: "M6.6 10.8a15 15 0 0 0 6.6 6.6l2.2-2.2a1 1 0 0 1 1-.25 11.4 11.4 0 0 0 3.6.57 1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1 1 1c0 1.25.2 2.45.57 3.57a1 1 0 0 1-.25 1z",
  chat: "M12 2a10 10 0 0 1 0 20c-1.6 0-3.1-.4-4.4-1L2 22l1-5.4A10 10 0 0 1 12 2zm-4 9v2h2v-2zm3 0v2h2v-2zm3 0v2h2v-2z",
  inbox: "M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zm0 12v4h14v-4h-4a3 3 0 0 1-6 0zm0-2h5.5a1.5 1.5 0 0 0 3 0H19V5H5z",
};
export function Icon({ name, size = 18, className }: { name: keyof typeof PATHS | string; size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" className={className} style={{ flex: "none" }}>
      <path d={PATHS[name] ?? ""} />
    </svg>
  );
}

/* ---------------- dates ---------------- */
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const fmtDate = (iso: string) => {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return `${d} ${MONTHS[m - 1]} ${y}`;
};
export const fmtShort = (iso: string) => {
  const [, m, d] = iso.slice(0, 10).split("-").map(Number);
  return `${d} ${MONTHS[m - 1]}`;
};
export const monthLabel = (ym: string) => {
  const [y, m] = ym.split("-").map(Number);
  return `${MONTHS[m - 1]} ${String(y).slice(2)}`;
};
export const isoDate = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
export const pct = (x: number, digits = 1) => `${(x * 100).toFixed(digits)}%`;

/* ---------------- currency ---------------- */
const CURRENCIES: { code: string; name: string; symbol: string }[] = [
  { code: "LKR", name: "Sri Lankan Rupee", symbol: "Rs " },
  { code: "USD", name: "US Dollar", symbol: "$" },
  { code: "EUR", name: "Euro", symbol: "€" },
  { code: "GBP", name: "British Pound", symbol: "£" },
  { code: "INR", name: "Indian Rupee", symbol: "₹" },
  { code: "AUD", name: "Australian Dollar", symbol: "A$" },
];
interface CurrencyCtx { code: string; setCode: (c: string) => void; money: (lkr: number | null | undefined) => string; perUsd: Record<string, number>; live: boolean }
const Cur = createContext<CurrencyCtx>(null!);

export function CurrencyProvider({ children }: { children: ReactNode }) {
  const [code, setCodeState] = useState(() => localStorage.getItem("cg.currency") ?? "LKR");
  const cfg = useQuery({ queryKey: ["config"], queryFn: api.config, staleTime: Infinity });
  // Live rates (per 1 USD). The company's own LKR rate from the backend is used for LKR.
  const fx = useQuery({
    queryKey: ["fx"],
    queryFn: async () => (await (await fetch("https://open.er-api.com/v6/latest/USD")).json()).rates as Record<string, number>,
    staleTime: 3_600_000,
    retry: 1,
  });
  const perUsd = useMemo<Record<string, number>>(() => ({ ...(fx.data ?? {}), USD: 1, LKR: cfg.data?.lkr_per_usd ?? 300 }), [fx.data, cfg.data]);
  const setCode = (c: string) => { localStorage.setItem("cg.currency", c); setCodeState(c); };
  const money = useCallback((lkr: number | null | undefined) => {
    if (lkr == null || Number.isNaN(lkr)) return "—";
    const cur = CURRENCIES.find(c => c.code === code) ?? CURRENCIES[0];
    const rate = perUsd[code];
    if (code === "LKR" || !rate) return "Rs " + Math.round(lkr).toLocaleString("en-US");
    const v = (lkr / perUsd.LKR) * rate;
    const sign = v < 0 ? "-" : "";
    return sign + cur.symbol + Math.round(Math.abs(v)).toLocaleString("en-US");
  }, [code, perUsd]);
  return <Cur.Provider value={{ code, setCode, money, perUsd, live: !!fx.data }}>{children}</Cur.Provider>;
}
export const useCurrency = () => useContext(Cur);

export function CurrencyButton() {
  const { code, setCode, perUsd, live } = useCurrency();
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!open) return;
    const close = () => setOpen(false);
    window.addEventListener("click", close);
    return () => window.removeEventListener("click", close);
  }, [open]);
  return (
    <div className="curw" onClick={e => e.stopPropagation()}>
      <button className="curb" onClick={() => setOpen(o => !o)} aria-haspopup="menu" aria-expanded={open}>
        {code} <span className="k" style={{ fontSize: 11 }}>▾</span>
      </button>
      {open && (
        <div className="curm" role="menu">
          <div className="k" style={{ padding: "6px 10px" }}>Show amounts in {live ? "(live rates)" : ""}</div>
          {CURRENCIES.map(c => (
            <button key={c.code} className={c.code === code ? "on" : ""} onClick={() => { setCode(c.code); setOpen(false); }}>
              <span>{c.code} · {c.name}</span>
              {c.code !== "LKR" && perUsd[c.code] && <small>Rs {Math.round(perUsd.LKR / perUsd[c.code])}</small>}
            </button>
          ))}
          <div className="k" style={{ padding: "6px 10px", fontWeight: 600 }}>Prices are stored and charged in LKR.</div>
        </div>
      )}
    </div>
  );
}

/* ---------------- toast ---------------- */
const ToastCtx = createContext<(msg: string, error?: boolean) => void>(() => {});
export function ToastProvider({ children }: { children: ReactNode }) {
  const [t, setT] = useState<{ msg: string; error: boolean } | null>(null);
  useEffect(() => {
    if (!t) return;
    const id = setTimeout(() => setT(null), 3200);
    return () => clearTimeout(id);
  }, [t]);
  return (
    <ToastCtx.Provider value={(msg, error = false) => setT({ msg, error })}>
      {children}
      {t && <div className={"toast" + (t.error ? " err" : "")} role="status">{t.msg}</div>}
    </ToastCtx.Provider>
  );
}
export const useToast = () => useContext(ToastCtx);

/* ---------------- the trip being planned (shared by the planner and the route planner) ---------------- */
export interface Draft extends Trip {
  quoteId: string | null;
  client_name: string;
  client_email: string;
  country: string;
}
const nextWeek = () => { const d = new Date(); d.setDate(d.getDate() + 14); return isoDate(d); };
export const newDraft = (): Draft => ({
  quoteId: null, client_name: "", client_email: "", country: "",
  pickup: "Colombo Airport", destinations: [], dropoff: "Colombo Airport",
  start_date: nextWeek(), days: 5, group_size: 2, vehicle: "Car",
});
interface DraftCtx { draft: Draft; update: (p: Partial<Draft>) => void; reset: (d?: Draft) => void }
const DraftContext = createContext<DraftCtx>(null!);
export function DraftProvider({ children }: { children: ReactNode }) {
  const [draft, setDraft] = useState<Draft>(() => {
    try { return { ...newDraft(), ...JSON.parse(sessionStorage.getItem("cg.draft") ?? "{}") }; } catch { return newDraft(); }
  });
  useEffect(() => { sessionStorage.setItem("cg.draft", JSON.stringify(draft)); }, [draft]);
  const update = useCallback((p: Partial<Draft>) => setDraft(d => {
    const next = { ...d, ...p };
    // A bigger group moves up to the smallest vehicle that fits, as in the prototype.
    const cap = VEHICLES.find(v => v.name === next.vehicle)!.capacity;
    if (next.group_size > cap) next.vehicle = VEHICLES.find(v => v.capacity >= next.group_size)?.name ?? "Coach";
    return next;
  }), []);
  return <DraftContext.Provider value={{ draft, update, reset: d => setDraft(d ?? newDraft()) }}>{children}</DraftContext.Provider>;
}
export const useDraft = () => useContext(DraftContext);
export const draftTrip = (d: Draft): Trip => ({
  pickup: d.pickup, destinations: d.destinations, dropoff: d.dropoff, start_date: d.start_date,
  days: d.days, group_size: d.group_size, vehicle: d.vehicle as Vehicle,
});
/** Why the trip can't be priced yet, or null. */
export const tripProblem = (t: Trip) =>
  !t.pickup || !t.dropoff ? "Add a pickup and a drop-off location"
    : !t.destinations.length && t.pickup === t.dropoff ? "Add a destination or a different drop-off location"
      : null;

/** Value that only changes after it stops changing for `ms`. */
export function useDebounced<T>(value: T, ms = 350): T {
  const [v, setV] = useState(value);
  useEffect(() => { const id = setTimeout(() => setV(value), ms); return () => clearTimeout(id); }, [value, ms]);
  return v;
}

export function googleMapsUrl(stops: string[]) {
  const q = (s: string) => encodeURIComponent(s.replace(" (", ", ").replace(/\)$/, "") + ", Sri Lanka");
  let u = `https://www.google.com/maps/dir/?api=1&travelmode=driving&origin=${q(stops[0])}&destination=${q(stops[stops.length - 1])}`;
  if (stops.length > 2) u += "&waypoints=" + stops.slice(1, -1).map(q).join("%7C");
  return u;
}

export const SeasonTag = ({ s }: { s: string }) => <span className={"tag season-" + s}>{s}</span>;
export const MarginTag = ({ m, min }: { m: number; min: number }) => (
  <span className="tag" style={m < min - 0.0005 ? { background: "#FFE3C7", color: "#8A3D00" } : { background: "var(--ice)", color: "var(--deep)" }}>{pct(m)}</span>
);
export const Spinner = () => <span className="spin" aria-label="Loading" />;
export const PageHead = ({ crumb, title, children }: { crumb: string; title: string; children?: ReactNode }) => (
  <div className="ph"><div><div className="k">{crumb}</div><h1>{title}</h1></div><div className="row wrap">{children}</div></div>
);
export const Kpi = ({ k, v, tag, cls, tagStyle }: { k: string; v: ReactNode; tag?: ReactNode; cls?: string; tagStyle?: React.CSSProperties }) => (
  <div className={"wc " + (cls ?? "")}><div className="k">{k}</div><div className="v">{v}</div>{tag != null && <span className="tag" style={tagStyle}>{tag}</span>}</div>
);
export const ErrorBanner = ({ error, retry }: { error: unknown; retry?: () => void }) => (
  <div className="banner err"><Icon name="alert" /> <span style={{ flex: 1 }}>{error instanceof Error ? error.message : String(error)}</span>
    {retry && <button className="btn sm g" onClick={retry}>Try again</button>}</div>
);

/**
 * Opens a saved quotation or booking from the address bar, e.g. /planner?quote=QT-2026-0002
 * or /route?booking=BK-2026-0004, then removes the parameter.
 */
export function useLoadFromUrl() {
  const [params, setParams] = useSearchParams();
  const { reset } = useDraft();
  const quoteId = params.get("quote"), bookingId = params.get("booking");
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!quoteId && !bookingId) return;
    let live = true;
    (async () => {
      try {
        if (quoteId) {
          const q = await api.quote(quoteId);
          if (live) reset({ ...pickTrip(q), quoteId: q.status === "Accepted" ? null : q.id, client_name: q.client_name, client_email: q.client_email ?? "", country: q.country ?? "" });
        } else if (bookingId) {
          const b = (await api.bookings({ limit: "1000" })).find(x => x.id === bookingId);
          if (!b) throw new Error(`Booking ${bookingId} not found`);
          if (live) reset({ ...pickTrip(b), quoteId: null, client_name: b.lead_traveller, client_email: b.email ?? "", country: b.country ?? "" });
        }
      } catch (e) { if (live) setError((e as Error).message); }
      if (live) setParams({}, { replace: true });
    })();
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [quoteId, bookingId]);
  return error;
}
const pickTrip = (t: Trip): Trip => ({
  pickup: t.pickup, destinations: t.destinations, dropoff: t.dropoff, start_date: t.start_date,
  days: t.days, group_size: t.group_size, vehicle: t.vehicle,
});
