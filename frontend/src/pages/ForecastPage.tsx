import { useMemo, useState } from 'react'
import { api } from '../api'
import { RangeBars, StackChart, TrendChart, type BarItem } from '../charts'
import type { Cls, ForecastPayload, Point } from '../types'
import { C, COUNTRY_COLORS, ClassTag, DCS, ErrorBox, Icon, Kpi, Legend, Loading, MN, MNL, PageHead, fmt, pct, useAsync, NotReady, notTrained } from '../ui'

const classOf = (v: number, lo: number, hi: number): Cls => v >= hi ? 'High' : v < lo ? 'Low' : 'Medium'

function buildPoints(fc: ForecastPayload): Point[] {
  const h: Point[] = fc.history.map(x => {
    const [y, m] = x.period.split('-').map(Number)
    return { period: x.period, year: y, month: m, v: x.y, lo: x.y, hi: x.y, act: true, cls: x.class, c: x.countries, hist: x }
  })
  const f: Point[] = fc.months.map(x => {
    const [y, m] = x.period.split('-').map(Number)
    return { period: x.period, year: y, month: m, v: x.pred, lo: x.lo, hi: x.hi, act: false, cls: x.class, c: x.countries, clo: x.countries_lo, chi: x.countries_hi, fc: x }
  })
  return [...h, ...f]
}

export default function ForecastPage({ refreshKey }: { refreshKey: number }) {
  const { data: fc, error, loading } = useAsync(api.forecast, [refreshKey])
  if (loading && !fc) return <Loading text="Loading forecast…" />
  if (error) return <><PageHead c="Demand Intelligence" t="Demand Forecast" />{notTrained(error) ? <NotReady /> : <ErrorBox e={error} />}</>
  if (!fc) return null
  return <ForecastView fc={fc} />
}

function ForecastView({ fc }: { fc: ForecastPayload }) {
  const pts = useMemo(() => buildPoints(fc), [fc])
  const years = useMemo(() => [...new Set(pts.map(p => p.year))], [pts])
  const firstFc = fc.months[0]
  const defaultYear = useMemo(() => {
    const y0 = +firstFc.period.slice(0, 4)
    const n = fc.months.filter(m => m.period.startsWith(String(y0))).length
    return n <= 3 && years.includes(y0 + 1) ? y0 + 1 : y0
  }, [fc, years, firstFc])
  const [year, setYear] = useState(defaultYear)
  const [month, setMonth] = useState(0)
  const [sel, setSel] = useState<string[]>([])
  const t = fc.thresholds
  const colors = useMemo(() => Object.fromEntries(fc.countries.map((c, i) => [c, COUNTRY_COLORS[i % COUNTRY_COLORS.length]])), [fc.countries])
  const selC = (c: string) => !sel.length || sel.includes(c)
  const toggle = (c: string | null) => setSel(s => c == null ? [] : s.includes(c) ? s.filter(x => x !== c) : (s.length + 1 === fc.countries.length ? [] : [...s, c]))
  const selName = sel.length > 2 ? `${sel.slice(0, 2).join(', ')} +${sel.length - 2}` : sel.join(', ')

  /** value of a point under the country filter */
  const cv = (p: Point): Point => {
    if (!sel.length) return p
    const v = sel.reduce((s, c) => s + (p.c[c] || 0), 0)
    const lo = p.act ? v : sel.reduce((s, c) => s + (p.clo?.[c] || 0), 0)
    const hi = p.act ? v : sel.reduce((s, c) => s + (p.chi?.[c] || 0), 0)
    return { ...p, v, lo, hi, cls: classOf(v, t.low_upper, t.high_lower) }
  }
  const at = (y: number, m: number) => pts.find(p => p.year === y && p.month === m)
  const yearPts = (y: number) => pts.filter(p => p.year === y).map(cv)
  const yTot = (y: number) => yearPts(y).reduce((a, p) => ({ v: a.v + p.v, lo: a.lo + p.lo, hi: a.hi + p.hi, n: a.n + 1, act: a.act + (p.act ? 1 : 0) }), { v: 0, lo: 0, hi: 0, n: 0, act: 0 })
  const pick = (p: Point) => { setYear(p.year); setMonth(p.month) }

  const trendPts = pts.filter(p => p.year >= year - 1 && p.year <= year).map(cv)
  const selPeriod = month ? `${year}-${String(month).padStart(2, '0')}` : undefined
  const barCol = (p: Point) => p.act ? C.n : C.o
  const monthItems: BarItem[] = yearPts(year).map(p => ({
    key: p.period, l: MN[p.month - 1], v: p.v, lo: p.lo, hi: p.hi, col: barCol(p), on: month === p.month, p,
    tip: `${MNL[p.month - 1]} ${p.year}: ${fmt(p.v)} tourists · ${p.cls}${p.act ? ' (actual)' : ` · likely ${fmt(p.lo)}–${fmt(p.hi)}`}`,
  }))
  const yearItems: BarItem[] = years.map((y, i) => {
    const s = yTot(y), prev = i ? yTot(years[i - 1]) : null
    const g = prev && prev.v ? (s.v - prev.v) / prev.v * 100 : null
    const partial = s.n < 12 ? ` (${s.n} mo)` : ''
    return { key: String(y), l: String(y) + partial, v: s.v, lo: s.lo, hi: s.hi, on: y === year,
      col: s.act === s.n ? C.n : s.act > 0 ? C.t : C.o,
      sub: g == null || partial ? '' : `${g >= 0 ? '+' : ''}${g.toFixed(1)}%`, subColor: g != null && g >= 0 ? '#0E6E86' : '#B85000',
      tip: `${y}: ${fmt(s.v)} tourists${s.act < s.n ? ` · likely ${fmt(s.lo)}–${fmt(s.hi)}` : ''}${partial}` }
  })
  const sameMonthItems: BarItem[] = month ? years.map(y => at(y, month)).filter((p): p is Point => !!p).map(cv).map((p, i, a) => {
    const prev = i ? a[i - 1] : null
    const g = prev && prev.v ? (p.v - prev.v) / prev.v * 100 : null
    return { key: p.period, l: String(p.year), v: p.v, lo: p.lo, hi: p.hi, col: barCol(p), on: p.year === year, p,
      sub: g == null ? '' : `${g >= 0 ? '+' : ''}${g.toFixed(1)}%`, subColor: g != null && g >= 0 ? '#0E6E86' : '#B85000',
      tip: `${MNL[month - 1]} ${p.year}: ${fmt(p.v)} tourists · ${p.cls}${p.act ? ' (actual)' : ` · likely ${fmt(p.lo)}–${fmt(p.hi)}`}` }
  }) : []

  const yp = yearPts(year)
  const tot = yTot(year)
  const countriesShown = fc.countries.filter(selC)
  const ctTot = Object.fromEntries(countriesShown.map(c => [c, yp.reduce((s, p) => s + (p.c[c] || 0), 0)]))
  const named = countriesShown.filter(c => c !== 'Other Countries')
  const topOf = (vals: Record<string, number>) => (named.length ? named : countriesShown).reduce((b, c) => (vals[c] || 0) > (vals[b] || 0) ? c : b, (named.length ? named : countriesShown)[0])
  const stackRows = yp.map(p => ({ l: MN[p.month - 1], ...Object.fromEntries(countriesShown.map(c => [c, p.c[c] || 0])) }))
  const prevTot = years.includes(year - 1) ? yTot(year - 1).v : 0

  const head = (
    <>
      <PageHead c="Demand Intelligence" t="Demand Forecast">
        <span className="k">Year</span>
        <div className="yst">
          <button aria-label="Previous year" disabled={year <= years[0]} onClick={() => setYear(year - 1)}>‹</button>
          <span>{year}</span>
          <button aria-label="Next year" disabled={year >= years[years.length - 1]} onClick={() => setYear(year + 1)}>›</button>
        </div>
        <label className="k" htmlFor="dfm">Month</label>
        <select id="dfm" className="wf" style={{ width: 160, height: 40 }} value={month} onChange={e => setMonth(+e.target.value)}>
          <option value={0}>All months</option>
          {MNL.map((n, i) => <option key={n} value={i + 1} disabled={!at(year, i + 1)}>{n}</option>)}
        </select>
      </PageHead>
      <div className="wc" style={{ marginBottom: 16, padding: '14px 16px' }}>
        <div className="row sp wrap"><b>Filter by source country</b><span className="k">{sel.length ? `${sel.length} selected · pick several to combine` : 'All countries · pick one or more to filter'}</span></div>
        <div className="row wrap" style={{ gap: 8, marginTop: 10 }}>
          <button type="button" className={`chip ${!sel.length ? 'on' : ''}`} aria-pressed={!sel.length} onClick={() => toggle(null)}>All countries</button>
          {fc.countries.map(c => <button key={c} type="button" className={`chip ${sel.includes(c) ? 'on' : ''}`} aria-pressed={sel.includes(c)} onClick={() => toggle(c)}><span className="lg" style={{ background: colors[c] }} />{c}</button>)}
        </div>
      </div>
    </>
  )

  const trendCard = (
    <div className="wc" style={{ marginTop: 16 }}>
      <div className="row sp wrap"><b>Tourists served · actual vs forecast{sel.length ? ' · ' + selName : ''}</b>
        <Legend items={[[C.n, 'Actual'], [C.o, 'Forecast'], ['rgba(255,183,3,.45)', `Likely range (${Math.round(fc.coverage * 100)}%)`]]} /></div>
      <TrendChart pts={trendPts} t={t} sel={selPeriod} onPick={pick} />
      <div className="k" style={{ marginTop: 6, fontWeight: 600 }}>Demand level: Low &lt; {fmt(t.low_upper)} · Medium {fmt(t.low_upper)}–{fmt(t.high_lower - 1)} · High ≥ {fmt(t.high_lower)} tourists per month. Click a month to open it.</div>
    </div>
  )
  const barsRow = (
    <div className="g g2" style={{ marginTop: 16, alignItems: 'start' }}>
      <div className="wc"><div className="row sp wrap"><b>Monthly {yp.some(p => !p.act) ? 'forecast' : 'tourists'} · {year}</b><Legend items={[[C.n, 'Actual'], [C.o, 'Forecast']]} /></div>
        <div className="k" style={{ marginTop: 4, fontWeight: 600 }}>Whiskers show the likely range · click a bar to open that month</div>
        <RangeBars items={monthItems} t={sel.length ? undefined : t} dim={!!month} onPick={i => i.p && pick(i.p)} /></div>
      <div className="wc"><div className="row sp wrap"><b>{month ? `${MNL[month - 1]} across years` : 'Annual totals'}</b>
        <Legend items={month ? [[C.n, 'Actual'], [C.o, 'Forecast']] : [[C.n, 'Actual'], [C.t, 'Actual + forecast'], [C.o, 'Forecast']]} /></div>
        <div className="k" style={{ marginTop: 4, fontWeight: 600 }}>{month ? 'Same month, each year' : 'Total tourists per year'} · % = change on the previous year · click a bar to switch year</div>
        {month ? <RangeBars items={sameMonthItems} t={sel.length ? undefined : t} dim onPick={i => i.p && pick(i.p)} />
          : <RangeBars items={yearItems} dim onPick={i => setYear(+i.key)} />}</div>
    </div>
  )

  if (!month) {
    const vs = yp.map(p => p.v)
    const pk = yp[vs.indexOf(Math.max(...vs))], lw = yp[vs.indexOf(Math.min(...vs))]
    const top = topOf(ctTot)
    return <>
      {head}
      <div className="g g4">
        <Kpi k={`${year} total tourists${tot.n < 12 ? ` (${tot.n} months)` : ''}`} v={fmt(tot.v)} cls="yel" tagStyle={{ background: C.n, color: '#fff' }}
          tag={tot.act ? (tot.act === tot.n ? 'All actual' : `Includes ${tot.act} actual months`) : `Likely ${fmt(tot.lo)}–${fmt(tot.hi)}`} />
        {pk && <Kpi k="Peak month" v={MNL[pk.month - 1]} cls="navy" tagStyle={{ background: C.y, color: C.n }} tag={`${fmt(pk.v)} tourists · ${pk.cls}`} />}
        {lw && <Kpi k="Quietest month" v={MNL[lw.month - 1]} tagStyle={{ background: '#E3F3FA', color: '#0E5A70' }} tag={`${fmt(lw.v)} tourists · ${lw.cls}`} />}
        <Kpi k={sel.length === 1 ? 'Selected country' : 'Top source market'} v={top} tag={`${fmt(ctTot[top])} tourists${sel.length === 1 || !tot.v ? '' : ' · ' + pct(ctTot[top] / tot.v * 100)}`} />
      </div>
      {trendCard}
      {prevTot > 0 && <div className="k" style={{ margin: '8px 4px 0', fontWeight: 700 }}>{year} vs {year - 1}: <PctTag a={tot.v} b={prevTot} />{tot.n < 12 && <span> (first {tot.n} months only for {year})</span>}</div>}
      {barsRow}
      <div className="wc" style={{ marginTop: 16 }}>
        <div className="row sp wrap"><b>{yp.some(p => !p.act) ? 'Forecast arrivals' : 'Tourists'} by source country · {year}</b><span className="k">Hover a segment for the exact figure · click to open a month</span></div>
        <StackChart rows={stackRows} countries={countriesShown} colors={colors} onPick={m => { const p = yp[m - 1]; if (p) setMonth(p.month) }} />
        <Legend items={countriesShown.map(c => [colors[c], c])} />
      </div>
      <div className="wc" style={{ marginTop: 16 }}>
        <div className="row sp wrap"><b>Monthly tourists by country · {year}</b><span className="k">Peak month for each country in orange</span></div>
        <div className="tw"><table style={{ minWidth: 1000, marginTop: 8 }}>
          <thead><tr><th>Source country</th>{yp.map(p => <th key={p.period} className="r"><button className="btn sm g" style={{ height: 24, padding: '0 8px' }} onClick={() => setMonth(p.month)}>{MN[p.month - 1]}</button>{p.act && <div style={{ fontSize: 9 }}>actual</div>}</th>)}<th className="r">{year} total</th><th className="r">Share</th></tr></thead>
          <tbody>
            {countriesShown.map(c => {
              const row = yp.map(p => p.c[c] || 0), mx = Math.max(...row)
              return <tr key={c}><td style={{ whiteSpace: 'nowrap' }}><span className="lg" style={{ background: colors[c] }} />{c}</td>
                {row.map((v, i) => <td key={i} className="r" style={v === mx && mx > 0 ? { color: '#B85000', fontWeight: 800 } : undefined}>{fmt(v)}</td>)}
                <td className="r"><b>{fmt(ctTot[c])}</b></td><td className="r">{tot.v ? pct(ctTot[c] / tot.v * 100) : '0.0%'}</td></tr>
            })}
            <tr style={{ background: C.bg }}><td><b>{sel.length ? 'Selected countries' : 'All countries'}</b></td>{yp.map(p => <td key={p.period} className="r"><b>{fmt(p.v)}</b></td>)}<td className="r"><b>{fmt(tot.v)}</b></td><td className="r"><b>100%</b></td></tr>
          </tbody>
        </table></div>
        <div className="k" style={{ marginTop: 10, fontWeight: 600 }}>Forecast months are split by country with a top-down forecast-proportions method, so countries always add up to the company total.</div>
      </div>
    </>
  }

  // ---------------- single month view ----------------
  const p0 = at(year, month)
  if (!p0) return <>{head}<div className="wc empty">No data for {MNL[month - 1]} {year}.</div></>
  const x = cv(p0)
  const prevP = at(year - 1, month)
  const px = prevP ? cv(prevP) : null
  const top = topOf(x.c)
  const lbl = `${MNL[month - 1]} ${year}`
  const rows = countriesShown.map(c => ({ c, v: x.c[c] || 0, p: prevP?.c[c] ?? null })).sort((a, b) => (a.c === 'Other Countries' ? 1 : 0) - (b.c === 'Other Countries' ? 1 : 0) || b.v - a.v)
  const mx = Math.max(...rows.map(r => r.v), 1)
  const fcm = p0.fc
  const shap = fcm && fc.explain?.per_month.find(e => e.h === fcm.h)
  const maxEff = Math.max(5, ...(shap?.factors || []).map(f => Math.abs(f.effect_pct)))
  const ops = fc.ops_profile
  const daysIn = new Date(year, month, 0).getDate()
  const bookings = ops ? x.v / ops.avg_group_size : 0
  const vehDays = ops ? bookings * ops.avg_tour_days : 0

  return <>
    {head}
    <div className="g g4">
      <Kpi k={`${lbl} · ${x.act ? 'actual' : 'forecast'}`} v={`${fmt(x.v)} tourists`} cls="yel" tagStyle={DCS[x.cls]} tag={`${x.cls.toUpperCase()} DEMAND${x.act ? ' · actual' : ''}`} />
      <Kpi k="Likely range" v={x.act ? '—' : `${fmt(x.lo)} – ${fmt(x.hi)}`} tagStyle={{ background: '#E3F3FA', color: '#0E5A70' }} tag={x.act ? 'Actual figure' : `${Math.round(fc.coverage * 100)}% range · ${fcm?.h} mo ahead`} />
      <Kpi k={`vs ${MN[month - 1]} ${year - 1}`} v={px ? `${x.v - px.v >= 0 ? '+' : '−'}${fmt(Math.abs(x.v - px.v))} tourists` : '—'} cls="navy" tagStyle={{ background: C.y, color: C.n }}
        tag={px ? (px.v ? `${((x.v - px.v) / px.v * 100).toFixed(1)}% change` : '—') : 'No earlier data'} />
      <Kpi k={sel.length === 1 ? 'Selected country' : 'Top source market'} v={top} tag={`${fmt(x.c[top])} tourists${sel.length === 1 || !x.v ? '' : ' · ' + pct((x.c[top] || 0) / x.v * 100)}`} />
    </div>

    <div className="g g3" style={{ marginTop: 16, alignItems: 'start' }}>
      {fcm ? <div className="wc">
        <b>Chance of each demand level</b>
        <div className="k" style={{ marginTop: 4, fontWeight: 600 }}>From the forecast distribution (company total)</div>
        <div style={{ marginTop: 14, display: 'flex', flexDirection: 'column', gap: 12 }}>
          {(['High', 'Medium', 'Low'] as Cls[]).map(k => <div key={k}>
            <div className="row sp sm" style={{ fontWeight: 700 }}><span><ClassTag c={k} /></span><span>{pct(fcm.probs[k] * 100, 0)}</span></div>
            <div className="bar" style={{ height: 12, marginTop: 5 }}><i style={{ width: `${fcm.probs[k] * 100}%`, background: DCS[k].background }} /></div>
          </div>)}
        </div>
      </div> : <div className="wc"><b>Actual month</b><div className="kv" style={{ marginTop: 12 }}>
        <span>Completed bookings</span><b>{fmt(p0.hist?.completed_bookings)}</b>
        <span>Cancelled bookings</span><b>{fmt(p0.hist?.cancelled_bookings)}</b>
        <span>Cancellation rate</span><b>{pct((p0.hist?.cancel_rate || 0) * 100)}</b>
        <span>Foreign tourists</span><b>{pct((p0.hist?.foreign_share || 0) * 100)}</b>
        <span>Average group size</span><b>{fmt(p0.hist?.avg_group_size, 1)}</b>
        <span>National arrivals (SLTDA)</span><b>{fmt(p0.hist?.national)}</b>
        <span>Context</span><b>{p0.hist?.disruption}</b>
      </div></div>}

      {shap ? <div className="wc">
        <b>What drives this forecast</b>
        <div className="k" style={{ marginTop: 4, fontWeight: 600 }}>SHAP effects (LightGBM, G3) on this month vs the company's current level · <span style={{ color: '#0E6E86' }}>raises</span> / <span style={{ color: '#B85000' }}>lowers</span></div>
        <div style={{ marginTop: 12, display: 'flex', flexDirection: 'column', gap: 9 }}>
          {shap.factors.map(f => {
            const up = f.effect_pct >= 0, w = Math.min(100, Math.abs(f.effect_pct) / maxEff * 100)
            return <div key={f.feature} style={{ display: 'grid', gridTemplateColumns: '1fr 120px 48px', gap: 8, alignItems: 'center', fontSize: 12 }}>
              <span style={{ fontWeight: 700 }}>{f.label}</span>
              <div style={{ display: 'flex', height: 10, background: C.line, borderRadius: 99, position: 'relative' }}>
                <div style={{ width: '50%', display: 'flex', justifyContent: 'flex-end' }}>{!up && <i style={{ width: `${w}%`, background: C.o, borderRadius: '99px 0 0 99px' }} />}</div>
                <div style={{ width: '50%' }}>{up && <i style={{ display: 'block', height: '100%', width: `${w}%`, background: C.t, borderRadius: '0 99px 99px 0' }} />}</div>
                <span style={{ position: 'absolute', left: '50%', top: -2, bottom: -2, width: 1.5, background: C.n }} />
              </div>
              <b style={{ textAlign: 'right', color: up ? '#0E6E86' : '#B85000' }}>{up ? '+' : ''}{f.effect_pct.toFixed(0)}%</b>
            </div>
          })}
        </div>
      </div> : <div className="wc"><b>Season & context</b><div className="kv" style={{ marginTop: 12 }}>
        <span>Tourism season</span><b>{p0.hist?.season ?? '—'}</b><span>Demand level</span><b><ClassTag c={x.cls} /></b>
      </div></div>}

      {ops && <div className="wc">
        <b>Operational planning estimate</b>
        <div className="k" style={{ marginTop: 4, fontWeight: 600 }}>Uses the last {ops.window_months} months' averages · {fmt(ops.avg_group_size, 1)} tourists per booking · {fmt(ops.avg_tour_days, 1)} days per tour</div>
        <div className="kv" style={{ marginTop: 12 }}>
          <span>Expected bookings</span><b>≈ {fmt(bookings)}</b>
          <span>Vehicle-days needed</span><b>≈ {fmt(vehDays)}</b>
          <span>Vehicles on the road per day</span><b>≈ {fmt(vehDays / daysIn, 1)}</b>
        </div>
        <div style={{ marginTop: 10, display: 'flex', flexDirection: 'column', gap: 6 }}>
          {Object.entries(ops.vehicle_mix).sort((a, b) => b[1] - a[1]).map(([vt, s]) => <div key={vt} className="row sp sm" style={{ fontWeight: 600 }}>
            <span><Icon n="car" s={14} /> {vt}</span><span>{fmt(vehDays * s / daysIn, 1)} / day · {fmt(vehDays * s)} vehicle-days</span></div>)}
        </div>
      </div>}
    </div>

    {trendCard}
    <div className="row" style={{ margin: '10px 0 0' }}><button className="btn sm g" onClick={() => setMonth(0)}>Show all months of {year}</button></div>
    {barsRow}
    <div className="g g2" style={{ marginTop: 16, alignItems: 'start' }}>
      <div className="wc"><b>{x.act ? 'Tourists' : 'Forecast tourists'} by source country · {lbl}</b>
        <div style={{ marginTop: 14, display: 'flex', flexDirection: 'column', gap: 11, fontSize: 13 }}>
          {rows.map(r => <div key={r.c} style={{ display: 'grid', gridTemplateColumns: '140px 1fr 44px 52px', gap: 10, alignItems: 'center' }}>
            <span style={{ fontWeight: 700 }}><span className="lg" style={{ background: colors[r.c] }} />{r.c}</span>
            <div className="bar" style={{ height: 12 }}><i style={{ width: `${r.v / mx * 100}%`, background: colors[r.c] }} /></div>
            <b style={{ textAlign: 'right' }}>{fmt(r.v)}</b><span className="k" style={{ textAlign: 'right' }}>{x.v ? pct(r.v / x.v * 100) : '0.0%'}</span>
          </div>)}
        </div>
      </div>
      <div className="wc"><b>Country detail · {lbl}</b>
        <div className="tw"><table style={{ marginTop: 8 }}>
          <thead><tr><th>Source country</th><th className="r">Tourists</th><th className="r">Share</th><th className="r">{MN[month - 1]} {year - 1}</th><th className="r">Change</th></tr></thead>
          <tbody>
            {rows.map(r => <tr key={r.c}><td style={{ whiteSpace: 'nowrap' }}><span className="lg" style={{ background: colors[r.c] }} />{r.c}</td><td className="r">{fmt(r.v)}</td>
              <td className="r">{x.v ? pct(r.v / x.v * 100) : '0.0%'}</td><td className="r">{r.p == null ? '—' : fmt(r.p)}</td><td className="r">{r.p == null ? '—' : <PctTag a={r.v} b={r.p} />}</td></tr>)}
            <tr style={{ background: C.bg }}><td><b>{sel.length ? 'Selected countries' : 'All countries'}</b></td><td className="r"><b>{fmt(x.v)}</b></td><td className="r"><b>100%</b></td><td className="r"><b>{px ? fmt(px.v) : '—'}</b></td><td className="r">{px ? <PctTag a={x.v} b={px.v} /> : '—'}</td></tr>
          </tbody>
        </table></div>
      </div>
    </div>
  </>
}

function PctTag({ a, b }: { a: number; b: number }) {
  if (!b) return <span className="k">—</span>
  const p = (a - b) / b * 100
  return <span className="tag" style={p >= 0 ? { background: '#E3F3FA', color: '#0E5A70' } : { background: '#FFE3C7', color: '#8A3D00' }}>{p >= 0 ? '+' : ''}{p.toFixed(1)}%</span>
}
