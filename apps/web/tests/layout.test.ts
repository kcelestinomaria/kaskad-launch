import type { Scenario } from '@kaskad/shared-types'
import { describe, expect, it } from 'vitest'
import { arrange, fan, type Point } from '@/features/intelligence/layout'
import { layout, nearest } from '@/features/scenarios/fall'

const TYPES = ['software', 'advisory', 'country', 'incident'] as const
const nodes = (n: number) => Array.from({ length: n }, (_, i) => ({ id: `n${i}`, type: TYPES[i % 4] }))
const closest = (ps: Point[]) => Math.min(...ps.flatMap((a, i) => ps.slice(i + 1).map((b) => Math.hypot(a.x - b.x, a.y - b.y))))

describe('graph layout', () => {
  it('gives the same picture every time', () => expect([...arrange('n0', nodes(40))]).toEqual([...arrange('n0', nodes(40))]))
  it.each([1, 2, 9, 48, 90, 200])('places %i nodes without collisions', (n) => {
    const at = arrange('n0', nodes(n))
    expect(at.size).toBe(n)
    if (n > 1) expect(closest([...at.values()])).toBeGreaterThan(50)
  })
  it('keeps each type on its own side', () => {
    const at = arrange('f', nodes(24)), mean = (t: number) => { const ps = [...at].filter(([k]) => k !== 'f' && Number(k.slice(1)) % 4 === t).map((x) => x[1]); return Math.atan2(ps.reduce((s, p) => s + p.y, 0), ps.reduce((s, p) => s + p.x, 0)) }
    expect(new Set([0, 1, 2, 3].map((t) => mean(t).toFixed(1))).size).toBe(4)
  })
  it('fans new nodes into free space, away from the centre', () => {
    const at = arrange('n0', nodes(60)), parent = at.get('n7')!, fresh = Array.from({ length: 60 }, (_, i) => `x${i}`)
    const added = fan(parent, fresh, at.values())
    expect(added.size).toBe(60)
    expect(closest([...at.values(), ...added.values()])).toBeGreaterThan(50)
  })
  it('lays out 500 nodes well inside a frame budget', () => {
    const t = performance.now(); arrange('n0', nodes(500)); expect(performance.now() - t).toBeLessThan(50)
  })
})

const item = (id: string, depth: number, via: string[], maker: string | null = null) => ({ id, name: id, type: 'software' as const, depth, via, maker, service: null, synthetic: false })
const scenario = (items: ReturnType<typeof item>[]) => ({ root: { id: 'r', name: 'Root' }, items: [item('r', 0, []), ...items], edges: [] }) as unknown as Scenario

describe('waterfall', () => {
  it('draws one thread for every dependency, including shared ones', () => {
    const f = layout(scenario([item('a', 1, ['r']), item('b', 1, ['r']), item('c', 2, ['a', 'b'])]), 1000, 600)
    expect(f.threads).toHaveLength(4)
    expect(f.ledges.map((l) => l.y)).toEqual([...f.ledges.map((l) => l.y)].sort((a, b) => a - b))
  })
  it('gathers a crowd by maker and names the largest', () => {
    const many = Array.from({ length: 300 }, (_, i) => item(`p${i}`, 1, ['r'], i < 90 ? 'Big' : `M${i % 40}`)).sort((a, b) => a.maker!.localeCompare(b.maker!))
    const f = layout(scenario(many), 1200, 600)
    expect(f.dense).toBe(true)
    expect(f.threads).toHaveLength(600)
    expect(f.items.some((i) => i.label === 'Big  90')).toBe(true)
    const xs = f.items.filter((i) => i.label).map((i) => i.x).sort((a, b) => a - b)
    xs.slice(1).forEach((x, i) => expect(x - xs[i]).toBeGreaterThan(104))
  })
  it.each([320, 1400])('keeps everything on a %i px canvas', (w) => layout(scenario([item('a', 1, ['r']), item('b', 1, ['r'])]), w, 500).items.forEach((i) => { expect(i.x).toBeGreaterThan(0); expect(i.x).toBeLessThan(w) }))
  it.each([340, 1100])('never lets two names share the same space at %i px', (w) => {
    const row = layout(scenario(Array.from({ length: 14 }, (_, i) => item(`n${i}`, 1, ['r']))), w, 500).items.filter((i) => i.depth && i.label)
    row.slice(1).forEach((i, k) => expect(i.x - row[k].x).toBeGreaterThan((i.room! + row[k].room!) / 2))
    expect(Math.min(...row.map((i) => i.room!))).toBeGreaterThanOrEqual(58)
  })
  it('finds the thread under the pointer', () => {
    const f = layout(scenario([item('a', 1, ['r']), item('b', 1, ['r'])]), 1000, 500), a = f.items[1]
    expect(nearest(f, a.x + 5, a.y + 4)?.id).toBe('a')
    expect(nearest(f, 500, a.y)).toBeNull()
  })
})
