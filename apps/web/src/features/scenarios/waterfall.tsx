import type { Scenario } from '@kaskad/shared-types'
import { useEffect, useMemo, useRef, useState } from 'react'
import { calm, useSize } from '@/hooks'
import { layout, nearest, type Fall, type Item } from './fall'

function wrap(g: CanvasRenderingContext2D, text: string, max: number): string[] {
  const out: string[] = []
  for (const w of text.split(' ')) { const t = out.length ? `${out.at(-1)} ${w}` : w; if (out.length && g.measureText(t).width <= max) out[out.length - 1] = t; else out.push(w) }
  return out.length > 3 ? [...out.slice(0, 2), `${out[2]}…`] : out
}

function draw(g: CanvasRenderingContext2D, f: Fall, w: number, h: number, t: number, hot: Item | null, chain: Set<string>) {
  g.clearRect(0, 0, w, h)
  const floor = 74 + (h - 74) * t, font = 'Schibsted Grotesk Variable, sans-serif'
  g.save(); g.beginPath(); g.rect(0, 0, w, floor); g.clip()
  const root = f.items[0], spread = Math.min(w * 0.34, f.dense ? 420 : 200)
  const direct = f.threads.filter((x) => x.from === root)
  const order = new Map(direct.map((x, i) => [x, i]))
  const base = f.dense ? 0.34 : 0.85
  for (const pass of [0, 1]) for (const x of f.threads) {
    const lit = !!hot && chain.has(x.from.id) && chain.has(x.to.id)
    if (lit !== (pass === 1)) continue
    const k = order.get(x), sx = k === undefined ? x.from.x : root.x + ((k + 0.5) / direct.length - 0.5) * spread
    const dy = x.to.y - x.from.y, sy = x.from.y
    // Water leaves a ledge straight down, then spreads.
    const curve = (o: number) => { g.beginPath(); g.moveTo(sx + o, sy); g.bezierCurveTo(sx + o, sy + dy * 0.52, x.to.x + o, x.to.y - dy * 0.52, x.to.x + o, x.to.y); g.stroke() }
    g.globalAlpha = lit ? 1 : hot ? base * 0.4 : base
    g.strokeStyle = lit ? '#72B7FF' : '#A9B8C8'
    g.lineWidth = lit ? 1.6 : f.dense ? 0.7 : 1
    if (x.double) { curve(-1.6); curve(1.6) } else curve(0)
  }
  g.globalAlpha = 1
  f.ledges.forEach((l, i) => {
    g.strokeStyle = i ? '#4A5D73' : '#F1F5F9'; g.lineWidth = i ? 1 : 3
    g.beginPath(); if (i) { g.moveTo(0, l.y); g.lineTo(w, l.y) } else { g.moveTo(root.x - spread / 2, l.y); g.lineTo(root.x + spread / 2, l.y) } g.stroke()
    if (l.title) { g.font = `500 14px ${font}`; g.textAlign = 'left'; const tw = g.measureText(l.title).width; g.fillStyle = '#0B1017'; g.fillRect(0, l.y - 28, tw + 12, 22); g.fillStyle = '#F1F5F9'; g.fillText(l.title, 0, l.y - 12) }
  })
  g.textAlign = 'center'; g.fillStyle = '#F1F5F9'; g.font = `600 22px ${font}`; g.fillText(root.name, root.x, 46, w - 24)
  for (const i of f.items) {
    if (!i.depth) continue
    const lit = chain.has(i.id) && !!hot
    if (!f.dense || lit) { g.fillStyle = lit ? '#72B7FF' : '#F1F5F9'; g.fillRect(i.x - 1.5, i.y - 4, 3, 8) }
    if (!i.label) continue
    g.font = `${lit ? 600 : 500} 12.5px ${font}`; g.fillStyle = lit ? '#72B7FF' : hot ? '#9BAABC' : '#C5D0DC'
    const room = i.room ?? 110
    const lines = wrap(g, i.label, room), wide = Math.min(room + 8, Math.max(...lines.map((l) => g.measureText(l).width))), color = g.fillStyle
    const x = Math.max(wide / 2 + 1, Math.min(w - wide / 2 - 1, i.x))
    // The name sits on a plate, so the threads leaving this ledge pass behind it.
    g.fillStyle = '#0B1017'; g.fillRect(x - wide / 2 - 5, i.y + 7, wide + 10, lines.length * 15 + 4); g.fillStyle = color
    lines.forEach((line, n) => g.fillText(line, x, i.y + 20 + n * 15, room + 8))
  }
  g.restore()
}

/** Every recorded dependency as one falling thread. */
export function Waterfall({ scenario, onPick }: { scenario: Scenario; onPick: (id: string) => void }) {
  const [ref, { width, height }] = useSize<HTMLDivElement>()
  const canvas = useRef<HTMLCanvasElement>(null)
  const [hot, setHot] = useState<{ item: Item; x: number; y: number } | null>(null)
  const f = useMemo(() => (width && height ? layout(scenario, width, height) : null), [scenario, width, height])
  const chain = useMemo(() => {
    const s = new Set<string>()
    if (!hot || !f) return s
    const up = (id: string) => { if (s.has(id)) return; s.add(id); f.threads.forEach((t) => { if (t.to.id === id) up(t.from.id) }) }
    const down = (id: string) => f.threads.forEach((t) => { if (t.from.id === id && !s.has(t.to.id)) { s.add(t.to.id); down(t.to.id) } })
    if (hot.item.depth) { up(hot.item.id); down(hot.item.id) }
    return s
  }, [hot, f])
  const progress = useRef(0), live = useRef({ hot, chain }); live.current = { hot, chain }
  useEffect(() => {
    const c = canvas.current
    if (!c || !f) return
    const dpr = Math.min(2, devicePixelRatio), g = c.getContext('2d')!
    c.width = width * dpr; c.height = height * dpr
    let raf = 0
    const paint = () => { g.setTransform(dpr, 0, 0, dpr, 0, 0); draw(g, f, width, height, progress.current, live.current.hot?.item ?? null, live.current.chain) }
    const start = performance.now()
    const tick = (now: number) => { const t = Math.min(1, (now - start) / 1500); progress.current = calm() ? 1 : t * t * (3 - 2 * t); paint(); if (progress.current < 1) raf = requestAnimationFrame(tick) }
    void document.fonts.ready.then(() => { raf = requestAnimationFrame(tick) })
    return () => cancelAnimationFrame(raf)
  }, [f, width, height])
  useEffect(() => {
    const c = canvas.current
    if (!c || !f || progress.current < 1) return
    const dpr = Math.min(2, devicePixelRatio), g = c.getContext('2d')!
    g.setTransform(dpr, 0, 0, dpr, 0, 0); draw(g, f, width, height, 1, hot?.item ?? null, chain)
  }, [hot, chain, f, width, height])
  return (
    <div ref={ref} className="absolute inset-0">
      <canvas ref={canvas} style={{ width, height }} className="block" role="img" aria-label={`${scenario.summary} The full list follows below the drawing.`}
        onPointerMove={(e) => { const x = e.nativeEvent.offsetX, y = e.nativeEvent.offsetY, item = f && nearest(f, x, y); setHot(item?.depth ? { item, x, y } : null) }} onPointerLeave={() => setHot(null)}
        onClick={(e) => { const i = f && nearest(f, e.nativeEvent.offsetX, e.nativeEvent.offsetY); if (i && !i.id.startsWith('maker:')) onPick(i.id) }} />
      {hot && <p className="pointer-events-none absolute z-10 max-w-64 border border-rule bg-surface px-3 py-2 text-[14px] font-medium shadow-lg shadow-black/40" style={{ left: Math.max(0, Math.min(width - 256, hot.x + 14)), top: Math.max(0, hot.y - 52) }}>{hot.item.name}</p>}
    </div>
  )
}
