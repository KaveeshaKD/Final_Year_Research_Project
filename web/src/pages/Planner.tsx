import { useNavigate } from "react-router";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, VEHICLES, type Prediction, type Vehicle } from "../api";
import { TripEditor } from "../components/PlaceSearch";
import {
  useLoadFromUrl, CurrencyButton, ErrorBanner, Icon, PageHead, SeasonTag, Spinner, draftTrip, fmtShort, pct, tripProblem,
  useCurrency, useDebounced, useDraft, useToast,
} from "../lib";

export default function Planner() {
  const loadError = useLoadFromUrl();
  const { draft, update, reset } = useDraft();
  const { money } = useCurrency();
  const toast = useToast();
  const nav = useNavigate();
  const qc = useQueryClient();
  const cfg = useQuery({ queryKey: ["config"], queryFn: api.config, staleTime: Infinity });
  const MARGIN = cfg.data?.margin ?? 0.175; // company rule: the same margin on every trip

  const trip = draftTrip(draft);
  const problem = tripProblem(trip);
  const dTrip = useDebounced(trip, 350);
  const pred = useQuery({
    queryKey: ["predict", dTrip],
    queryFn: () => api.predict(dTrip),
    enabled: !tripProblem(dTrip),
    placeholderData: keepPreviousData,
    staleTime: 300_000,
  });
  const p: Prediction | undefined = problem ? undefined : pred.data;
  const cost = p?.cost_lkr ?? 0;
  const price = p?.selling_price_lkr ?? 0;
  const profit = price - cost;
  const margin = p?.margin ?? 0;

  const save = useMutation({
    mutationFn: (status: "Draft" | "Sent") => {
      const body = {
        ...trip, status, client_name: draft.client_name.trim(), client_email: draft.client_email.trim() || null,
        country: draft.country.trim() || null,
      };
      return draft.quoteId ? api.replaceQuote(draft.quoteId, body) : api.createQuote(body);
    },
    onSuccess: q => {
      qc.invalidateQueries({ queryKey: ["quotes"] });
      toast(q.status === "Sent" ? `Quotation ${q.id} saved as sent to ${q.client_name}` : `Draft ${q.id} saved`);
      reset();
      nav("/quotes");
    },
    onError: e => toast((e as Error).message, true),
  });
  const canSave = !!p && !problem && draft.client_name.trim().length > 0 && price > 0;

  return (
    <>
      <PageHead crumb={"Transport & Pricing / " + (draft.quoteId ?? "New quotation")} title="Travel Budget Planner">
        <span className="tag" style={{ background: "var(--ice)", color: "var(--deep)", fontSize: 12 }}>Model: {p?.model ?? cfg.data?.model ?? "…"}</span>
        <CurrencyButton />
        {(draft.quoteId || draft.destinations.length > 0 || draft.client_name) && (
          <button className="btn g" onClick={() => reset()}><Icon name="plus" size={16} /> New quotation</button>
        )}
      </PageHead>
      {loadError && <ErrorBanner error={loadError} />}

      <div className="g g2" style={{ alignItems: "start" }}>
        {/* ---------- left: client and trip ---------- */}
        <div className="wc">
          <b>Client trip requirements</b>
          <div className="fg" style={{ marginTop: 4 }}>
            <div><label className="lbl" htmlFor="qc">Client name *</label><input id="qc" className="wf" value={draft.client_name} onChange={e => update({ client_name: e.target.value })} /></div>
            <div><label className="lbl" htmlFor="qe">Email</label><input id="qe" className="wf" type="email" value={draft.client_email} onChange={e => update({ client_email: e.target.value })} /></div>
            <div><label className="lbl" htmlFor="qo">Country</label><input id="qo" className="wf" value={draft.country} onChange={e => update({ country: e.target.value })} /></div>
          </div>

          <TripEditor draft={draft} update={update} />

          {p?.best_order && p.best_order.destinations.join() !== draft.destinations.join() && (
            <div className="banner info" style={{ margin: "10px 0 0" }}>
              <Icon name="route" /><span style={{ flex: 1 }}><b>Shorter route: save {Math.round(p.best_order.saves_km)} km</b><br />{p.best_order.destinations.join(" → ")}</span>
              <button className="btn sm" onClick={() => update({ destinations: p.best_order!.destinations })}>Use this order</button>
            </div>
          )}
          <div className="sm mut" style={{ marginTop: 8, fontWeight: 600 }}>
            {problem ?? (p ? <>≈ {Math.round(p.distance_km)} km {p.on_roads ? "by road" : "(estimated, router offline)"} · about {Math.round(p.driving_hours)} h driving · <button className="link sm" onClick={() => nav("/route")}>Open in route planner →</button></> : "Working out the route…")}
          </div>

          <div className="fg" style={{ marginTop: 4 }}>
            <div><label className="lbl" htmlFor="qd">Start date</label><input id="qd" type="date" className="wf" value={draft.start_date} onChange={e => e.target.value && update({ start_date: e.target.value })} /></div>
            <div><label className="lbl" htmlFor="qn">Days</label><input id="qn" type="number" min={1} max={30} className="wf" value={draft.days} onChange={e => update({ days: Math.min(30, Math.max(1, +e.target.value || 1)) })} /></div>
            <div><label className="lbl" htmlFor="qp">Group size</label><input id="qp" type="number" min={1} max={45} className="wf" value={draft.group_size} onChange={e => update({ group_size: Math.min(45, Math.max(1, +e.target.value || 1)) })} /></div>
            <div><label className="lbl" htmlFor="qv">Vehicle type</label>
              <select id="qv" className="wf" value={draft.vehicle} onChange={e => update({ vehicle: e.target.value as Vehicle })}>
                {VEHICLES.map(v => <option key={v.name} value={v.name} disabled={v.capacity < draft.group_size}>{v.name} (≤{v.capacity})</option>)}
              </select></div>
            <div><span className="lbl">Season (set automatically)</span><div className="wf row sp" title="From the start date and the stops">{p ? <SeasonTag s={p.season} /> : "—"}<span className="k">from dates</span></div></div>
          </div>

          {p && (
            <div className="wc soft" style={{ marginTop: 14, padding: "12px 16px" }}>
              <div className="row sp"><b style={{ fontSize: 13 }}>Season at each stop</b><span className="k">day by day</span></div>
              {p.stops.map((s, i) => (
                <div className="li" key={i} style={{ padding: "7px 0", fontSize: 13 }}>
                  <span>{s.role === "pickup" ? "Pickup · " : s.role === "dropoff" ? "Drop-off · " : `${i}. `}{s.name} <span className="k">· {fmtShort(s.date)} · {s.region}</span></span>
                  <SeasonTag s={s.season} />
                </div>
              ))}
            </div>
          )}
        </div>

        {/* ---------- right: prediction and pricing ---------- */}
        <div className="col">
          {pred.isError && !problem && <ErrorBanner error={pred.error} retry={() => pred.refetch()} />}
          <div className="wc yel">
            <div className="row sp wrap"><span className="pill">Predicted transport cost</span>
              {p && <span className="k">Likely {money(p.cost_low_lkr)} – {money(p.cost_high_lkr)} (±{p.range_pct}%)</span>}
              {pred.isFetching && <Spinner />}</div>
            <div style={{ fontSize: 46, fontWeight: 800, margin: "8px 0" }}>{p ? money(cost) : "—"}</div>
            {p?.all_models && (
              <div style={{ display: "grid", gridTemplateColumns: "repeat(3,1fr)", gap: 8 }}>
                {Object.entries(p.all_models).map(([n, v]) => {
                  const sel = n === p.model;
                  return (
                    <div key={n} style={{ borderRadius: 14, padding: 10, ...(sel ? { background: "#023047", color: "#fff" } : { background: "rgba(255,255,255,.55)" }) }}>
                      <div style={{ fontSize: 11, fontWeight: 700, color: sel ? "#FFB703" : "#5a4300" }}>{n}{sel ? " ✓" : ""}</div><b>{money(v)}</b>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {p && (
            <div className="wc">
              <b>Cost breakdown</b>
              {p.breakdown.map(b => (
                <div className="li" key={b.key}><span>{b.key === "fuel" ? `Fuel · ${p.fuel_type} at Rs ${p.fuel_price_lkr}/L` : b.label}</span>
                  <b>{b.key === "season_adjustment" && b.lkr > 0 ? "+" : ""}{money(b.lkr)}</b></div>
              ))}
              <div className="li" style={{ fontWeight: 800 }}><span>Total transport cost</span><b>{money(cost)}</b></div>
            </div>
          )}

          <div className="wc">
            <b>Pricing & profit</b>
            <div className="row sp wrap" style={{ marginTop: 10, gap: 12, background: "var(--bg)", borderRadius: 16, padding: "12px 16px" }}>
              <span><span className="k">Selling price to the client</span>
                <div style={{ fontSize: 28, fontWeight: 800 }}>{p ? money(price) : "—"}</div></span>
              <span className="tag" style={{ background: "#023047", color: "#fff", fontSize: 12 }}>{pct(MARGIN)} profit margin</span>
            </div>
            <div style={{ marginTop: 8 }}>
              <div className="li"><span>Predicted transport cost</span><b>{p ? money(cost) : "—"}</b></div>
              <div className="li"><span>Selling price</span><b>{p ? money(price) : "—"}</b></div>
              <div className="li"><span>Expected profit</span><b style={{ color: profit < 0 ? "var(--warn)" : "var(--deep)" }}>{p ? money(profit) : "—"}</b></div>
              <div className="li"><span>Profit margin</span><b style={{ color: "var(--deep)" }}>{p ? pct(margin) : "—"}</b></div>
            </div>
            <div className="bar" style={{ height: 12, marginTop: 6 }}>
              <i style={{ width: `${Math.max(0, Math.min(100, (1 - margin) * 100))}%`, background: "#023047" }} />
              <i style={{ width: `${Math.max(0, margin * 100)}%`, background: "#219EBC" }} />
            </div>
            <div className="k" style={{ marginTop: 6 }}>Company rule: every booking and quotation is priced with a {pct(MARGIN)} profit margin (selling price = cost ÷ {(1 - MARGIN).toFixed(3)}), the same as in the tourist app.</div>
            {!draft.client_name.trim() && p && <div className="k" style={{ marginTop: 12 }}>Enter the client's name to save the quotation.</div>}
            <div className="row wrap" style={{ marginTop: 16 }}>
              <button className="btn g" disabled={!canSave || save.isPending} onClick={() => save.mutate("Draft")}>Save draft</button>
              <button className="btn o" disabled={!canSave || save.isPending} onClick={() => save.mutate("Sent")}><Icon name="ext" size={16} /> Mark as sent to client</button>
            </div>
          </div>

          {p && (
            <div className="wc">
              <b>Same trip in other vehicles</b>
              {p.vehicles.map(v => (
                <div className="li" key={v.vehicle}>
                  <span>{v.vehicle} <span className="k">· up to {v.capacity}</span></span>
                  {v.fits ? <span className="row" style={{ gap: 8 }}><span className="k">cost {money(v.cost_lkr)}</span><b>{money(v.selling_price_lkr)}</b>
                    {v.vehicle !== draft.vehicle && <button className="btn g sm" onClick={() => update({ vehicle: v.vehicle })}>Use</button>}</span>
                    : <span className="k">too small for {draft.group_size}</span>}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </>
  );
}
