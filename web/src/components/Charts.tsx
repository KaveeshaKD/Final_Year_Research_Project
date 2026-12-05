/* Small SVG charts in the prototype's style (no chart library needed). */

export function BarChart({ labels, series, colors, format, height = 230 }: {
  labels: string[]; series: number[][]; colors: string[]; format: (v: number) => string; height?: number;
}) {
  const W = 640;
  const max = Math.max(1, ...series.flat()) * 1.12;
  const n = Math.max(labels.length, 1);
  const gw = (W - 20) / n;
  const bw = Math.min(26, (gw - 14) / series.length - 4);
  const y = (v: number) => height - 24 - (v / max) * (height - 40);
  if (!labels.length) return <div className="empty">No bookings in this period yet.</div>;
  return (
    <svg viewBox={`0 0 ${W} ${height}`} width="100%" height={height} role="img" aria-label="Bar chart">
      <g stroke="#EDF2F5">{[.25, .5, .75, 1].map(f => <line key={f} x1="0" x2={W} y1={y((max * f) / 1.12)} y2={y((max * f) / 1.12)} />)}</g>
      {labels.map((l, i) => {
        const x0 = 10 + i * gw + (gw - series.length * (bw + 4)) / 2;
        return (
          <g key={l}>
            {series.map((s, j) => (
              <rect key={j} x={x0 + j * (bw + 4)} y={y(Math.max(s[i], 0))} width={bw} height={height - 24 - y(Math.max(s[i], 0))} rx="5" fill={colors[j]}>
                <title>{`${l}: ${format(s[i])}`}</title>
              </rect>
            ))}
            <text x={10 + i * gw + gw / 2} y={height - 6} textAnchor="middle" fontSize="11" fill="#4A6575" fontFamily="Manrope">{l}</text>
          </g>
        );
      })}
    </svg>
  );
}

export function Donut({ parts, size = 160 }: { parts: { label: string; value: number; color: string }[]; size?: number }) {
  const tot = parts.reduce((s, p) => s + Math.max(p.value, 0), 0) || 1;
  let off = 25;
  return (
    <svg width={size} height={size} viewBox="0 0 42 42" role="img" aria-label={parts.map(p => `${p.label} ${Math.round((p.value / tot) * 100)}%`).join(", ")}>
      <circle cx="21" cy="21" r="15.9" fill="none" stroke="#EDF2F5" strokeWidth="6" />
      {parts.map(p => {
        const d = (Math.max(p.value, 0) / tot) * 100;
        const el = <circle key={p.label} cx="21" cy="21" r="15.9" fill="none" stroke={p.color} strokeWidth="6" strokeDasharray={`${d} ${100 - d}`} strokeDashoffset={off} />;
        off -= d;
        return el;
      })}
    </svg>
  );
}

export function HBars({ rows, highlight, format }: { rows: { label: string; value: number }[]; highlight?: string; format: (v: number) => string }) {
  const max = Math.max(...rows.map(r => r.value), 1e-9);
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
      {rows.map(r => (
        <div key={r.label}>
          <div className="row sp sm" style={{ fontWeight: 700 }}><span>{r.label}</span><span>{format(r.value)}</span></div>
          <div className="bar" style={{ height: 12, marginTop: 5 }}>
            <i style={{ width: `${(r.value / max) * 100}%`, background: r.label === highlight ? "#FFB703" : "#219EBC" }} />
          </div>
        </div>
      ))}
    </div>
  );
}

export const Legend = ({ items }: { items: [string, string][] }) => (
  <div className="legend">{items.map(([c, l]) => <span key={l}><span className="lg" style={{ background: c }} />{l}</span>)}</div>
);
