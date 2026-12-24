import React, { useEffect, useId, useLayoutEffect, useRef, useState } from 'react'
import { useI18n } from '../lib/i18n'

/* ───────────────────────── tokens ───────────────────────── */
// Colour-blind-safe categorical palette (teal / amber / indigo / rose / sky / violet / slate).
export const palette = ['#0f766e', '#d97706', '#4f46e5', '#e11d48', '#0284c7', '#7c3aed', '#64748b']
export const semantic = { positive: '#059669', negative: '#e11d48', total: '#0f172a', muted: '#94a3b8', grid: '#e2e8f0' }

const compactFmt = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 })
export const compact = (n: number) => compactFmt.format(n)
const fullFmt = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 })
export const full = (n: number) => fullFmt.format(n)

export function niceScale(min: number, max: number, count = 4) {
  if (min === max) { max = min + 1 }
  const span = max - min, raw = span / count, mag = Math.pow(10, Math.floor(Math.log10(raw)))
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) || 10 * mag
  const lo = Math.floor(min / step) * step, hi = Math.ceil(max / step) * step
  const ticks: number[] = []
  for (let v = lo; v <= hi + step / 2; v += step) ticks.push(Number(v.toFixed(10)))
  return { min: lo, max: hi, ticks }
}

export function useWidth<T extends HTMLElement>(): [(node: T | null) => void, number] {
  // Callback ref + state: works even when the element mounts after the first render (late data, empty → filled).
  const [el, setEl] = useState<T | null>(null)
  const [width, setWidth] = useState(0)
  useLayoutEffect(() => {
    if (!el) return
    setWidth(el.clientWidth)
    if (typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)))
    ro.observe(el)
    return () => ro.disconnect()
  }, [el])
  return [setEl, width]
}

/* ───────────────────────── shared pieces ───────────────────────── */
export function ChartCard({ title, subtitle, legend, actions, children, className = '' }: any) {
  return (
    <section className={`break-inside-avoid rounded-2xl border border-slate-200/90 bg-white p-4 shadow-sm shadow-slate-900/[0.02] sm:p-5 ${className}`}>
      <header className="mb-4 flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <div className="min-w-0">
          <h2 className="text-sm font-bold tracking-tight text-slate-900">{title}</h2>
          {subtitle && <p className="mt-1 text-xs leading-5 text-slate-500">{subtitle}</p>}
        </div>
        <div className="flex flex-wrap items-center gap-3">{legend}{actions}</div>
      </header>
      {children}
    </section>
  )
}

export function Legend({ items }: { items: { label: string; color: string }[] }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1">
      {items.map((i) => (
        <li key={i.label} className="flex items-center gap-1.5 text-xs text-slate-600">
          <span className="h-2.5 w-2.5 rounded-[3px]" style={{ background: i.color }} aria-hidden />{i.label}
        </li>
      ))}
    </ul>
  )
}

export function ChartEmpty({ height = 180 }: { height?: number }) {
  const { t } = useI18n()
  return <div style={{ minHeight: height }} className="flex items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/60 px-4 text-center text-sm text-slate-400">{t('noChartData')}</div>
}

/** Screen-reader equivalent of every chart: the data as a real table. */
function SrTable({ caption, head, rows }: { caption: string; head: string[]; rows: (string | number)[][] }) {
  return (
    <table className="sr-only">
      <caption>{caption}</caption>
      <thead><tr>{head.map((h, i) => <th key={i} scope="col">{h}</th>)}</tr></thead>
      <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => (j === 0 ? <th key={j} scope="row">{c}</th> : <td key={j}>{c}</td>))}</tr>)}</tbody>
    </table>
  )
}

function Tip({ x, y, title, rows }: { x: number; y: number; title: string; rows: { label: string; value: string; color?: string }[] }) {
  return (
    <div role="presentation" className="pointer-events-none absolute z-10 min-w-36 -translate-x-1/2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs shadow-lg shadow-slate-900/10" style={{ left: x, top: Math.max(y, 0), direction: 'ltr' }}>
      <div className="mb-1 font-semibold text-slate-800">{title}</div>
      {rows.map((r) => (
        <div key={r.label} className="flex items-center justify-between gap-4 tabular-nums">
          <span className="flex items-center gap-1.5 text-slate-500">{r.color && <span className="h-2 w-2 rounded-sm" style={{ background: r.color }} />}{r.label}</span>
          <span className="font-semibold text-slate-900">{r.value}</span>
        </div>
      ))}
    </div>
  )
}

type Series = { key: string; label: string; color?: string }
type Row = { label: string; [k: string]: any }
const M = { t: 12, r: 8, b: 28, l: 46 }

/* ───────────────────────── grouped bars (supports negatives) ───────────────────────── */
export function BarChart({ data, series, height = 260, format = full, ariaLabel }: { data: Row[]; series: Series[]; height?: number; format?: (n: number) => string; ariaLabel: string }) {
  const [ref, w] = useWidth<HTMLDivElement>()
  const [hover, setHover] = useState<number | null>(null)
  const id = useId()
  const cols = series.map((s, i) => s.color || palette[i % palette.length])
  const vals = data.flatMap((d) => series.map((s) => Number(d[s.key]) || 0))
  if (!data.length || vals.every((v) => v === 0)) return <ChartEmpty height={height} />
  const { min, max, ticks } = niceScale(Math.min(0, ...vals), Math.max(0, ...vals))
  const iw = Math.max(w - M.l - M.r, 0), ih = height - M.t - M.b
  const y = (v: number) => M.t + ih - ((v - min) / (max - min || 1)) * ih
  const band = iw / data.length, gw = Math.min(band * 0.72, series.length * 30), bw = gw / series.length
  const skip = Math.ceil(data.length / Math.max(Math.floor(iw / 64), 1))
  return (
    <div ref={ref} className="relative w-full" style={{ direction: 'ltr' }}>
      {w > 0 && (
        <svg width={w} height={height} role="group" aria-label={ariaLabel}>
          {ticks.map((tk) => (
            <g key={tk}>
              <line x1={M.l} x2={w - M.r} y1={y(tk)} y2={y(tk)} stroke={tk === 0 ? '#94a3b8' : semantic.grid} strokeDasharray={tk === 0 ? undefined : '3 4'} />
              <text x={M.l - 8} y={y(tk)} textAnchor="end" dominantBaseline="middle" className="fill-slate-400 text-[10px] tabular-nums">{compact(tk)}</text>
            </g>
          ))}
          {data.map((d, i) => {
            const gx = M.l + i * band + (band - gw) / 2
            return (
              <g key={d.label} tabIndex={0} aria-label={d.label} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(i)} onBlur={() => setHover(null)} className="outline-none [&:focus-visible>rect:first-child]:fill-emerald-100/70">
                <rect x={M.l + i * band} y={M.t} width={band} height={ih} fill={hover === i ? '#f1f5f9' : 'transparent'} />
                {series.map((s, j) => {
                  const v = Number(d[s.key]) || 0, top = Math.min(y(v), y(0)), h = Math.max(Math.abs(y(v) - y(0)), v === 0 ? 0 : 1.5)
                  return <rect key={s.key} x={gx + j * bw + 1} y={top} width={Math.max(bw - 2, 1)} height={h} rx={3} fill={cols[j]} opacity={hover === null || hover === i ? 1 : 0.45} />
                })}
                {i % skip === 0 && <text x={M.l + i * band + band / 2} y={height - 8} textAnchor="middle" className="fill-slate-500 text-[10px]">{d.label}</text>}
              </g>
            )
          })}
        </svg>
      )}
      {hover !== null && w > 0 && <Tip x={Math.min(Math.max(M.l + hover * band + band / 2, 80), w - 80)} y={M.t} title={data[hover].label} rows={series.map((s, j) => ({ label: s.label, value: format(Number(data[hover][s.key]) || 0), color: cols[j] }))} />}
      <div><SrTable caption={ariaLabel} head={['', ...series.map((s) => s.label)]} rows={data.map((d) => [d.label, ...series.map((s) => format(Number(d[s.key]) || 0))])} /></div>
    </div>
  )
}

/* ───────────────────────── line / area ───────────────────────── */
export function AreaLineChart({ data, series, height = 220, format = full, ariaLabel }: { data: Row[]; series: Series[]; height?: number; format?: (n: number) => string; ariaLabel: string }) {
  const [ref, w] = useWidth<HTMLDivElement>()
  const [hover, setHover] = useState<number | null>(null)
  const gid = useId().replace(/:/g, '')
  const cols = series.map((s, i) => s.color || palette[i % palette.length])
  const vals = data.flatMap((d) => series.map((s) => Number(d[s.key]) || 0))
  if (data.length < 2 || vals.every((v) => v === 0)) return <ChartEmpty height={height} />
  const { min, max, ticks } = niceScale(Math.min(0, ...vals), Math.max(0, ...vals))
  const iw = Math.max(w - M.l - M.r, 0), ih = height - M.t - M.b
  const x = (i: number) => M.l + (iw * i) / (data.length - 1)
  const y = (v: number) => M.t + ih - ((v - min) / (max - min || 1)) * ih
  const skip = Math.ceil(data.length / Math.max(Math.floor(iw / 64), 1))
  const onMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect(), rel = e.clientX - r.left - M.l
    setHover(Math.min(Math.max(Math.round((rel / (iw || 1)) * (data.length - 1)), 0), data.length - 1))
  }
  return (
    <div ref={ref} className="relative w-full" style={{ direction: 'ltr' }}>
      {w > 0 && (
        <svg width={w} height={height} role="img" aria-label={ariaLabel} onPointerMove={onMove} onPointerLeave={() => setHover(null)} className="touch-pan-y">
          <defs>{cols.map((c, j) => <linearGradient key={j} id={`${gid}g${j}`} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor={c} stopOpacity=".22" /><stop offset="1" stopColor={c} stopOpacity="0" /></linearGradient>)}</defs>
          {ticks.map((tk) => (
            <g key={tk}>
              <line x1={M.l} x2={w - M.r} y1={y(tk)} y2={y(tk)} stroke={tk === 0 ? '#94a3b8' : semantic.grid} strokeDasharray={tk === 0 ? undefined : '3 4'} />
              <text x={M.l - 8} y={y(tk)} textAnchor="end" dominantBaseline="middle" className="fill-slate-400 text-[10px] tabular-nums">{compact(tk)}</text>
            </g>
          ))}
          {series.map((s, j) => {
            const pts = data.map((d, i) => `${x(i)},${y(Number(d[s.key]) || 0)}`)
            return (
              <g key={s.key}>
                {j === 0 && <path d={`M${x(0)},${y(0)} L${pts.join(' L')} L${x(data.length - 1)},${y(0)} Z`} fill={`url(#${gid}g${j})`} />}
                <polyline points={pts.join(' ')} fill="none" stroke={cols[j]} strokeWidth={2.25} strokeLinejoin="round" strokeLinecap="round" />
                {hover !== null && <circle cx={x(hover)} cy={y(Number(data[hover][s.key]) || 0)} r={4.5} fill="#fff" stroke={cols[j]} strokeWidth={2.25} />}
              </g>
            )
          })}
          {hover !== null && <line x1={x(hover)} x2={x(hover)} y1={M.t} y2={M.t + ih} stroke="#cbd5e1" />}
          {data.map((d, i) => i % skip === 0 && <text key={d.label} x={x(i)} y={height - 8} textAnchor="middle" className="fill-slate-500 text-[10px]">{d.label}</text>)}
        </svg>
      )}
      {hover !== null && w > 0 && <Tip x={Math.min(Math.max(x(hover), 80), w - 80)} y={M.t} title={data[hover].label} rows={series.map((s, j) => ({ label: s.label, value: format(Number(data[hover][s.key]) || 0), color: cols[j] }))} />}
      <SrTable caption={ariaLabel} head={['', ...series.map((s) => s.label)]} rows={data.map((d) => [d.label, ...series.map((s) => format(Number(d[s.key]) || 0))])} />
    </div>
  )
}

/* ───────────────────────── donut ───────────────────────── */
export function DonutChart({ data, centerLabel, format = full, ariaLabel }: { data: { label: string; value: number; color?: string }[]; centerLabel?: string; format?: (n: number) => string; ariaLabel: string }) {
  const [hover, setHover] = useState<number | null>(null)
  const items = data.filter((d) => d.value > 0)
  const total = items.reduce((s, d) => s + d.value, 0)
  if (!total) return <ChartEmpty />
  const R = 62, SW = 24, C = 2 * Math.PI * R
  let acc = 0
  const shown = hover !== null ? items[hover] : null
  return (
    <div className="flex flex-wrap items-center justify-center gap-x-8 gap-y-4">
      <div className="relative h-44 w-44 shrink-0" style={{ direction: 'ltr' }}>
        <svg viewBox="0 0 160 160" className="h-full w-full -rotate-90" role="img" aria-label={ariaLabel}>
          <circle cx="80" cy="80" r={R} fill="none" stroke="#f1f5f9" strokeWidth={SW} />
          {items.map((d, i) => {
            const len = (d.value / total) * C, off = -acc; acc += len
            return <circle key={d.label} cx="80" cy="80" r={R} fill="none" stroke={d.color || palette[i % palette.length]} strokeWidth={hover === i ? SW + 4 : SW} strokeDasharray={`${Math.max(len - 1.5, 0)} ${C - len + 1.5}`} strokeDashoffset={off} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} />
          })}
        </svg>
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
          <span className="max-w-[6rem] truncate text-[11px] text-slate-500">{shown ? shown.label : centerLabel}</span>
          <span className="text-base font-bold tabular-nums text-slate-900">{format(shown ? shown.value : total)}</span>
          {shown && <span className="text-[11px] tabular-nums text-slate-500">{((shown.value / total) * 100).toFixed(1)}%</span>}
        </div>
      </div>
      <ul className="min-w-44 flex-1 space-y-1.5">
        {items.map((d, i) => (
          <li key={d.label} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} className="flex items-center justify-between gap-3 rounded-lg px-2 py-1 text-xs hover:bg-slate-50">
            <span className="flex min-w-0 items-center gap-2 text-slate-600"><span className="h-2.5 w-2.5 shrink-0 rounded-[3px]" style={{ background: d.color || palette[i % palette.length] }} /><span className="truncate">{d.label}</span></span>
            <span className="shrink-0 font-semibold tabular-nums text-slate-800">{((d.value / total) * 100).toFixed(0)}%</span>
          </li>
        ))}
      </ul>
      <SrTable caption={ariaLabel} head={['', '']} rows={items.map((d) => [d.label, format(d.value)])} />
    </div>
  )
}

/* ───────────────────────── horizontal bars (HTML → RTL-native, wraps long labels) ───────────────────────── */
export function HBarChart({ data, format = full, color = palette[0], ariaLabel }: { data: { label: string; value: number; color?: string; note?: string }[]; format?: (n: number) => string; color?: string; ariaLabel: string }) {
  const max = Math.max(...data.map((d) => Math.abs(d.value)), 0)
  if (!data.length || max === 0) return <ChartEmpty height={120} />
  return (
    <ul aria-label={ariaLabel} className="space-y-3">
      {data.map((d) => (
        <li key={d.label}>
          <div className="mb-1 flex items-baseline justify-between gap-3 text-xs">
            <span className="min-w-0 truncate font-medium text-slate-700">{d.label}</span>
            <span className="shrink-0 font-semibold tabular-nums text-slate-900">{format(d.value)}{d.note && <span className="ms-1.5 font-normal text-slate-400">{d.note}</span>}</span>
          </div>
          <div className="h-2.5 overflow-hidden rounded-full bg-slate-100" role="presentation">
            <div className="h-full rounded-full transition-[width] duration-500 motion-reduce:transition-none" style={{ width: `${Math.max((Math.abs(d.value) / max) * 100, 1.5)}%`, background: d.color || color }} />
          </div>
        </li>
      ))}
    </ul>
  )
}

/* ───────────────────────── waterfall (income statement / cash flow) ───────────────────────── */
export type Step = { label: string; value: number; kind: 'total' | 'delta' }
export function WaterfallChart({ steps, height = 280, format = full, ariaLabel }: { steps: Step[]; height?: number; format?: (n: number) => string; ariaLabel: string }) {
  const [ref, w] = useWidth<HTMLDivElement>()
  const [hover, setHover] = useState<number | null>(null)
  let run = 0
  const bars = steps.map((s) => {
    const from = s.kind === 'total' ? 0 : run, to = s.kind === 'total' ? s.value : run + s.value
    run = to; return { ...s, from, to }
  })
  const all = bars.flatMap((b) => [b.from, b.to])
  if (!steps.length || all.every((v) => v === 0)) return <ChartEmpty height={height} />
  const { min, max, ticks } = niceScale(Math.min(0, ...all), Math.max(0, ...all))
  const iw = Math.max(w - M.l - M.r, 0), ih = height - M.t - 34
  const y = (v: number) => M.t + ih - ((v - min) / (max - min || 1)) * ih
  const band = iw / bars.length, bw = Math.min(band * 0.64, 64)
  const color = (b: (typeof bars)[number]) => (b.kind === 'total' ? (b.value >= 0 ? semantic.total : semantic.negative) : b.value >= 0 ? semantic.positive : semantic.negative)
  return (
    <div ref={ref} className="relative w-full" style={{ direction: 'ltr' }}>
      {w > 0 && (
        <svg width={w} height={height} role="group" aria-label={ariaLabel}>
          {ticks.map((tk) => (
            <g key={tk}>
              <line x1={M.l} x2={w - M.r} y1={y(tk)} y2={y(tk)} stroke={tk === 0 ? '#94a3b8' : semantic.grid} strokeDasharray={tk === 0 ? undefined : '3 4'} />
              <text x={M.l - 8} y={y(tk)} textAnchor="end" dominantBaseline="middle" className="fill-slate-400 text-[10px] tabular-nums">{compact(tk)}</text>
            </g>
          ))}
          {bars.map((b, i) => {
            const cx = M.l + i * band + band / 2, top = Math.min(y(b.from), y(b.to)), h = Math.max(Math.abs(y(b.from) - y(b.to)), 1.5)
            const next = bars[i + 1]
            return (
              <g key={b.label} tabIndex={0} aria-label={`${b.label}: ${format(b.value)}`} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(i)} onBlur={() => setHover(null)} className="outline-none">
                <rect x={cx - bw / 2} y={top} width={bw} height={h} rx={4} fill={color(b)} opacity={hover === null || hover === i ? 1 : 0.5} />
                {next && <line x1={cx + bw / 2} x2={cx + band - bw / 2} y1={y(b.to)} y2={y(b.to)} stroke="#94a3b8" strokeDasharray="2 3" />}
                <text x={cx} y={top - 6} textAnchor="middle" className="fill-slate-700 text-[10px] font-semibold tabular-nums">{compact(b.value)}</text>
                <foreignObject x={cx - band / 2} y={height - 30} width={band} height={30}>
                  <div className="line-clamp-2 px-0.5 text-center text-[10px] leading-3 text-slate-500" style={{ direction: 'ltr' }}>{b.label}</div>
                </foreignObject>
              </g>
            )
          })}
        </svg>
      )}
      {hover !== null && w > 0 && <Tip x={Math.min(Math.max(M.l + hover * band + band / 2, 70), w - 70)} y={M.t} title={bars[hover].label} rows={[{ label: bars[hover].kind === 'total' ? '=' : bars[hover].value >= 0 ? '+' : '−', value: format(bars[hover].value) }]} />}
      <SrTable caption={ariaLabel} head={['', '']} rows={steps.map((s) => [s.label, format(s.value)])} />
    </div>
  )
}

/* ───────────────────────── stacked comparison bars (balance sheet) ───────────────────────── */
export function StackedBars({ rows, format = full, ariaLabel }: { rows: { label: string; segments: { label: string; value: number; color?: string }[] }[]; format?: (n: number) => string; ariaLabel: string }) {
  const max = Math.max(...rows.map((r) => r.segments.reduce((s, x) => s + Math.max(x.value, 0), 0)), 0)
  if (!max) return <ChartEmpty height={120} />
  return (
    <div aria-label={ariaLabel} role="group" className="space-y-4">
      {rows.map((r) => {
        const total = r.segments.reduce((s, x) => s + Math.max(x.value, 0), 0)
        return (
          <div key={r.label}>
            <div className="mb-1.5 flex items-baseline justify-between text-xs"><span className="font-semibold text-slate-700">{r.label}</span><span className="font-bold tabular-nums text-slate-900">{format(total)}</span></div>
            <div className="flex h-7 overflow-hidden rounded-lg bg-slate-100" style={{ width: `${(total / max) * 100}%`, minWidth: total ? 8 : 0 }}>
              {r.segments.filter((s) => s.value > 0).map((s, i) => <div key={s.label} title={`${s.label}: ${format(s.value)}`} style={{ width: `${(s.value / total) * 100}%`, background: s.color || palette[i % palette.length] }} className="border-e-2 border-white last:border-e-0" />)}
            </div>
            <Legend items={r.segments.filter((s) => s.value > 0).map((s, i) => ({ label: `${s.label} · ${format(s.value)}`, color: s.color || palette[i % palette.length] }))} />
          </div>
        )
      })}
    </div>
  )
}

/* ───────────────────────── KPI delta badge + sparkline ───────────────────────── */
export function Sparkline({ values, color = palette[0], width = 96, height = 32 }: { values: number[]; color?: string; width?: number; height?: number }) {
  if (values.length < 2) return null
  const lo = Math.min(...values), hi = Math.max(...values), span = hi - lo || 1
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * width},${height - 3 - ((v - lo) / span) * (height - 6)}`).join(' ')
  return <svg width={width} height={height} aria-hidden style={{ direction: 'ltr' }}><polyline points={pts} fill="none" stroke={color} strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" /></svg>
}
