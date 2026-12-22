import type { Scenario } from '@kaskad/shared-types'

export interface Item { room?: number; id: string; name: string; x: number; y: number; depth: number; label?: string; anchor?: 'start' | 'middle' }
export interface Thread { from: Item; to: Item; double: boolean }
export interface Ledge { y: number; title: string }
export interface Fall { items: Item[]; threads: Thread[]; ledges: Ledge[]; dense: boolean }

/** Places a scenario as a waterfall: one ledge per step away from the start, one thread per recorded dependency. */
export function layout(s: Scenario, width: number, height: number): Fall {
  const rest = s.items.filter((i) => i.depth > 0)
  const dense = rest.length > 60
  // On a wide drawing the left margin is kept free for the ledge titles.
  const top = 74, side = width > 860 ? dense ? Math.min(236, width * 0.2) : 176 : Math.min(34, width * 0.08), inner = width - side * 2
  const root: Item = { id: s.root.id, name: s.root.name, x: width / 2, y: top, depth: 0 }
  const depths = [...new Set(rest.map((i) => i.depth))].sort((a, b) => a - b)
  const makers = dense ? [...rest.reduce((m, i) => m.set(i.maker ?? 'Maker not stated', (m.get(i.maker ?? 'Maker not stated') ?? 0) + 1), new Map<string, number>())] : []
  const rows = depths.length + (makers.length ? 1 : 0)
  if (!rows) return { items: [root], threads: [], ledges: [{ y: top, title: '' }], dense }
  const drop = (height - top - (dense ? 96 : 84)) / rows
  const items = [root], threads: Thread[] = [], at = new Map([[root.id, root]])
  const ledges: Ledge[] = [{ y: top, title: '' }]
  for (const [row, d] of depths.entries()) {
    const line = rest.filter((i) => i.depth === d)
    // Sit each item under what it relies on, which keeps threads from crossing more than they must.
    if (!dense && d > 1) line.sort((a, b) => mean(a.via) - mean(b.via))
    const y = top + drop * (row + 1)
    ledges.push({ y, title: d === 1 ? (dense ? `${line.length.toLocaleString('en')} products that contain it` : 'Relies on it directly') : d === 2 ? 'One step further' : `${d - 1} steps further` })
    // Names get the space between neighbours. Where that is too narrow to read, only every second or third is written.
    const gap = line.length > 1 ? inner / (line.length - 1) : inner, every = Math.max(1, Math.ceil(74 / gap))
    line.forEach((i, k) => {
      const it: Item = { id: i.id, name: i.name, depth: d, y, x: side + (line.length === 1 ? inner / 2 : (k / (line.length - 1)) * inner), label: dense || k % every ? undefined : i.name, room: Math.min(width < 600 ? 92 : 190, gap * every - 14) }
      items.push(it); at.set(i.id, it)
    })
  }
  const state = new Map(s.edges.map((e) => [`${e.source}>${e.target}`, e.state]))
  for (const i of rest) for (const v of i.via) { const a = at.get(v), b = at.get(i.id); if (a && b) threads.push({ from: a, to: b, double: state.get(`${i.id}>${v}`) === 'hypothetical' }) }
  if (makers.length) {
    // Threads gather again at the makers who would have to act.
    const y = top + drop * rows, by = new Map<string, Item[]>()
    rest.forEach((i) => { const k = i.maker ?? 'Maker not stated'; by.set(k, [...(by.get(k) ?? []), at.get(i.id)!]) })
    ledges.push({ y, title: `${makers.length} makers would have to act` })
    const row: Item[] = []
    for (const [name, line] of [...by].sort((a, b) => mid(a[1]) - mid(b[1]))) {
      const m: Item = { id: `maker:${name}`, name: `${name}, ${line.length} product${line.length === 1 ? '' : 's'}`, x: mid(line), y, depth: 9 }
      row.push(m); items.push(m); line.forEach((from) => threads.push({ from, to: m, double: false }))
    }
    // The largest makers get their names first; smaller ones only where there is room left.
    const named: Item[] = []
    for (const m of [...row].sort((a, b) => size(b) - size(a))) if (named.length < 14 && size(m) > 4 && named.every((n) => Math.abs(n.x - m.x) > 104)) { m.label = `${m.id.slice(6)}  ${size(m)}`; named.push(m) }
  }
  return { items, threads, ledges, dense }
  function size(m: Item) { return makers.find((x) => `maker:${x[0]}` === m.id)?.[1] ?? 0 }
  function mean(via: string[]) { const xs = via.map((v) => at.get(v)?.x ?? width / 2); return xs.reduce((a, b) => a + b, 0) / Math.max(1, xs.length) }
}
const mid = (l: Item[]) => l.reduce((a, b) => a + b.x, 0) / l.length

export function nearest(f: Fall, x: number, y: number): Item | null {
  let best: Item | null = null, d = 26
  for (const i of f.items) { const dy = Math.abs(i.y - y), v = Math.hypot(i.x - x, dy * 0.55); if (dy < 46 && v < d) { d = v; best = i } }
  return best
}
