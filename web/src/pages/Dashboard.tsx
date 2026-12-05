import { useState } from "react";
import { useNavigate } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { BookingDrawer, BookingsTable } from "../components/Bookings";
import { BarChart, Legend } from "../components/Charts";
import { CurrencyButton, ErrorBanner, Icon, Kpi, PageHead, isoDate, monthLabel, pct, useCurrency, useDraft } from "../lib";

const greeting = () => { const h = new Date().getHours(); return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening"; };

export default function Dashboard() {
  const nav = useNavigate();
  const { reset } = useDraft();
  const { money } = useCurrency();
  const [openId, setOpenId] = useState<string | null>(null);
  const today = isoDate(new Date());
  const fin = useQuery({ queryKey: ["finance", today, undefined], queryFn: () => api.finance(today) }); // upcoming trips
  const finAll = useQuery({ queryKey: ["finance", undefined, undefined], queryFn: () => api.finance() });
  const bookings = useQuery({ queryKey: ["bookings"], queryFn: () => api.bookings({ limit: "1000" }) });
  const quotes = useQuery({ queryKey: ["quotes"], queryFn: api.quotes });
  const metrics = useQuery({ queryKey: ["metrics"], queryFn: api.metrics, staleTime: Infinity });

  const all = bookings.data ?? [];
  const upcoming = all.filter(b => b.status === "Confirmed" && b.start_date >= today);
  const requests = all.filter(b => b.status === "Pending").sort((a, b) => a.start_date.localeCompare(b.start_date));
  const fromApp = upcoming.filter(b => b.source === "Mobile app").length;
  const needDriver = upcoming.filter(b => !b.driver_name).length;
  const sent = (quotes.data ?? []).filter(q => q.status === "Sent");
  const t = fin.data?.totals;
  const monthly = finAll.data?.monthly.slice(-8) ?? [];
  const open = all.find(b => b.id === openId);
  const best = metrics.data ? metrics.data.models[metrics.data.best_model] : undefined;

  return (
    <>
      <PageHead crumb={new Date().toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "short", year: "numeric" })} title={greeting()}>
        <CurrencyButton />
        <button className="btn" onClick={() => { reset(); nav("/planner"); }}><Icon name="plus" size={16} /> New quotation</button>
      </PageHead>
      {(bookings.isError || fin.isError) && <ErrorBanner error={bookings.error ?? fin.error} retry={() => { bookings.refetch(); fin.refetch(); }} />}

      {requests.length > 0 && (
        <div className="wc decide" style={{ marginBottom: 16 }}>
          <div className="row sp"><b><Icon name="inbox" /> {requests.length} new booking request{requests.length === 1 ? "" : "s"} from the mobile app</b>
            <button className="link sm" onClick={() => nav("/bookings?status=Pending")}>See all →</button></div>
          <div className="k" style={{ margin: "4px 0 6px" }}>Tourists are waiting for you to confirm or decline. Open a request to check the trip, contact the client and decide.</div>
          <BookingsTable list={requests.slice(0, 5)} minMargin={fin.data?.margin ?? 0.175} onOpen={b => setOpenId(b.id)} />
        </div>
      )}

      <div className="g g4">
        <Kpi k="Upcoming bookings" v={upcoming.length} tag={`${fromApp} from the mobile app`} cls="yel" tagStyle={{ background: "#023047", color: "#fff" }} />
        <Kpi k="Expected profit (upcoming trips)" v={money(t?.profit_lkr)} tag={"Margin " + pct(t?.margin ?? 0)} tagStyle={{ background: "var(--ice)", color: "var(--deep)" }} />
        <Kpi k="Quotations waiting for the client" v={sent.length} tag={sent.length ? "Follow up" : "None open"} tagStyle={{ background: "var(--ice)", color: "var(--deep)" }} />
        <Kpi k="Trips without a driver" v={needDriver} tag={needDriver ? "Assign drivers" : "All assigned"} cls="navy" tagStyle={{ background: needDriver ? "#FB8500" : "#219EBC", color: "#fff" }} />
      </div>

      <div className="g g2" style={{ marginTop: 16 }}>
        <div className="wc">
          <div className="row sp"><b>Revenue vs transport cost by month</b><button className="link sm" onClick={() => nav("/finance")}>Financial dashboard →</button></div>
          <BarChart labels={monthly.map(m => monthLabel(m.month))} series={[monthly.map(m => m.revenue_lkr), monthly.map(m => m.cost_lkr)]} colors={["#023047", "#FFB703"]} format={money} />
          <Legend items={[["#023047", "Revenue"], ["#FFB703", "Transport cost"]]} />
        </div>
        <div className="col">
          {[
            ["calc", "Travel Budget Planner", "Price a client's trip with the trained model at the 17.5% margin", "/planner"],
            ["map", "Route Planner", "Real road route, driving times and the shortest visiting order", "/route"],
            ["cpu", "Model Evaluation", best ? `${metrics.data!.best_model}: error ${best.mape.toFixed(1)}% · R² ${best.r2.toFixed(3)} on 2026 trips` : "Accuracy of the cost models", "/model"],
          ].map(([ic, title, text, to]) => (
            <button key={to} className="wc row" style={{ border: 0, textAlign: "left", alignItems: "flex-start" }} onClick={() => nav(to)}>
              <span style={{ width: 44, height: 44, borderRadius: 14, background: "#FFB703", display: "flex", alignItems: "center", justifyContent: "center", flex: "none" }}><Icon name={ic} /></span>
              <span><b>{title}</b><div className="k" style={{ marginTop: 4 }}>{text}</div></span>
            </button>
          ))}
        </div>
      </div>

      <div className="wc" style={{ marginTop: 16 }}>
        <div className="row sp"><b>Next trips</b><button className="link sm" onClick={() => nav("/bookings")}>All bookings →</button></div>
        <BookingsTable list={[...upcoming].sort((a, b) => a.start_date.localeCompare(b.start_date)).slice(0, 6)} minMargin={fin.data?.margin ?? 0.175} onOpen={b => setOpenId(b.id)} />
      </div>
      {open && <BookingDrawer key={open.id} booking={open} onClose={() => setOpenId(null)} />}
    </>
  );
}
