import { Entity } from '@kaskad/shared-types'
import { useQuery } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { z } from 'zod'
import { Etching, Problem } from '@/components/feedback'
import { StateLine, UiIcon } from '@/components/glyphs'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/field'
import { entityQuery } from '@/components/inspector'
import { ProLink } from '@/features/pro/features'
import { useDebounced, useDesktop, usePanel, useTitle } from '@/hooks'
import { get, query } from '@/lib/api'
import { cn } from '@/lib/cn'
import { date, plural, shortName } from '@/lib/words'

const Suppliers = z.array(z.object({ entity: Entity, products: z.number(), flaws: z.number() }))
const Products = z.array(z.object({ entity: Entity, flaws: z.number(), reliesOn: z.number(), reliedOnBy: z.number() }))

/** Maker, then product, then what is known about it: three columns that open from left to right. */
export default function Infrastructure() {
  useTitle('Infrastructure')
  const [params, set] = useSearchParams()
  const desktop = useDesktop()
  const [q, setQ] = useState('')
  const term = useDebounced(q)
  const makers = useQuery({ queryKey: ['suppliers', term], queryFn: () => get(Suppliers, `/suppliers${query({ q: term, limit: 100 })}`), placeholderData: (p) => p })
  // On a wide screen the first maker opens by itself, so the page never starts empty.
  const maker = params.get('maker') ?? (desktop ? makers.data?.[0]?.entity.id : undefined) ?? null
  const products = useQuery({ queryKey: ['products', maker], enabled: !!maker, queryFn: () => get(Products, `/suppliers/${maker}/products`) })
  const product = params.get('product') ?? (desktop ? products.data?.[0]?.entity.id : undefined) ?? null
  const chosen = makers.data?.find((m) => m.entity.id === maker)
  const go = (v: { maker?: string | null; product?: string | null }) => set((p) => { for (const [k, x] of Object.entries(v)) if (x) p.set(k, x); else p.delete(k); return p })
  const most = Math.max(1, ...(makers.data?.map((m) => m.flaws) ?? []))
  const step = product ? 2 : maker ? 1 : 0
  return (
    <div className="flex h-full flex-col pb-14 lg:pb-0">
      <header className="border-b border-rule px-5 py-6 lg:px-10"><h1 className="text-lead font-semibold">Who makes it, and what it relies on</h1><p className="mt-1.5 max-w-2xl text-soft">Software makers named in official records, their products and the documented dependencies between them.</p><div className="mt-3"><ProLink to="inventory">Check your whole software list at once</ProLink></div></header>
      <div className="grid min-h-0 flex-1 lg:grid-cols-[minmax(260px,1fr)_minmax(260px,1fr)_minmax(320px,1.4fr)]">
        {(desktop || step === 0) && <Column>
          <div className="sticky top-0 z-10 bg-ground p-4"><Input type="search" aria-label="Find a maker" placeholder="Find a maker" value={q} onChange={(e) => setQ(e.target.value)} /></div>
          {makers.isPending ? <Etching className="px-5" /> : makers.error ? <Problem error={makers.error} retry={() => void makers.refetch()} className="px-5" /> : !makers.data.length ? <p className="px-5 text-mute">No maker matches “{term}”.</p> :
            makers.data.map((m) => <Row key={m.entity.id} on={m.entity.id === maker} onClick={() => go({ maker: m.entity.id, product: null })} title={m.entity.name} note={`${plural(m.products, 'product')}, ${plural(m.flaws, 'known flaw')}`} mark={m.flaws / most} />)}
        </Column>}
        {(desktop || step === 1) && <Column>
          {!desktop && <Back onClick={() => go({ maker: null })}>All makers</Back>}
          {!maker ? <p className="p-6 text-mute">Choose a maker to see its products.</p> : products.isPending ? <Etching className="p-5" /> : products.error ? <Problem error={products.error} retry={() => void products.refetch()} className="p-5" /> :
            <>{chosen && <p className="px-5 pt-5 pb-3 text-[17px] font-semibold">{chosen.entity.name}</p>}{products.data.map((p) => <Row key={p.entity.id} on={p.entity.id === product} onClick={() => go({ product: p.entity.id })} title={p.entity.name} note={[p.flaws ? plural(p.flaws, 'known flaw') : null, p.reliedOnBy ? `inside ${plural(p.reliedOnBy, 'other product')}` : null, p.reliesOn ? 'has a documented dependency' : null].filter(Boolean).join(', ') || 'No flaw on record'} />)}</>}
        </Column>}
        {(desktop || step === 2) && <Column last>{!desktop && <Back onClick={() => go({ product: null })}>Products</Back>}{product ? <Product id={product} go={(id) => go({ product: id })} /> : <p className="p-6 text-mute">{maker ? 'Choose a product to see its flaws and what relies on it.' : ''}</p>}</Column>}
      </div>
    </div>
  )
}
const Column = ({ children, last }: { children: ReactNode; last?: boolean }) => <div className={cn('min-h-0 overflow-y-auto pb-6', !last && 'lg:border-r lg:border-rule')}>{children}</div>
const Back = ({ children, onClick }: { children: ReactNode; onClick: () => void }) => <button type="button" onClick={onClick} className="flex h-12 items-center gap-2 px-5 text-mute"><UiIcon name="back" className="size-4" />{children}</button>
const Row = ({ title, note, on, onClick, mark }: { title: string; note: string; on: boolean; onClick: () => void; mark?: number }) => (
  <button type="button" aria-pressed={on} onClick={onClick} className={cn('relative block w-full px-5 py-2.5 text-left transition-colors hover:bg-surface', on && 'bg-raised hover:bg-raised')}><span className="block leading-snug font-medium break-words">{title}</span><span className="text-[13.5px] text-mute">{note}</span>{mark !== undefined && <span className="mt-1.5 block h-[2px] bg-soft/70" style={{ width: `${Math.max(1, mark * 100)}%` }} />}</button>
)

function Product({ id, go }: { id: string; go: (id: string) => void }) {
  const q = useQuery(entityQuery(id))
  const { openEntity } = usePanel()
  if (q.isPending) return <Etching className="p-6" />
  if (q.error) return <Problem error={q.error} retry={() => void q.refetch()} className="p-6" />
  const { entity: e, neighbours: g, connections } = q.data, by = new Map(g.nodes.map((n) => [n.id, n]))
  const pick = (f: (r: (typeof g.edges)[number]) => string | false) => g.edges.flatMap((r) => { const o = f(r); const n = o && by.get(o); return n ? [{ r, n }] : [] })
  const flaws = pick((r) => r.type === 'affects' && r.target === id && r.source).filter((x) => x.n.type === 'vulnerability').sort((a, b) => (b.n.firstSeen ?? '').localeCompare(a.n.firstSeen ?? ''))
  const relies = pick((r) => r.type === 'depends_on' && r.source === id && r.target), used = pick((r) => r.type === 'depends_on' && r.target === id && r.source)
  return (
    <div className="animate-rise space-y-8 p-6" key={id}>
      <header><h2 className="text-[23px] leading-tight font-semibold">{e.name}</h2><div className="mt-4 flex flex-wrap gap-2"><Button size="sm" onClick={() => openEntity(id)}>Details and evidence</Button><Button size="sm" asChild><Link to={`/intelligence?focus=${id}`}>See connections</Link></Button>{used.length > 0 && <Button size="sm" variant="solid" asChild><Link to={`/scenarios?start=${id}`}>What if it failed?</Link></Button>}</div></header>
      {relies.length > 0 && <section><h3 className="mb-2 font-semibold">Relies on</h3><ul>{relies.map(({ r, n }) => <li key={r.id} className="flex gap-3 py-1.5"><StateLine state={r.state} className="mt-2.5 text-soft" /><span><button type="button" className="quiet-link" onClick={() => go(n.id)}>{n.name}</button><span className="block text-[13.5px] text-mute">{r.rationale}</span></span></li>)}</ul></section>}
      {used.length > 0 && <section><h3 className="mb-2 font-semibold">Found inside</h3><ul className="space-y-1">{used.slice(0, 8).map(({ r, n }) => <li key={r.id} className="flex gap-3"><StateLine state={r.state} className="mt-2.5 text-soft" /><button type="button" className="text-left hover:text-accent" onClick={() => go(n.id)}>{n.name}</button></li>)}</ul>{(connections.software ?? 0) > 8 && <Link to={`/scenarios?start=${id}`} className="quiet-link mt-2 inline-block text-[14px]">See all {(connections.software ?? 0).toLocaleString('en')} in a scenario</Link>}</section>}
      <section><h3 className="mb-2 font-semibold">Known flaws</h3>{flaws.length ? <ul className="divide-y divide-rule border-y border-rule">{flaws.map(({ n }) => <li key={n.id}><button type="button" onClick={() => openEntity(n.id)} className="group block w-full py-2.5 text-left"><span className="block leading-snug group-hover:text-accent">{n.name.replace(/ Vulnerability$/, '')}</span><span className="text-[13.5px] text-mute">{n.meta.exploited ? <span className="text-crit">Used in attacks</span> : 'Not known to be used'}, {date(n.firstSeen)}</span></button></li>)}</ul> : <p className="text-mute">None on record for {shortName(e)}.</p>}{(connections.vulnerability ?? 0) > flaws.length && <Link to={`/exposure${query({ q: e.name })}`} className="quiet-link mt-3 inline-block text-[14px]">See all {connections.vulnerability}</Link>}</section>
    </div>
  )
}
