import { Briefing, Graph, type Entity, type EntityType, type Relationship, type State } from '@kaskad/shared-types'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import type { Core } from 'cytoscape'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Etching, Problem } from '@/components/feedback'
import { StateLine, TypeGlyph, UiIcon } from '@/components/glyphs'
import { AddToInvestigation } from '@/components/investigate'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/field'
import { useDesktop, usePanel, useSize, useTitle } from '@/hooks'
import { download, get, query, request } from '@/lib/api'
import { cn } from '@/lib/cn'
import { LINK, STATE, STATES, TYPE, confidenceWord, count, date, shortName } from '@/lib/words'
import { GraphCanvas } from './canvas'
import { TYPE_ORDER, arrange, fan, type Point } from './layout'

const NODE_LIMIT = 500, EDGE_LIMIT = 1500, STEP = 36
interface Book { nodes: Map<string, Entity>; edges: Map<string, Relationship>; at: Map<string, Point>; opened: Set<string>; totals: Record<string, number> }

export default function Intelligence() {
  const [params, set] = useSearchParams()
  const focus = params.get('focus')
  const lead = useQuery({ queryKey: ['briefing', null], queryFn: () => get(Briefing, '/briefing'), enabled: !focus })
  useEffect(() => { const first = lead.data?.developments[0]?.entity.id; if (!focus && first) set((p) => { p.set('focus', first); return p }, { replace: true }) }, [focus, lead.data, set])
  useTitle('Intelligence')
  if (lead.error) return <Problem error={lead.error} retry={() => void lead.refetch()} className="p-8" />
  if (!focus) return <Etching className="max-w-md p-8" />
  return <Explorer focus={focus} with={params.get('with')} only={params.get('type') as EntityType | null} key={focus + (params.get('with') ?? '') + (params.get('type') ?? '')} />
}

function Explorer({ focus, with: extra, only }: { focus: string; with: string | null; only: EntityType | null }) {
  const [, set] = useSearchParams()
  const qc = useQueryClient(), desktop = useDesktop()
  const { entity, link, openEntity, openLink } = usePanel()
  const [states, setStates] = useState<Set<State>>(new Set(STATES))
  const [minimum, setMinimum] = useState(0)
  const [hidden, setHidden] = useState<Set<EntityType>>(new Set())
  const [find, setFind] = useState(''), [list, setList] = useState(false), [filters, setFilters] = useState(false)
  const [book, setBook] = useState<Book | null>(null)
  const [busy, setBusy] = useState<string | null>(null), [note, setNote] = useState<string | null>(null)
  const [span, setSpan] = useState<[number, number] | null>(null)
  const cy = useRef<Core | null>(null)

  // The server filters, so a strict setting returns the strongest links instead of hiding some of a weak page.
  const filter = useMemo(() => ({ states: states.size === STATES.length ? [] : [...states], minConfidence: minimum || null }), [states, minimum])
  const load = useCallback((id: string, opts: { types?: string[]; offset?: number; limit?: number } = {}) => {
    const path = `/entities/${id}/neighbours${query({ ...filter, limit: STEP, ...opts })}`
    return qc.fetchQuery({ queryKey: ['near', path], queryFn: () => get(Graph, path) })
  }, [filter, qc])

  const base = useQuery({
    queryKey: ['explore', focus, extra, only, filter], enabled: states.size > 0,
    queryFn: async () => {
      const g = await get(Graph, `/entities/${focus}/neighbours${query({ ...filter, types: only ? [only] : [], limit: only ? 90 : extra ? 14 : 48 })}`)
      const chain = extra ? await get(Graph, `/graph${query({ ids: [focus, ...extra.split(',')].join(',') })}`) : null
      return { g, chain }
    },
  })
  useEffect(() => {
    if (!base.data) return
    const { g, chain } = base.data
    const at = arrange(focus, g.nodes)
    if (chain) {
      const ids = [focus, ...extra!.split(',')]
      ids.forEach((id, i) => at.set(id, { x: i * 250, y: 0 }))
      const others = g.nodes.filter((n) => !ids.includes(n.id))
      const left = arrange(focus, others)
      others.forEach((n) => { const p = left.get(n.id)!; at.set(n.id, { x: -Math.abs(p.x) * 0.9 - 60, y: p.y }) })
    }
    const all = [...g.nodes, ...(chain?.nodes ?? [])], links = [...g.edges, ...(chain?.edges ?? [])]
    setBook({ nodes: new Map(all.map((n) => [n.id, n])), edges: new Map(links.map((e) => [e.id, e])), at, opened: new Set([focus]), totals: g.totals })
  }, [base.data, focus, extra])

  const expand = useCallback(async (id: string) => {
    if (!book || busy) return
    if (book.nodes.size >= NODE_LIMIT) { setNote(`The graph holds up to ${NODE_LIMIT} items. Centre on something to start fresh.`); return }
    setBusy(id); setNote(null)
    try {
      const g = await load(id)
      const fresh = g.nodes.filter((n) => !book.nodes.has(n.id)).slice(0, NODE_LIMIT - book.nodes.size)
      const at = new Map(book.at)
      fan(at.get(id) ?? { x: 0, y: 0 }, fresh.map((n) => n.id), at.values()).forEach((p, k) => at.set(k, p))
      const nodes = new Map(book.nodes); fresh.forEach((n) => nodes.set(n.id, n))
      const edges = new Map(book.edges); g.edges.forEach((e) => { if (edges.size < EDGE_LIMIT && nodes.has(e.source) && nodes.has(e.target)) edges.set(e.id, e) })
      setBook({ ...book, nodes, edges, at, opened: new Set(book.opened).add(id) })
      if (!fresh.length) setNote('Everything linked to this is already shown.')
      else if (g.truncated) setNote(`Added the ${fresh.length} strongest links. More exist.`)
    } catch (e) { setNote(e instanceof Error ? e.message : 'That could not be loaded.') } finally { setBusy(null) }
  }, [book, busy, load])

  const shown = useMemo(() => {
    if (!book) return { nodes: [], edges: [] }
    const nodes = [...book.nodes.values()].filter((n) => n.id === focus || !hidden.has(n.type)), ids = new Set(nodes.map((n) => n.id))
    return { nodes, edges: [...book.edges.values()].filter((e) => ids.has(e.source) && ids.has(e.target)) }
  }, [book, hidden, focus])
  const found = useMemo(() => new Set(find.trim().length > 1 ? shown.nodes.filter((n) => `${n.name} ${n.aliases.join(' ')}`.toLowerCase().includes(find.trim().toLowerCase())).map((n) => n.id) : []), [find, shown])
  const dim = useMemo(() => {
    const d = new Set<string>()
    if (span) shown.nodes.forEach((n) => { const t = n.firstSeen ? +new Date(n.firstSeen) : null; if (n.id !== focus && (t === null || t < span[0] || t > span[1])) d.add(n.id) })
    return d
  }, [span, shown, focus])
  useEffect(() => { if (found.size === 1) cy.current?.animate({ center: { eles: cy.current.getElementById([...found][0]) } }, { duration: 300 }) }, [found])

  const centre = book?.nodes.get(focus)
  const recentre = (id: string) => set((p) => { p.set('focus', id); p.delete('with'); p.delete('type'); return p })
  const types = TYPE_ORDER.filter((t) => book && [...book.nodes.values()].some((n) => n.type === t && n.id !== focus))
  const ids = shown.nodes.map((n) => n.id)
  const save = async (kind: 'stix' | 'json' | 'png') => {
    try {
      if (kind === 'png') return download('kaskad-graph.png', cy.current!.png({ output: 'blob', bg: '#0B1017', scale: 2, full: true }) as unknown as Blob, 'image/png')
      if (kind === 'json') return download('kaskad-graph.json', JSON.stringify(shown, null, 2), 'application/json')
      download('kaskad-graph.stix.json', JSON.stringify(await (await request(`/export/stix${query({ ids: ids.slice(0, 100).join(',') })}`)).json(), null, 2), 'application/json')
      if (ids.length > 100) setNote('STIX export holds the first 100 items.')
    } catch (e) { setNote(e instanceof Error ? e.message : 'The export failed.') }
  }

  const panel = (
    <div className="space-y-7 text-[14.5px]">
      <div><label htmlFor="find" className="mb-1.5 block text-mute">Find in this graph</label><Input id="find" type="search" value={find} onChange={(e) => setFind(e.target.value)} placeholder="Name or alias" className="h-9" />{find.trim().length > 1 && <p className="mt-1 text-[13px] text-mute">{found.size ? `${found.size} found, ringed in blue` : 'Not in view'}</p>}</div>
      <fieldset><legend className="mb-1.5 text-mute">Certainty</legend>{STATES.map((s) => (
        <label key={s} className="flex min-h-8 cursor-pointer items-center gap-3 hover:text-accent"><input type="checkbox" className="size-4 accent-[#72B7FF]" checked={states.has(s)} onChange={() => setStates((v) => { const n = new Set(v); if (n.has(s)) n.delete(s); else n.add(s); return n })} /><StateLine state={s} className="text-soft" />{STATE[s].name}</label>))}</fieldset>
      <div><label htmlFor="conf" className="mb-1.5 flex justify-between text-mute">Confidence<span className="text-ink">{minimum ? `${confidenceWord(minimum)} or better` : 'Any'}</span></label><input id="conf" type="range" min={0} max={0.9} step={0.05} value={minimum} onChange={(e) => setMinimum(Number(e.target.value))} className="w-full accent-[#72B7FF]" /></div>
      <fieldset><legend className="mb-1.5 text-mute">Show</legend>{types.map((t) => (
        <label key={t} className="flex min-h-8 cursor-pointer items-center gap-3 hover:text-accent"><input type="checkbox" className="size-4 accent-[#72B7FF]" checked={!hidden.has(t)} onChange={() => setHidden((v) => { const n = new Set(v); if (n.has(t)) n.delete(t); else n.add(t); return n })} /><TypeGlyph type={t} className="text-soft" /><span className="flex-1">{TYPE[t].many}</span><span className="text-[13px] text-mute tabular-nums">{[...book!.nodes.values()].filter((n) => n.type === t && n.id !== focus).length}{(book!.totals[t] ?? 0) > [...book!.nodes.values()].filter((n) => n.type === t && n.id !== focus).length && ` of ${count(book!.totals[t])}`}</span></label>))}</fieldset>
      <div><p className="mb-1.5 text-mute">Save</p><div className="flex gap-2"><Button size="sm" onClick={() => void save('png')}>Image</Button><Button size="sm" onClick={() => void save('json')}>Data</Button><Button size="sm" onClick={() => void save('stix')} title="STIX 2.1, the standard exchange format">STIX</Button></div></div>
    </div>
  )
  return (
    <div className="flex h-full">
      {desktop && book && <div className="w-[264px] shrink-0 overflow-y-auto border-r border-rule p-5">{panel}</div>}
      <div className="flex min-w-0 flex-1 flex-col pb-14 lg:pb-0">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-rule px-4 py-3 lg:px-6">
          <h1 className="min-w-0 flex-1 basis-60 truncate text-[17px] font-semibold">{centre ? <>{shortName(centre)} <span className="font-normal text-mute">and {plural(shown.nodes.length - 1)}</span></> : base.error ? 'Record not available' : 'Loading'}</h1>
          {!desktop && <Button size="sm" aria-expanded={filters} onClick={() => setFilters(!filters)}>Filters</Button>}
          <Button size="sm" aria-pressed={list} onClick={() => setList(!list)}>{list ? 'Show graph' : 'Show as list'}</Button>
          <AddToInvestigation ids={ids.slice(0, 40)} suggestion={centre ? shortName(centre) : 'Graph'} label="Investigate this" />
        </div>
        {filters && !desktop && book && <div className="max-h-[50dvh] overflow-y-auto border-b border-rule p-5">{panel}</div>}
        <div className="relative min-h-0 flex-1">
          {base.error ? <Problem error={base.error} retry={() => void base.refetch()} className="p-8" /> : states.size === 0 ? <p className="p-8 text-mute">Choose at least one level of certainty.</p> : !book ? <Etching className="max-w-md p-8" /> : list ? <LinkList {...shown} onNode={openEntity} onEdge={openLink} /> : (
            <>
              <GraphCanvas {...shown} at={book.at} focus={focus} selected={entity ?? link} dim={dim} found={found} onNode={openEntity} onEdge={openLink} onOpen={(id) => void expand(id)} onReady={(c) => { cy.current = c }} />
              {entity && book.nodes.has(entity) && (
                <div className="animate-rise absolute top-4 left-4 flex max-w-[calc(100%-2rem)] flex-wrap items-center gap-2 border border-rule bg-surface p-2 pl-3 text-[14px] shadow-lg shadow-black/40">
                  <span className="max-w-52 truncate font-medium">{shortName(book.nodes.get(entity)!)}</span>
                  {!book.opened.has(entity) && <Button size="sm" variant="solid" disabled={!!busy} onClick={() => void expand(entity)}>{busy === entity ? 'Opening' : 'Open its connections'}</Button>}
                  {entity !== focus && <Button size="sm" onClick={() => recentre(entity)}>Centre here</Button>}
                </div>
              )}
              {!entity && !link && <p className="pointer-events-none absolute right-16 bottom-4 left-5 text-[13.5px] text-mute">Select anything to read about it. Double-click to open its connections.</p>}
              <div className="absolute right-4 bottom-4 flex flex-col border border-rule bg-ground">
                <button type="button" aria-label="Zoom in" onClick={() => cy.current?.zoom({ level: cy.current.zoom() * 1.3, renderedPosition: { x: cy.current.width() / 2, y: cy.current.height() / 2 } })} className="grid size-9 place-items-center text-lg text-mute hover:bg-raised hover:text-ink">+</button>
                <button type="button" aria-label="Zoom out" onClick={() => cy.current?.zoom({ level: cy.current.zoom() / 1.3, renderedPosition: { x: cy.current.width() / 2, y: cy.current.height() / 2 } })} className="grid size-9 place-items-center border-t border-rule text-lg text-mute hover:bg-raised hover:text-ink">−</button>
                <button type="button" onClick={() => cy.current?.fit(undefined, 50)} className="grid size-9 place-items-center border-t border-rule text-[12px] text-mute hover:bg-raised hover:text-ink">Fit</button>
              </div>
              {note && <p role="status" className="animate-rise absolute top-4 right-4 flex items-center gap-2 border border-rule bg-surface py-1 pr-1 pl-3 text-[14px]">{note}<button type="button" aria-label="Dismiss" onClick={() => setNote(null)} className="grid size-7 place-items-center text-mute hover:text-ink"><UiIcon name="close" className="size-3.5" /></button></p>}
            </>
          )}
        </div>
        {book && !list && <DateStrip nodes={shown.nodes} span={span} onSpan={setSpan} />}
      </div>
    </div>
  )
}
const plural = (n: number) => `${count(n)} linked ${n === 1 ? 'record' : 'records'}`

/** Every dated record in view, on one line. Drag across a period to bring only that period forward. */
function DateStrip({ nodes, span, onSpan }: { nodes: Entity[]; span: [number, number] | null; onSpan: (s: [number, number] | null) => void }) {
  const [ref, { width }] = useSize<HTMLDivElement>()
  const from = useRef<number | null>(null)
  const times = nodes.flatMap((n) => (n.firstSeen ? [+new Date(n.firstSeen)] : [])).sort((a, b) => a - b)
  if (times.length < 3) return null
  const a = times[0], b = times.at(-1)! + 1, x = (t: number) => ((t - a) / (b - a)) * (width - 12) + 6, back = (px: number) => a + (Math.max(0, Math.min(width - 12, px - 6)) / (width - 12)) * (b - a)
  return (
    <div className="border-t border-rule px-4 py-2 lg:px-6">
      <div className="flex justify-between text-[12.5px] text-mute"><span>{date(a)}</span>{span ? <button type="button" className="quiet-link text-ink" onClick={() => onSpan(null)}>{date(span[0])} to {date(span[1])}. Show all dates</button> : <span className="hidden sm:inline">Drag to pick a period</span>}<span>{date(b)}</span></div>
      <div ref={ref}>{width > 0 && <svg width={width} height="26" className="block touch-none cursor-ew-resize" aria-hidden
        onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); from.current = back(e.nativeEvent.offsetX) }}
        onPointerMove={(e) => { if (from.current !== null) { const t = back(e.nativeEvent.offsetX); onSpan([Math.min(t, from.current), Math.max(t, from.current)]) } }}
        onPointerUp={(e) => { const t = back(e.nativeEvent.offsetX); if (from.current !== null && Math.abs(x(t) - x(from.current)) < 4) onSpan(null); from.current = null }}>
        <line x1="0" x2={width} y1="2" y2="2" stroke="#4A5D73" />{span && <rect x={x(span[0])} width={Math.max(1, x(span[1]) - x(span[0]))} y="2" height="24" fill="#72B7FF" opacity="0.14" />}
        {times.map((t, i) => <line key={i} x1={x(t)} x2={x(t)} y1="2" y2="20" stroke="#C5D0DC" strokeWidth="1.3" opacity={span && (t < span[0] || t > span[1]) ? 0.25 : 0.75} />)}</svg>}</div>
    </div>
  )
}

function LinkList({ nodes, edges, onNode, onEdge }: { nodes: Entity[]; edges: Relationship[]; onNode: (id: string) => void; onEdge: (id: string) => void }) {
  const by = new Map(nodes.map((n) => [n.id, n]))
  return (
    <div className="h-full overflow-y-auto px-4 lg:px-6"><ul className="divide-y divide-rule">{edges.map((e) => (
      <li key={e.id} className="grid grid-cols-[28px_1fr] items-start gap-3 py-2.5 sm:grid-cols-[28px_1fr_auto]"><span title={STATE[e.state].name}><StateLine state={e.state} className="mt-2.5 text-soft" /></span>
        <p className="min-w-0"><button type="button" className={cn('text-left font-medium hover:text-accent')} onClick={() => onNode(e.source)}>{shortName(by.get(e.source)!)}</button> <span className="text-mute">{LINK[e.type]?.[0] ?? e.type}</span> <button type="button" className="text-left font-medium hover:text-accent" onClick={() => onNode(e.target)}>{shortName(by.get(e.target)!)}</button></p>
        <button type="button" onClick={() => onEdge(e.id)} className="quiet-link col-start-2 w-fit text-[14px] text-mute sm:col-start-3">{STATE[e.state].name}, see basis</button></li>))}</ul></div>
  )
}
