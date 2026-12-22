import type { Timeline as Data } from '@kaskad/shared-types'
import { useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import { useSize } from '@/hooks'
import { LOCALE, count } from '@/lib/words'

const START = 2010
const index = (m: string) => (Number(m.slice(0, 4)) - START) * 12 + Number(m.slice(5, 7)) - 1
export const monthAt = (i: number) => `${START + Math.floor(i / 12)}-${String((((i % 12) + 12) % 12) + 1).padStart(2, '0')}`
const label = (i: number) => new Intl.DateTimeFormat(LOCALE, { month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(`${monthAt(i)}-01T00:00:00Z`))

export interface Range { since: string | null; until: string | null }

/** Incidents hang below the line, confirmed exploited flaws stand above it. Both count per month on one scale. */
export function Timeline({ data, range, onRange }: { data: Data; range: Range; onRange: (r: Range) => void }) {
  const [ref, { width }] = useSize<HTMLDivElement>()
  const [at, setAt] = useState<number | null>(null)
  const [drag, setDrag] = useState<[number, number] | null>(null)
  const from = useRef<number | null>(null)
  const now = new Date(), n = (now.getFullYear() - START) * 12 + now.getMonth() + 1
  const months = useMemo(() => new Map(data.months.map((m) => [index(m.month), m])), [data])
  const H = 118, axis = 44, pad = 2
  const step = Math.max(1, (width - pad * 2) / n)
  const max = Math.max(4, ...data.months.map((m) => Math.max(m.recorded + m.press, m.exploited)))
  const below = (v: number) => Math.sqrt(v / max) * (H - axis - 18), above = (v: number) => Math.sqrt(v / max) * (axis - 6)
  const x = (i: number) => pad + (i + 0.5) * step
  const sel: [number, number] | null = drag ? [Math.min(...drag), Math.max(...drag)] : range.since || range.until ? [range.since ? index(range.since) : 0, range.until ? index(range.until) - 1 : n - 1] : null
  const find = (e: PointerEvent) => Math.max(0, Math.min(n - 1, Math.floor((e.clientX - e.currentTarget.getBoundingClientRect().left - pad) / step)))
  const set = (a: number, b: number) => onRange({ since: monthAt(Math.min(a, b)), until: monthAt(Math.max(a, b) + 1) })
  const key = (e: KeyboardEvent) => {
    const d = { ArrowLeft: -1, ArrowRight: 1, PageUp: -12, PageDown: 12 }[e.key]
    if (d) { e.preventDefault(); setAt((v) => Math.max(0, Math.min(n - 1, (v ?? n - 1) + d))) }
    if (e.key === 'Enter' && at !== null) { const y = Math.floor(at / 12) * 12; set(y, Math.min(n - 1, y + 11)) }
    if (e.key === 'Escape') onRange({ since: null, until: null })
  }
  const gap = data.gap && [index(data.gap.from.slice(0, 7)) + 1, index(data.gap.to.slice(0, 7))]
  const here = at !== null ? months.get(at) : undefined
  return (
    <div ref={ref} className="relative select-none">
      {width > 0 && (
        <svg width={width} height={H} role="application" tabIndex={0} aria-label="Incidents and exploited flaws by month since 2010. Arrow keys move by month, Enter selects a year, Escape clears." onKeyDown={key} className="block touch-pan-y"
          onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); from.current = find(e); setDrag([from.current, from.current]) }}
          onPointerMove={(e) => { const i = find(e); setAt(i); if (from.current !== null) setDrag([from.current, i]) }}
          onPointerUp={() => { if (drag) { if (drag[0] === drag[1]) { const y = Math.floor(drag[0] / 12) * 12; set(y, Math.min(n - 1, y + 11)) } else set(...drag) } from.current = null; setDrag(null) }}
          onPointerCancel={() => { from.current = null; setDrag(null) }} onPointerLeave={() => setAt(null)}>
          <defs><pattern id="nodata" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><path d="M0 0V6" stroke="#293747" strokeWidth="1.2" /></pattern></defs>
          {gap && gap[1] > gap[0] && <g><rect x={x(gap[0]) - step / 2} y={axis + 1} width={(gap[1] - gap[0]) * step} height={H - axis - 18} fill="url(#nodata)" />{(gap[1] - gap[0]) * step > 120 && <text x={x((gap[0] + gap[1]) / 2)} y={axis + 32} textAnchor="middle" className="fill-mute text-[12px]" stroke="#0B1017" strokeWidth="5" paintOrder="stroke">No open incident data</text>}</g>}
          {sel && <rect x={x(sel[0]) - step / 2} y={0} width={(sel[1] - sel[0] + 1) * step} height={H - 15} fill="#72B7FF" opacity="0.1" />}
          <line x1={0} x2={width} y1={axis} y2={axis} stroke="#4A5D73" />
          {[...months].map(([i, m]) => i >= 0 && i < n && (
            <g key={i} opacity={sel && (i < sel[0] || i > sel[1]) ? 0.3 : 1} strokeWidth={Math.max(1, Math.min(2.4, step * 0.55))}>
              {m.recorded > 0 && <line x1={x(i)} x2={x(i)} y1={axis} y2={axis + below(m.recorded)} stroke="#C5D0DC" />}
              {m.press > 0 && <line x1={x(i)} x2={x(i)} y1={axis + below(m.recorded)} y2={axis + below(m.recorded + m.press)} stroke="#C5D0DC" strokeDasharray="4 2" />}
              {m.exploited > 0 && <line x1={x(i)} x2={x(i)} y1={axis} y2={axis - above(m.exploited)} stroke="#E36F6F" />}
            </g>))}
          {Array.from({ length: Math.ceil(n / 12) }, (_, y) => (width > 720 || y % 4 === 0) && <text key={y} x={x(y * 12) - step / 2} y={H - 3} className="fill-mute text-[11.5px] tabular-nums">{START + y}</text>)}
          {at !== null && <line x1={x(at)} x2={x(at)} y1={0} y2={H - 15} stroke="#F1F5F9" strokeWidth="1" opacity="0.5" />}
        </svg>
      )}
      {at !== null && (
        <div className="pointer-events-none absolute bottom-full z-10 mb-1 w-52 border border-rule bg-surface px-3 py-2 text-[13px] shadow-lg shadow-black/40" style={{ left: Math.max(0, Math.min(width - 208, x(at) - 104)) }}>
          <p className="mb-1 font-semibold">{label(at)}</p>
          <p><strong className="tabular-nums">{count((here?.recorded ?? 0) + (here?.press ?? 0))}</strong> <span className="text-mute">incidents</span></p>
          <p><strong className="tabular-nums">{count(here?.exploited ?? 0)}</strong> <span className="text-mute">flaws confirmed in use</span></p>
        </div>
      )}
    </div>
  )
}
