import { useQuery } from '@tanstack/react-query'
import { useEffect, useMemo, useRef, useState } from 'react'
import { z } from 'zod'
import { useSize } from '@/hooks'
import { get } from '@/lib/api'

const Rows = z.array(z.tuple([z.string(), z.string(), z.number(), z.number(), z.boolean(), z.boolean(), z.string().nullable(), z.string().nullable()]))
const M = { l: 46, r: 14, t: 12, b: 42 }

/** Severity against likelihood. Every stroke is one real flaw. */
export function Field({ match, onPick }: { match: string; onPick: (id: string) => void }) {
  const q = useQuery({ queryKey: ['field'], queryFn: () => get(Rows, '/vulnerabilities/field') })
  const [ref, { width }] = useSize<HTMLDivElement>()
  const canvas = useRef<HTMLCanvasElement>(null)
  const [hot, setHot] = useState<{ i: number; x: number; y: number } | null>(null)
  const H = Math.max(250, Math.min(330, width * 0.36))
  const marks = useMemo(() => {
    const w = width - M.l - M.r, h = H - M.t - M.b
    // Scores repeat, so strokes with the same severity are nudged apart by a fixed amount taken from the identifier.
    return (q.data ?? []).map((r) => ({ r, x: M.l + r[3] * w, y: M.t + (1 - (r[2] - 2) / 8) * h + ((parseInt(r[0].slice(0, 4), 16) / 65535) - 0.5) * 9 }))
  }, [q.data, width, H])
  const term = match.trim().toLowerCase()
  useEffect(() => {
    const c = canvas.current
    if (!c || !width) return
    const d = Math.min(2, devicePixelRatio), g = c.getContext('2d')!
    c.width = width * d; c.height = H * d; g.scale(d, d); g.clearRect(0, 0, width, H)
    g.font = '12.5px Schibsted Grotesk Variable, sans-serif'; g.lineWidth = 1
    for (const v of [2, 4, 6, 8, 10]) { const y = M.t + (1 - (v - 2) / 8) * (H - M.t - M.b); g.strokeStyle = '#1D2937'; g.beginPath(); g.moveTo(M.l, y); g.lineTo(width - M.r, y); g.stroke(); g.fillStyle = '#9BAABC'; g.textAlign = 'right'; g.fillText(String(v), M.l - 10, y + 4) }
    for (const v of [0, 0.25, 0.5, 0.75, 1]) { g.textAlign = v === 0 ? 'left' : v === 1 ? 'right' : 'center'; g.fillText(`${v * 100}%`, M.l + v * (width - M.l - M.r), H - 22) }
    for (const pass of [false, true]) for (const m of marks) {
      if (m.r[5] !== pass) continue
      const on = !term || `${m.r[1]} ${m.r[7] ?? ''}`.toLowerCase().includes(term)
      g.globalAlpha = on ? (term ? 1 : 0.62) : 0.1; g.strokeStyle = pass ? '#E36F6F' : '#C5D0DC'; g.lineWidth = 1.2
      g.beginPath(); g.moveTo(m.x, m.y - 5); g.lineTo(m.x, m.y + 5); g.stroke()
    }
    g.globalAlpha = 1
    if (hot) { const m = marks[hot.i]; if (m) { g.strokeStyle = '#72B7FF'; g.lineWidth = 3; g.beginPath(); g.moveTo(m.x, m.y - 9); g.lineTo(m.x, m.y + 9); g.stroke() } }
  }, [marks, term, width, H, hot])
  const find = (x: number, y: number) => { let b = -1, d = 20; marks.forEach((m, i) => { const v = Math.hypot(m.x - x, m.y - y); if (v < d && (!term || `${m.r[1]} ${m.r[7] ?? ''}`.toLowerCase().includes(term))) { d = v; b = i } }); return b }
  const h = hot && marks[hot.i]?.r
  return (
    <figure>
      <figcaption className="mb-3 flex flex-wrap items-center gap-x-6 gap-y-1 text-[14px] text-mute"><span>Up: more severe. Right: more likely to be used somewhere in the next 30 days.</span><span className="flex items-center gap-2"><i className="h-3.5 w-[2px] bg-crit" />Used in ransomware attacks</span><span className="flex items-center gap-2"><i className="h-3.5 w-[2px] bg-soft" />Other flaws</span></figcaption>
      <div ref={ref} className="relative" style={{ height: H }}>
        {q.isPending && <div className="etching absolute inset-0" />}
        <canvas ref={canvas} style={{ width, height: H }} className={h ? 'cursor-pointer' : ''} role="img" aria-label="Severity and likelihood of every flaw on record. The list below holds the same figures."
          onPointerMove={(e) => { const i = find(e.nativeEvent.offsetX, e.nativeEvent.offsetY); setHot(i < 0 ? null : { i, x: e.nativeEvent.offsetX, y: e.nativeEvent.offsetY }) }} onPointerLeave={() => setHot(null)} onClick={(e) => { const i = find(e.nativeEvent.offsetX, e.nativeEvent.offsetY); if (i >= 0) onPick(marks[i].r[0]) }} />
        <span className="pointer-events-none absolute bottom-0 left-[46px] text-[13px] text-mute">Estimated likelihood</span>
        {h && <div className="pointer-events-none absolute z-10 w-72 border border-rule bg-surface px-3 py-2 text-[14px] shadow-lg shadow-black/40" style={{ left: Math.max(0, Math.min(width - 288, hot.x + 14)), top: hot.y > H / 2 ? hot.y - 100 : hot.y + 14 }}><p className="font-semibold">{h[1]}</p><p className="mt-1 text-soft">Severity {h[2]} of 10, likelihood {(h[3] * 100).toFixed(h[3] < 0.1 ? 1 : 0)}%</p></div>}
      </div>
    </figure>
  )
}
