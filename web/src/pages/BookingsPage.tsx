import { useState } from "react";
import { useSearchParams } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { api, type Booking } from "../api";
import { BookingDrawer, BookingsTable, STATUS_LABEL, stopsOf } from "../components/Bookings";
import { CurrencyButton, ErrorBanner, Icon, PageHead, Spinner } from "../lib";

const SOURCES = ["All", "Mobile app", "Staff quote"];
const STATUSES = ["All", "Pending", "Confirmed", "Completed", "Declined", "Cancelled"];

function exportCsv(list: Booking[]) {
  const cols: [string, (b: Booking) => unknown][] = [
    ["Booking", b => b.id], ["Created", b => b.created_at.slice(0, 10)], ["Start date", b => b.start_date], ["Days", b => b.days],
    ["Client", b => b.lead_traveller], ["Email", b => b.email], ["Country", b => b.country], ["Route", b => stopsOf(b).join(" > ")],
    ["Vehicle", b => b.vehicle], ["Group size", b => b.group_size], ["Season", b => b.season], ["Distance km", b => Math.round(b.distance_km)],
    ["Source", b => b.source], ["Status", b => STATUS_LABEL[b.status] ?? b.status], ["Handled by", b => b.handled_by], ["Phone", b => b.phone], ["Selling price LKR", b => b.selling_price_lkr],
    ["Predicted cost LKR", b => b.predicted_cost_lkr], ["Profit LKR", b => b.profit_lkr], ["Margin", b => b.margin],
    ["Real cost LKR", b => b.actual_cost_lkr], ["Driver", b => b.driver_name],
  ];
  const esc = (v: unknown) => { const s = v == null ? "" : String(v); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  const csv = [cols.map(c => c[0]).join(","), ...list.map(b => cols.map(c => esc(c[1](b))).join(","))].join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["﻿" + csv], { type: "text/csv" }));
  a.download = `ceylongo-bookings-${new Date().toISOString().slice(0, 10)}.csv`;
  a.click();
  URL.revokeObjectURL(a.href);
}

export default function BookingsPage() {
  const [source, setSource] = useState("All");
  const [params] = useSearchParams();
  const [status, setStatus] = useState(params.get("status") ?? "All");
  const [q, setQ] = useState("");
  const [openId, setOpenId] = useState<string | null>(null);
  const bookings = useQuery({ queryKey: ["bookings"], queryFn: () => api.bookings({ limit: "1000" }) });
  const cfg = useQuery({ queryKey: ["config"], queryFn: api.config, staleTime: Infinity });
  const all = bookings.data ?? [];
  const t = q.trim().toLowerCase();
  const list = all.filter(b =>
    (source === "All" || b.source === source) && (status === "All" || b.status === status) &&
    (!t || [b.id, b.lead_traveller, b.email ?? "", ...stopsOf(b)].some(s => s.toLowerCase().includes(t))));
  const open = all.find(b => b.id === openId);

  return (
    <>
      <PageHead crumb="Transport & Pricing" title="Bookings">
        <CurrencyButton />
        <button className="btn g" disabled={!list.length} onClick={() => exportCsv(list)}><Icon name="download" size={16} /> Export CSV</button>
      </PageHead>
      <div className="row wrap" style={{ marginBottom: 14, gap: 16 }}>
        <div className="row" style={{ gap: 6 }}>{SOURCES.map(f => <button key={f} className={"btn sm g" + (f === source ? " on" : "")} onClick={() => setSource(f)}>{f}</button>)}</div>
        <div className="row" style={{ gap: 6 }}>{STATUSES.map(f => {
          const n = f === "All" ? all.length : all.filter(b => b.status === f).length;
          return <button key={f} className={"btn sm g" + (f === status ? " on" : "")} onClick={() => setStatus(f)}>{f === "Pending" ? "New requests" : f} ({n}){f === "Pending" && n > 0 && <span className="cnt" style={{ marginLeft: 4, background: "var(--o)", color: "#fff", borderRadius: 99, padding: "0 6px" }}>!</span>}</button>;
        })}</div>
        <div className="srwrap" style={{ maxWidth: 320, background: "#fff", border: "1.5px solid var(--line)" }}>
          <Icon name="search" size={16} /><input value={q} onChange={e => setQ(e.target.value)} placeholder="Search client, booking or place…" aria-label="Search bookings" />
        </div>
      </div>
      {bookings.isError && <ErrorBanner error={bookings.error} retry={() => bookings.refetch()} />}
      <div className="wc">
        <div className="row sp" style={{ marginBottom: 6 }}><span className="k">{list.length} booking{list.length === 1 ? "" : "s"} · click a row to confirm or decline a new request, contact the client, assign a driver or record the real cost</span>{bookings.isFetching && <Spinner />}</div>
        {bookings.isPending ? <div className="empty"><Spinner /></div> : <BookingsTable list={list} minMargin={cfg.data?.margin ?? 0.175} onOpen={b => setOpenId(b.id)} />}
      </div>
      {open && <BookingDrawer key={open.id} booking={open} onClose={() => setOpenId(null)} />}
    </>
  );
}
