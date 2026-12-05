import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { HBars } from "../components/Charts";
import { ErrorBanner, Kpi, PageHead, Spinner, fmtDate } from "../lib";

export default function ModelsPage() {
  const m = useQuery({ queryKey: ["metrics"], queryFn: api.metrics });
  if (m.isError) return <><PageHead crumb="System" title="Model Evaluation" /><ErrorBanner error={m.error} retry={() => m.refetch()} /></>;
  if (!m.data) return <><PageHead crumb="System" title="Model Evaluation" /><div className="empty"><Spinner /></div></>;
  const d = m.data;
  const names = Object.keys(d.models);
  const best = d.models[d.best_model];
  const fmt = (v: number) => "Rs " + Math.round(v).toLocaleString("en-US");

  return (
    <>
      <PageHead crumb="System" title="Model Evaluation">
        <span className="tag" style={{ background: "var(--ice)", color: "var(--deep)", fontSize: 12 }}>Trained {fmtDate(d.trained_at)} · scikit-learn {d.sklearn_version}</span>
      </PageHead>

      <div className="g g4">
        <Kpi k="Model used for prices" v={d.best_model} cls="yel" tag="Lowest error" tagStyle={{ background: "#023047", color: "#fff" }} />
        <Kpi k="Average error (MAPE) on 2026 trips" v={best.mape.toFixed(1) + "%"} tag={`Target ≤ ${d.targets.mape_max}%`} tagStyle={{ background: "var(--ice)", color: "var(--deep)" }} />
        <Kpi k="R² on 2026 trips" v={best.r2.toFixed(3)} tag={`Target ≥ ${d.targets.r2_min}`} tagStyle={{ background: "var(--ice)", color: "var(--deep)" }} />
        <Kpi k="Towns never seen in training" v={(d.unseen_places_mape ?? 0).toFixed(1) + "%"} tag="Average error" cls="navy" tagStyle={{ background: "#FFB703", color: "#023047" }} />
      </div>

      <div className="g g2" style={{ marginTop: 16, alignItems: "start" }}>
        <div className="wc">
          <b>Transport cost models</b>
          <div className="tw"><table style={{ marginTop: 6 }}>
            <thead><tr><th>Model</th><th className="num">MAE</th><th className="num">RMSE</th><th className="num">MAPE</th><th className="num">R²</th><th /></tr></thead>
            <tbody>{names.map(n => {
              const s = d.models[n];
              return (
                <tr key={n}><td>{n}</td><td className="num">{fmt(s.mae)}</td><td className="num">{fmt(s.rmse)}</td><td className="num">{s.mape.toFixed(2)}%</td><td className="num">{s.r2.toFixed(3)}</td>
                  <td>{n === d.best_model ? <span className="tag" style={{ background: "#FFB703" }}>Selected</span> : n.startsWith("Rate card") ? <span className="tag">Manual method</span> : null}</td></tr>
              );
            })}</tbody>
          </table></div>
          <div className="k" style={{ marginTop: 14, fontWeight: 600, lineHeight: 1.6 }}>
            Dataset {d.dataset}: {d.rows.toLocaleString()} trips. Time-based split ({d.split}): trained on {d.train_rows.toLocaleString()} trips,
            tested on {d.test_rows.toLocaleString()} later trips it never saw. Settings tuned with 5-fold cross-validation.
            The rate card is the staff's manual method (a fixed rupees-per-km rate per vehicle). Likely price range shown to clients: ±{d.range_pct}%.
          </div>
        </div>
        <div className="wc">
          <b>Average error (MAPE) – lower is better</b>
          <div style={{ marginTop: 14 }}><HBars rows={names.map(n => ({ label: n, value: d.models[n].mape }))} highlight={d.best_model} format={v => v.toFixed(1) + "%"} /></div>
        </div>
      </div>

      <div className="g g2" style={{ marginTop: 16, alignItems: "start" }}>
        <div className="wc">
          <b>What drives the cost (feature importance)</b>
          <div style={{ marginTop: 14 }}><HBars rows={d.feature_importance.slice(0, 10).map(f => ({ label: f.feature, value: f.importance }))} format={v => (v * 100).toFixed(1) + "%"} /></div>
        </div>
        {d.unseen_places && (
          <div className="wc">
            <b>Pricing towns the model has never seen</b>
            <div className="k" style={{ margin: "6px 0 4px", fontWeight: 600 }}>Every trip to the place was removed from training; the model was then tested on exactly those trips.</div>
            <div className="tw"><table>
              <thead><tr><th>Place left out</th><th className="num">Test trips</th><th className="num">MAPE</th><th className="num">R²</th></tr></thead>
              <tbody>{d.unseen_places.map(u => (
                <tr key={u.held_out.join()}><td>{u.held_out.join(" + ")}</td><td className="num">{u.trips.toLocaleString()}</td><td className="num">{u.mape.toFixed(1)}%</td><td className="num">{u.r2.toFixed(3)}</td></tr>
              ))}</tbody>
            </table></div>
          </div>
        )}
      </div>
    </>
  );
}
