import type { Entity, EntityType } from '@kaskad/shared-types'

export interface Point { x: number; y: number }
export const TYPE_ORDER: EntityType[] = ['incident', 'vulnerability', 'software', 'infrastructure', 'organisation', 'advisory', 'country', 'sector', 'threat_actor', 'campaign', 'malware', 'technology', 'technique', 'ip_address', 'domain', 'certificate']
const GAP = 92

/** Each type gets its own arc around the centre, so position carries meaning and the picture is the same every time. */
export function arrange(focus: string, nodes: Pick<Entity, 'id' | 'type'>[]): Map<string, Point> {
  const out = new Map<string, Point>([[focus, { x: 0, y: 0 }]])
  const groups = TYPE_ORDER.map((t) => nodes.filter((n) => n.type === t && n.id !== focus)).filter((g) => g.length)
  const total = groups.reduce((s, g) => s + Math.sqrt(g.length), 0)
  if (!total) return out
  // Neighbouring types stay a clear step apart, however few members they have.
  const space = groups.length > 1 ? Math.min(0.36, 5 / groups.length) : 0, spare = Math.PI * 2 - space * groups.length
  const share = (g: unknown[]) => space + (Math.sqrt(g.length) / total) * spare
  let angle = -Math.PI / 2 - share(groups[0]) / 2
  for (const g of groups) {
    const sweep = share(g), usable = sweep - space
    let i = 0
    for (let ring = 0; i < g.length; ring++) {
      const r = 215 + ring * 96, room = Math.max(1, Math.floor((usable * r) / GAP) + (groups.length > 1 ? 1 : 0)), n = Math.min(room, g.length - i)
      for (let k = 0; k < n; k++, i++) {
        // Odd rings sit half a step round, unless that would push them out of their arc.
        const shift = ring % 2 && groups.length === 1 ? 0.5 / n : 0
        const a = angle + sweep / 2 + (n === 1 ? 0 : (k / (groups.length > 1 ? n - 1 : n) - 0.5 + shift)) * usable
        out.set(g[i].id, { x: Math.cos(a) * r, y: Math.sin(a) * r })
      }
    }
    angle += sweep
  }
  return out
}

/** New neighbours fan outward from the node that was opened, away from the centre, and step out until they find room. */
export function fan(parent: Point, fresh: string[], taken: Iterable<Point>): Map<string, Point> {
  const out = new Map<string, Point>(), used = [...taken]
  const heading = Math.hypot(parent.x, parent.y) < 1 ? 0 : Math.atan2(parent.y, parent.x)
  let i = 0
  for (let ring = 0; i < fresh.length && ring < 60; ring++) {
    const r = 170 + ring * 62, spread = Math.PI * Math.min(1.5, 0.85 + ring * 0.05), n = Math.max(3, Math.floor((spread * r) / GAP))
    for (let k = 0; k <= n && i < fresh.length; k++) {
      const a = heading + (k % 2 ? 1 : -1) * Math.ceil(k / 2) * (spread / n)
      const p = { x: parent.x + Math.cos(a) * r, y: parent.y + Math.sin(a) * r }
      if (used.every((u) => Math.hypot(u.x - p.x, u.y - p.y) > 66)) { used.push(p); out.set(fresh[i++], p) }
    }
  }
  return out
}
