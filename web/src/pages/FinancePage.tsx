import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { BookingDrawer, BookingsTable } from "../components/Bookings";
import { BarChart, Donut, Legend } from "../components/Charts";
import { CurrencyButton, ErrorBanner, Kpi, PageHead, fmtDate, isoDate, monthLabel, pct, useCurrency } from "../lib";

const COLORS = ["#FFB703", "#023047", "#219EBC", "#FB8500", "#8ECAE6"];
type Period = "This month" | "Next 3 months" | "This year" | "All";

function range(p: Period): [string | undefined, string | undefined] {
  const now = new Date();
  if (p === "This month") return [isoDate(new Date(now.getFullYear(), now.getMonth(), 1)), isoDate(new Date(now.getFullYear(), now.getMonth() + 1, 0))];
  if (p === "Next 3 months") return [isoDate(now), isoDate(new Date(now.getFullYear(), now.getMonth() + 3, now.getDate()))];
  if (p === "This year") return [`${now.getFullYear()}-01-01`, `${now.getFullYear()}-12-31`];
  return [undefined, undefined];
}

export default function FinancePage() {
  const [period, setPeriod] = useState<Period>("All");
  const [openId, setOpenId] = useState<string | null>(null);
  const { money } = useCurrency();
  const [from, to] = range(period);
  const fin = useQuery({ queryKey: ["finance", from, to], queryFn: () => api.finance(from, to) });
  const bookings = useQuery({ queryKey: ["bookings"], queryFn: () => api.bookings({ limit: "1000" }) });
  const f = fin.data;
  const inPeriod = (bookings.data ?? []).filter(b => (!from || b.start_date >= from) && (!to || b.start_date <= to));
  const open = inPeriod.find(b => b.id === openId);
  const minM = f?.margin ?? 0.175;

  return (
    <>
      <PageHead crumb="Transport & Pricing" title="Financial Dashboard">
        <CurrencyButton />
        {(["This month", "Next 3 months", "This year", "All"] as Period[]).map(p => (
          <button key={p} className={"btn sm g" + (p === period ? " on" : "")} onClick={() => setPeriod(p)}>{p}</button>
        ))}
      </PageHead>
      {fin.isError && <ErrorBanner error={fin.error} retry={() => fin.refetch()} />}
      <div className="k" style={{ marginBottom: 12 }}>Pending and confirmed bookings by trip start date (declined and cancelled ones are left out){from ? `, ${fmtDate(from)} – ${fmtDate(to!)}` : ""}. Cost = cost predicted by the model when the trip was booked.</div>

      <div className="g g4">
        <Kpi k="Expected revenue" v={money(f?.totals.revenue_lkr)} tag={`${f?.totals.bookings ?? 0} bookings · ${f?.totals.travellers ?? 0} travellers`} cls="navy" tagStyle={{ background: "#FFB703", color: "#023047" }} />
        <Kpi k="Predicted transport cost" v={money(f?.totals.cost_lkr)} tag="From the cost model" />
        <Kpi k="Expected profit" v={money(f?.totals.profit_lkr)} tag={"Margin " + pct(f?.totals.margin ?? 0)} cls="yel" tagStyle={{ background: "#023047", color: "#fff" }} />
        <Kpi k="Bookings below the 17.5% rule" v={f?.low_margin_bookings.length ?? 0} tag={`All trips priced at ${pct(minM)}`} tagStyle={{ background: "#FFE3C7", color: "#8A3D00" }} />
      </div>

      <div className="g g2" style={{ marginTop: 16 }}>
        <div className="wc">
          <b>Monthly revenue vs transport cost</b>
          <BarChart labels={(f?.monthly ?? []).map(m => monthLabel(m.month))}
            series={[(f?.monthly ?? []).map(m => m.revenue_lkr), (f?.monthly ?? []).map(m => m.cost_lkr)]}
            colors={["#023047", "#FFB703"]} format={money} />
          <Legend items={[["#023047", "Revenue"], ["#FFB703", "Transport cost"]]} />
        </div>
        <div className="wc">
          <b>Profit by vehicle type</b>
          {f?.by_vehicle.length ? (
            <div className="row wrap" style={{ gap: 24, marginTop: 18 }}>
              <Donut size={170} parts={f.by_vehicle.map((v, i) => ({ label: v.vehicle, value: v.profit_lkr, color: COLORS[i % COLORS.length] }))} />
              <div style={{ display: "flex", flexDirection: "column", gap: 10, fontSize: 13, fontWeight: 700 }}>
                {f.by_vehicle.map((v, i) => <span key={v.vehicle}><span className="lg" style={{ background: COLORS[i % COLORS.length] }} />{v.vehicle} · {money(v.profit_lkr)} <span className="k">({v.bookings} · {pct(v.margin)})</span></span>)}
              </div>
            </div>
          ) : <div className="empty">No bookings in this period.</div>}
          {f && f.by_source.length > 0 && (
            <>
              <b style={{ display: "block", marginTop: 20 }}>Where bookings come from</b>
              {f.by_source.map(s => (
                <div className="li" key={s.source}><span>{s.source} <span className="k">· {s.bookings} bookings</span></span><b>{money(s.revenue_lkr)} · profit {money(s.profit_lkr)}</b></div>
              ))}
            </>
          )}
        </div>
      </div>

      {f && f.low_margin_bookings.length > 0 && (
        <div className="wc" style={{ marginTop: 16 }}>
          <b>Low-margin bookings (below {pct(minM)})</b>
          <div className="tw"><table>
            <thead><tr><th>Booking</th><th>Client</th><th>Start</th><th>Vehicle</th><th className="num">Revenue</th><th className="num">Cost</th><th>Margin</th></tr></thead>
            <tbody>{f.low_margin_bookings.map(b => (
              <tr key={b.id} className="click" onClick={() => setOpenId(b.id)}><td>{b.id}</td><td>{b.client}</td><td>{fmtDate(b.start_date)}</td><td>{b.vehicle}</td>
                <td className="num">{money(b.revenue_lkr)}</td><td className="num">{money(b.cost_lkr)}</td><td><span className="tag" style={{ background: "#FFE3C7", color: "#8A3D00" }}>{pct(b.margin)}</span></td></tr>
            ))}</tbody>
          </table></div>
        </div>
      )}

      <div className="wc" style={{ marginTop: 16 }}>
        <b>Bookings & profit margin</b>
        <BookingsTable list={inPeriod} minMargin={minM} onOpen={b => setOpenId(b.id)} />
      </div>
      {open && <BookingDrawer key={open.id} booking={open} onClose={() => setOpenId(null)} />}
    </>
  );
}
