import {
  Area, Bar, BarChart, CartesianGrid, Cell, ComposedChart, ErrorBar, LabelList, Legend as RLegend, Line, LineChart,
  ReferenceArea, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import type { Point, Thresholds } from './types'
import { C, ClassTag, MN, MNL, fmt } from './ui'

const axis = { fontSize: 11, fill: C.m, fontWeight: 600 }
const grid = <CartesianGrid stroke={C.line} vertical={false} />

function ThresholdLines({ t }: { t: Thresholds }) {
  return <>
    <ReferenceLine y={t.low_upper} stroke={C.m} strokeDasharray="3 5" strokeOpacity={0.7}
      label={{ value: `Low < ${fmt(t.low_upper)}`, position: 'insideTopRight', fill: C.m, fontSize: 10, fontWeight: 700 }} />
    <ReferenceLine y={t.high_lower} stroke={C.n} strokeDasharray="3 5" strokeOpacity={0.7}
      label={{ value: `High ≥ ${fmt(t.high_lower)}`, position: 'insideTopRight', fill: C.n, fontSize: 10, fontWeight: 700 }} />
  </>
}

function PointTip({ active, payload }: { active?: boolean; payload?: { payload: Point & Record<string, unknown> }[] }) {
  if (!active || !payload?.length) return null
  const p = payload[0].payload
  return (
    <div className="tip">
      <b>{MNL[p.month - 1]} {p.year}</b>
      <div>{fmt(p.v)} tourists · {p.act ? 'actual' : 'forecast'}</div>
      {!p.act && <div className="mut">Likely {fmt(p.lo)} – {fmt(p.hi)}</div>}
      <div style={{ marginTop: 6 }}><ClassTag c={p.cls} /></div>
    </div>
  )
}

/** Actual vs forecast timeline with likely range and demand thresholds. */
export function TrendChart({ pts, t, sel, onPick, height = 300 }: { pts: Point[]; t: Thresholds; sel?: string; onPick?: (p: Point) => void; height?: number }) {
  const lastAct = pts.map(p => p.act).lastIndexOf(true)
  const data = pts.map((p, i) => ({
    ...p,
    key: p.period,
    actual: p.act ? p.v : null,
    forecast: !p.act || i === lastAct ? p.v : null,
    band: !p.act ? [p.lo, p.hi] : i === lastAct && lastAct < pts.length - 1 ? [p.v, p.v] : null,
  }))
  const firstFc = pts.find(p => !p.act)
  const tick = ({ x, y, payload }: TickArgs) => {
    const value = String(payload?.value ?? '')
    const [yy, mm] = value.split('-')
    const on = value === sel
    return <g transform={`translate(${x},${y})`}>
      <text y={10} textAnchor="middle" fontSize={10} fontWeight={on ? 800 : 500} fill={C.m}>{MN[+mm - 1]}</text>
      {(+mm === 1 || value === pts[0]?.period) && <text y={24} textAnchor="middle" fontSize={10} fontWeight={700} fill={C.n}>{yy}</text>}
    </g>
  }
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ComposedChart data={data} margin={{ top: 16, right: 12, left: 0, bottom: 14 }}
        onClick={(e: { activeLabel?: string | number }) => { const p = pts.find(q => q.period === e?.activeLabel); if (p && onPick) onPick(p) }}>
        {grid}
        <XAxis dataKey="key" tick={tick} interval={0} tickLine={false} axisLine={{ stroke: C.line }} height={34} />
        <YAxis tick={axis} tickLine={false} axisLine={false} width={44} />
        {sel && <ReferenceArea x1={sel} x2={sel} fill="#FFF1CC" fillOpacity={1} ifOverflow="extendDomain" />}
        <ThresholdLines t={t} />
        {firstFc && lastAct >= 0 && <ReferenceLine x={firstFc.period} stroke={C.s} strokeDasharray="4 4"
          label={{ value: 'Forecast →', position: 'insideTopLeft', fill: C.m, fontSize: 11, fontWeight: 700 }} />}
        <Area dataKey="band" stroke="none" fill={C.y} fillOpacity={0.3} isAnimationActive={false} connectNulls={false} />
        <Line dataKey="actual" stroke={C.n} strokeWidth={3} dot={false} activeDot={{ r: 5 }} isAnimationActive={false} connectNulls={false} />
        <Line dataKey="forecast" stroke={C.o} strokeWidth={3} strokeDasharray="7 5" dot={{ r: 3, fill: C.o, stroke: C.o }} isAnimationActive={false} connectNulls={false} />
        <Tooltip content={<PointTip />} cursor={{ stroke: C.s, strokeDasharray: '3 3' }} />
      </ComposedChart>
    </ResponsiveContainer>
  )
}

/** Props Recharts passes to a custom axis tick. */
type TickArgs = { x?: number | string; y?: number | string; payload?: { value?: unknown } }

export interface BarItem { key: string; l: string; sub?: string; subColor?: string; v: number; lo: number; hi: number; col: string; on?: boolean; tip?: string; p?: Point }

/** Bars with likely-range whiskers (prototype "fbars"). */
export function RangeBars({ items, t, onPick, height = 270, dim }: { items: BarItem[]; t?: Thresholds; onPick?: (i: BarItem) => void; height?: number; dim?: boolean }) {
  const data = items.map(i => ({ ...i, err: i.hi > i.lo ? [Math.max(0, i.v - i.lo), Math.max(0, i.hi - i.v)] : null }))
  const tick = ({ x, y, payload }: TickArgs) => {
    const it = items.find(i => i.key === String(payload?.value ?? ''))
    return <g transform={`translate(${x},${y})`}>
      <text y={10} textAnchor="middle" fontSize={11} fontWeight={it?.on ? 800 : 500} fill={C.m}>{it?.l}</text>
      {it?.sub && <text y={24} textAnchor="middle" fontSize={10} fontWeight={700} fill={it.subColor || C.m}>{it.sub}</text>}
    </g>
  }
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 22, right: 8, left: 0, bottom: 10 }}>
        {grid}
        <XAxis dataKey="key" tick={tick} interval={0} tickLine={false} axisLine={{ stroke: C.line }} height={items.some(i => i.sub) ? 34 : 22} />
        <YAxis tick={axis} tickLine={false} axisLine={false} width={48} />
        {t && <ThresholdLines t={t} />}
        <Tooltip cursor={{ fill: '#FFF1CC' }} content={({ active, payload }) => active && payload?.length ? <div className="tip">{(payload[0].payload as BarItem).tip}</div> : null} />
        <Bar dataKey="v" radius={[5, 5, 0, 0]} isAnimationActive={false} onClick={(d: unknown) => onPick?.(d as BarItem)} style={{ cursor: onPick ? 'pointer' : 'default' }}>
          {data.map(d => <Cell key={d.key} fill={d.col} fillOpacity={dim && !d.on ? 0.4 : 1} />)}
          <ErrorBar dataKey="err" width={8} stroke={C.n} strokeWidth={1.5} />
          <LabelList dataKey="v" position="top" offset={8} formatter={(v: unknown) => fmt(Number(v))} style={{ fontSize: 11, fontWeight: 800, fill: C.n }} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

/** Stacked monthly bars by source country. */
export function StackChart({ rows, countries, colors, onPick, height = 290 }: { rows: Record<string, number | string>[]; countries: string[]; colors: Record<string, string>; onPick?: (m: number) => void; height?: number }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={rows} margin={{ top: 18, right: 8, left: 0, bottom: 4 }} onClick={(e: { activeTooltipIndex?: number | string | null }) => e?.activeTooltipIndex != null && onPick?.(Number(e.activeTooltipIndex) + 1)}>
        {grid}
        <XAxis dataKey="l" tick={axis} tickLine={false} axisLine={{ stroke: C.line }} />
        <YAxis tick={axis} tickLine={false} axisLine={false} width={48} />
        <Tooltip cursor={{ fill: '#FFF1CC' }} content={({ active, payload, label }) => active && payload?.length ? (
          <div className="tip"><b>{label} · {fmt(payload.reduce((s, p) => s + Number(p.value || 0), 0))} tourists</b>
            {[...payload].reverse().filter(p => Number(p.value) > 0).map(p => <div key={String(p.dataKey)}><span className="lg" style={{ background: p.color }} />{String(p.dataKey)}: {fmt(Number(p.value))}</div>)}
          </div>) : null} />
        {countries.map((c, i) => <Bar key={c} dataKey={c} stackId="a" fill={colors[c]} isAnimationActive={false} radius={i === countries.length - 1 ? [4, 4, 0, 0] : 0} style={{ cursor: 'pointer' }} />)}
      </BarChart>
    </ResponsiveContainer>
  )
}

export function HBars({ rows, max, color = C.t, best, unit = '' }: { rows: { label: string; v: number; sub?: string }[]; max?: number; color?: string; best?: number; unit?: string }) {
  const mx = max ?? Math.max(...rows.map(r => r.v), 1e-9)
  return <div style={{ display: 'flex', flexDirection: 'column', gap: 11 }}>
    {rows.map((r, i) => <div key={r.label}>
      <div className="row sp sm" style={{ fontWeight: 700 }}><span>{r.label}{r.sub && <span className="k"> · {r.sub}</span>}</span><span>{fmt(r.v, r.v < 10 ? 2 : 1)}{unit}</span></div>
      <div className="bar" style={{ height: 12, marginTop: 5 }}><i style={{ width: `${Math.max(0, r.v) / mx * 100}%`, background: i === best ? C.y : color }} /></div>
    </div>)}
  </div>
}

export function MultiLine({ data, lines, xKey, height = 280, yFmt, refY }: { data: Record<string, unknown>[]; lines: { key: string; name: string; color: string; dash?: boolean; width?: number; axis?: 'left' | 'right' }[]; xKey: string; height?: number; yFmt?: (v: number) => string; refY?: number }) {
  const right = lines.some(l => l.axis === 'right')
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 12, right: right ? 4 : 12, left: 0, bottom: 4 }}>
        {grid}
        <XAxis dataKey={xKey} tick={axis} tickLine={false} axisLine={{ stroke: C.line }} minTickGap={18} />
        <YAxis yAxisId="left" tick={axis} tickLine={false} axisLine={false} width={52} tickFormatter={yFmt} />
        {right && <YAxis yAxisId="right" orientation="right" tick={axis} tickLine={false} axisLine={false} width={60} tickFormatter={(v: number) => fmt(v / 1000) + 'k'} />}
        {refY != null && <ReferenceLine yAxisId="left" y={refY} stroke={C.m} strokeDasharray="3 4" />}
        <Tooltip formatter={(v: unknown) => typeof v === 'number' ? fmt(v, Math.abs(v) < 10 ? 2 : 0) : String(v)} contentStyle={{ borderRadius: 12, border: 0, boxShadow: '0 10px 30px rgba(2,48,71,.18)', fontWeight: 600, fontSize: 12 }} />
        <RLegend wrapperStyle={{ fontSize: 12, fontWeight: 700 }} />
        {lines.map(l => <Line key={l.key} yAxisId={l.axis || 'left'} dataKey={l.key} name={l.name} stroke={l.color} strokeWidth={l.width ?? 2.5} strokeDasharray={l.dash ? '6 4' : undefined} dot={false} isAnimationActive={false} connectNulls />)}
      </LineChart>
    </ResponsiveContainer>
  )
}

export function SimpleBars({ data, keys, xKey, height = 240, yFmt, layout = 'horizontal' }: { data: Record<string, unknown>[]; keys: { key: string; name: string; color: string }[]; xKey: string; height?: number; yFmt?: (v: number) => string; layout?: 'horizontal' | 'vertical' }) {
  const vertical = layout === 'vertical'
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout={layout} margin={{ top: 10, right: 16, left: vertical ? 10 : 0, bottom: 4 }}>
        <CartesianGrid stroke={C.line} vertical={vertical} horizontal={!vertical} />
        {vertical ? <>
          <XAxis type="number" tick={axis} tickLine={false} axisLine={false} tickFormatter={yFmt} />
          <YAxis type="category" dataKey={xKey} tick={axis} tickLine={false} axisLine={false} width={150} />
        </> : <>
          <XAxis dataKey={xKey} tick={axis} tickLine={false} axisLine={{ stroke: C.line }} interval={0} />
          <YAxis tick={axis} tickLine={false} axisLine={false} width={48} tickFormatter={yFmt} />
        </>}
        <Tooltip cursor={{ fill: '#FFF1CC' }} formatter={(v: unknown) => typeof v === 'number' ? fmt(v, Math.abs(v) < 10 ? 2 : 0) : String(v)} contentStyle={{ borderRadius: 12, border: 0, boxShadow: '0 10px 30px rgba(2,48,71,.18)', fontWeight: 600, fontSize: 12 }} />
        {keys.length > 1 && <RLegend wrapperStyle={{ fontSize: 12, fontWeight: 700 }} />}
        {keys.map(k => <Bar key={k.key} dataKey={k.key} name={k.name} fill={k.color} radius={vertical ? [0, 4, 4, 0] : [4, 4, 0, 0]} isAnimationActive={false} />)}
      </BarChart>
    </ResponsiveContainer>
  )
}
