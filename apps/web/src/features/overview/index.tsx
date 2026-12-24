import { Briefing, Country, Timeline as TimelineData, World, type Development, type Entity } from '@kaskad/shared-types'
import { useQuery } from '@tanstack/react-query'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { z } from 'zod'
import { Etching, Problem } from '@/components/feedback'
import { StateLine, Tally, UiIcon } from '@/components/glyphs'
import { SUGGESTIONS } from '@/components/search'
import { Button } from '@/components/ui/button'
import { Choice, Select } from '@/components/ui/field'
import { useDesktop, usePanel, useRegion, useTitle } from '@/hooks'
import { cn } from '@/lib/cn'
import { get, query } from '@/lib/api'
import { inPlace, place } from '@/lib/region'
import { KIND, LOCALE, ago, count, date, entityDate, plural } from '@/lib/words'
import { Globe } from './globe'
import { Timeline, type Range } from './timeline'

const Sector = z.object({ name: z.string(), id: z.string().nullable().optional(), total: z.number(), press: z.number() })
type Filter = 'all' | Development['kind']

// On a phone the order is headline, map, then the lists. On a wide screen the lists sit beside the map.
const BRIEF = 'lg:space-y-8 lg:px-8 lg:py-8 max-lg:contents max-lg:[&>*]:order-3 max-lg:[&>*]:mx-5 max-lg:[&>*]:my-4 max-lg:[&>*]:shrink-0 max-lg:[&>header]:order-1 max-lg:[&>header]:my-6'

export default function Overview() {
  const [params, set] = useSearchParams()
  const [region] = useRegion()
  const desktop = useDesktop()
  const [flat, setFlat] = useState(false)
  const [table, setTable] = useState(false)
  const country = params.get('country'), sector = params.get('sector'), kind = params.get('kind')
  const range: Range = { since: params.get('since'), until: params.get('until') }
  useTitle(place(country)?.name ?? '')
  const patch = useCallback((v: Record<string, string | null>) => set((p) => { for (const [k, x] of Object.entries(v)) if (x) p.set(k, x); else p.delete(k); return p }), [set])
  const pick = useCallback((iso: string | null) => patch({ country: iso, entity: null, link: null }), [patch])
  const world = useQuery({ queryKey: ['world', sector, kind, range.since, range.until], placeholderData: (p) => p,
    queryFn: () => get(World, `/world${query({ sector, kind, since: range.since && `${range.since}-01T00:00:00Z`, until: range.until && `${range.until}-01T00:00:00Z` })}`) })
  const time = useQuery({ queryKey: ['timeline', country, sector, kind], queryFn: () => get(TimelineData, `/timeline${query({ country, sector, kind })}`), placeholderData: (p) => p })
  const sectors = useQuery({ queryKey: ['sectors'], queryFn: () => get(z.array(Sector), '/sectors') })
  const filtered = !!(sector || kind || range.since || range.until)

  const page = useRef<HTMLDivElement>(null)
  useEffect(() => { if (!desktop) page.current?.scrollTo({ top: 0 }) }, [country]) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div ref={page} className="flex h-full flex-col overflow-y-auto pb-20 lg:grid lg:grid-rows-[minmax(0,1fr)] lg:grid-cols-[minmax(380px,34%)_1fr] lg:overflow-hidden lg:pb-0 2xl:grid-cols-[480px_1fr]">
      <section aria-label="Briefing" className="relative z-10 max-lg:contents lg:h-full lg:min-h-0 lg:overflow-y-auto">{country ? <CountryBrief iso={country} onBack={() => pick(null)} /> : <WorldBrief region={region} onCountry={pick} />}</section>
      <section aria-label="Map" className="order-2 flex shrink-0 flex-col border-t border-rule max-lg:border-b lg:order-none lg:h-full lg:min-h-0 lg:border-t-0 lg:border-l">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 pt-3 lg:px-6 lg:pt-4">
          <Select aria-label="Sector" value={sector ?? ''} onChange={(e) => patch({ sector: e.target.value })} wrap="w-44"><option value="">Every sector</option>{sectors.data?.map((s) => <option key={s.name} value={s.name}>{s.name} ({count(s.total)})</option>)}</Select>
          <Select aria-label="Kind of incident" value={kind ?? ''} onChange={(e) => patch({ kind: e.target.value })} wrap="w-40"><option value="">Every kind</option>{Object.entries(KIND).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select>
          {filtered && <Button variant="ghost" size="sm" onClick={() => patch({ sector: null, kind: null, since: null, until: null })}>Clear filters</Button>}
          <div className="ml-auto flex gap-1">
            <Button variant="ghost" size="sm" aria-pressed={table} onClick={() => setTable(!table)}>{table ? 'Show map' : 'Show as list'}</Button>
            {!table && desktop && <Button variant="ghost" size="sm" onClick={() => setFlat(!flat)}>{flat ? 'Globe' : 'Flat map'}</Button>}
          </div>
        </div>
        <div className="relative h-[92vw] max-h-[560px] lg:h-auto lg:max-h-none lg:min-h-0 lg:flex-1">
          {table ? <CountryTable world={world.data} onSelect={(i) => { pick(i); setTable(false) }} /> : <Globe world={world.data} selected={country} home={region} flat={flat && desktop} onSelect={pick} />}
          {world.error && <div className="absolute inset-x-0 top-6 mx-auto w-fit border border-rule bg-surface p-5"><Problem error={world.error} retry={() => void world.refetch()} /></div>}
        </div>
        <div className="border-t border-rule px-4 pt-3 pb-3 lg:px-6">
          <div className="mb-2 flex flex-wrap items-baseline gap-x-5 gap-y-1 text-[13px] text-mute">
            <p className="text-ink">{world.data ? <>{plural(world.data.total, 'incident')} {range.since || range.until ? `from ${span(range)}` : 'since 2000'}{country ? ' worldwide' : ''}</> : 'Counting incidents'}</p>
            <span className="flex items-center gap-1.5"><i className="h-3 w-[2px] bg-crit" />Flaws confirmed in use</span>
            <span className="flex items-center gap-1.5"><i className="h-3 w-[2px] bg-soft" />Incidents on record</span>
            <span className="flex items-center gap-1.5"><StateLine state="reported" vertical className="h-3 w-[5px]" />Recent press</span>
            <span className="ml-auto hidden 2xl:inline">Tall bars are compressed. Point at one for its count.</span>
          </div>
          {time.data ? <Timeline data={time.data} range={range} onRange={(r) => patch({ since: r.since, until: r.until })} /> : time.error ? <Problem error={time.error} retry={() => void time.refetch()} /> : <div className="etching h-[118px]" />}
        </div>
      </section>
    </div>
  )
}

function span(r: Range) {
  const f = (m: string, back = 0) => { const d = new Date(`${m}-01T00:00:00Z`); d.setUTCMonth(d.getUTCMonth() - back); return new Intl.DateTimeFormat(LOCALE, { month: 'short', year: 'numeric', timeZone: 'UTC' }).format(d) }
  return `${r.since ? f(r.since) : '2000'} to ${r.until ? f(r.until, 1) : 'now'}`
}

function WorldBrief({ region, onCountry }: { region: string | null; onCountry: (iso: string) => void }) {
  const q = useQuery({ queryKey: ['briefing', region], queryFn: () => get(Briefing, `/briefing${query({ country: region })}`), refetchInterval: 60 * 60_000 })
  const { openEntity } = usePanel()
  const [filter, setFilter] = useState<Filter>('all')
  const [all, setAll] = useState(false)
  if (q.isPending) return <div className="p-6 lg:p-8"><Etching lines={10} /></div>
  if (q.error) return <Problem error={q.error} retry={() => void q.refetch()} className="p-6 lg:p-8" />
  const b = q.data, here = place(region)
  const mixed = [...b.developments.filter((d) => d.kind === 'warning').slice(0, 3), ...interleave(b.developments.filter((d) => d.kind === 'incident'), b.developments.filter((d) => d.kind === 'exploited'))]
  const list = filter === 'all' ? mixed : b.developments.filter((d) => d.kind === filter)
  return (
    <div className={BRIEF}>
      <header>
        <p className="mb-4 text-[14px] text-mute">{new Intl.DateTimeFormat(LOCALE, { weekday: 'long', day: 'numeric', month: 'long' }).format(new Date())}. <Link to="/sources" className="quiet-link">{b.live ? `Updated ${ago(b.asOf)}` : 'Stored copy, waiting for the first live update'}</Link></p>
        <h1 className="text-lead font-medium">{b.lead.map((s, i) => s.state ? <Link key={i} to="/exposure" className={cn('state-line underline-offset-[0.16em] hover:decoration-accent', `state-${s.state}`)}>{s.text}</Link> : <span key={i}>{s.text}</span>)}</h1>
        <ul className="mt-5 flex flex-col items-start gap-1.5 text-[15px]">{SUGGESTIONS.slice(1, 4).map((s) => (here && s.includes('Europe') ? `What is happening in ${inPlace(here)}?` : s)).map((s) => <li key={s}><Link className="quiet-link text-soft" to={`/ask${query({ q: s })}`}>{s}</Link></li>)}</ul>
      </header>
      {here && b.near && (
        <section className="border-y border-rule py-5">
          <h2 className="mb-2 text-[17px] font-semibold">Near you: {here.name}</h2>
          <p className="leading-relaxed text-soft">{b.near.recent.length ? `${plural(b.near.recent.length, 'press report')} from the past 30 days ${b.near.recent.length === 1 ? 'names' : 'name'} ${inPlace(here)}.` : `No press report from the past 30 days names ${inPlace(here)}.`}{b.near.recorded > 0 && ` ${plural(b.near.recorded, 'older incident')} on record.`}</p>
          <button type="button" onClick={() => onCountry(here.iso)} className="quiet-link mt-2 text-[15px]">See what is known</button>
        </section>
      )}
      <section>
        <h2 className="mb-3 text-[17px] font-semibold">Latest</h2>
        <Choice label="Show" value={filter} onChange={(v) => { setFilter(v); setAll(false) }} className="gap-4 overflow-x-auto" options={[{ value: 'all', label: 'All' }, { value: 'incident', label: 'Incidents' }, { value: 'exploited', label: 'Flaws in use' }, { value: 'warning', label: 'Shared warnings' }]} />
        <ul className="divide-y divide-rule">{list.slice(0, all ? undefined : 9).map((d) => (
          <li key={d.entity.id + d.kind}><DevRow d={d} onOpen={() => openEntity(d.entity.id)} /></li>))}</ul>
        {!list.length && <p className="py-6 text-mute">Nothing in the past two weeks.</p>}
        {list.length > 9 && !all && <Button className="mt-4 w-full" onClick={() => setAll(true)}>Show {list.length - 9} more</Button>}
      </section>
    </div>
  )
}

function interleave<T>(a: T[], b: T[]): T[] { return a.flatMap((x, i) => (i % 2 && b[(i - 1) / 2] ? [x, b[(i - 1) / 2]] : [x])).concat(b.slice(Math.floor(a.length / 2))) }

function DevRow({ d, onOpen }: { d: Development; onOpen: () => void }) {
  const places = ((d.entity.meta.countries ?? []) as string[]).map((i) => place(i)?.name).filter(Boolean).slice(0, 2).join(', ')
  const body = (
    <><Tally n={d.sources} state={d.state} className={cn('mt-1', d.kind === 'exploited' || (d.kind === 'warning' && d.entity.meta.exploited) ? 'text-crit' : 'text-soft')} />
      <span className="min-w-0"><span lang={d.kind === 'incident' ? d.entity.meta.language : undefined} className="block leading-snug font-medium group-hover:text-accent">{d.headline}</span><span className="mt-0.5 block text-[13.5px] text-mute">{[places, d.note.replace(/\.$/, ''), date(d.at, 'short')].filter(Boolean).join('. ')}</span></span></>
  )
  const cls = 'group flex w-full gap-4 py-3.5 text-left'
  return d.maker ? <Link to={`/exposure${query({ q: d.maker })}`} className={cls}>{body}</Link> : <button type="button" onClick={onOpen} className={cls}>{body}</button>
}

function CountryBrief({ iso, onBack }: { iso: string; onBack: () => void }) {
  const q = useQuery({ queryKey: ['country', iso], queryFn: () => get(Country, `/countries/${iso}`) })
  const { openEntity } = usePanel()
  const name = place(iso)?.name ?? iso
  const c = q.data
  const max = Math.max(1, ...(c?.sectors.map((s) => s[1]) ?? []))
  return (
    <div className={BRIEF}>
      <header>
        <button type="button" onClick={onBack} className="mb-4 flex items-center gap-2 text-[14px] text-mute hover:text-ink"><UiIcon name="back" className="size-4" />The whole world</button>
        <h1 className="text-[2.6rem] leading-none font-semibold tracking-tight">{name}</h1>
        {c && <p className="mt-4 text-[17px] leading-relaxed text-soft">{c.recorded ? `${plural(c.recorded, 'incident')} on record between ${c.from ? new Date(c.from).getUTCFullYear() : 'an unknown date'} and April 2024. ` : 'The research record holds no incident here. '}{c.recent.length ? `${plural(c.recent.length, 'press report')} in the past 30 days.` : 'No press report in the past 30 days.'}</p>}
        {c?.entity && <div className="mt-5 flex flex-wrap gap-2"><Button asChild><Link to={`/intelligence?focus=${c.entity.id}`}><UiIcon name="graph" />See connections</Link></Button></div>}
      </header>
      {q.isPending && <Etching lines={8} />}
      {q.error && <Problem error={q.error} retry={() => void q.refetch()} />}
      {c && <>
        <Rows title="In the press now" items={c.recent} onOpen={openEntity} state="inferred" note="KASKAD read the country from the text of each report." />
        {c.sectors.length > 0 && <section><h2 className="mb-3 text-[17px] font-semibold">Who was affected</h2><ul className="space-y-2">{c.sectors.map(([k, n]) => (
          <li key={k} className="grid grid-cols-[8.5rem_1fr_2.5rem] items-center gap-3 text-[14.5px]"><Link to={`/?country=${iso}&sector=${encodeURIComponent(k)}`} className="hover:text-accent">{k}</Link><span className="h-[3px] rounded-r-full bg-soft" style={{ width: `${(n / max) * 100}%` }} /><span className="text-right tabular-nums">{n}</span></li>))}</ul></section>}
        <Rows title={c.agency && c.warnings[0]?.meta.publisher_country === iso ? `Warnings from ${c.agency}` : `Warnings from ${c.agency ?? 'national agencies'}`} items={c.warnings} onOpen={openEntity} state="observed" note={c.agency === 'CERT-EU' ? `KASKAD has no feed from ${name}’s own agency yet, so this shows the EU’s.` : undefined} />
        {!c.warnings.length && <p className="text-[14px] text-mute">KASKAD does not read an agency feed from {name} yet. <Link to="/sources" className="quiet-link">See which it reads</Link></p>}
        <Rows title="Last on record" items={c.past} onOpen={openEntity} state="reported" note="From the European Repository of Cyber Incidents. Its open edition ends in April 2024." />
        <p className="border-t border-rule pt-4 text-[14px] text-mute">An incident here means an affected organisation is based in {place(iso) ? inPlace(place(iso)!) : name}. It does not mean the country’s infrastructure was compromised.</p>
      </>}
    </div>
  )
}

function Rows({ title, items, onOpen, state, note }: { title: string; items: Entity[]; onOpen: (id: string) => void; state: 'observed' | 'reported' | 'inferred'; note?: string }) {
  if (!items.length) return null
  return (
    <section><h2 className="text-[17px] font-semibold">{title}</h2>{note && <p className="mt-0.5 text-[13.5px] text-mute">{note}</p>}
      <ul className="mt-2 divide-y divide-rule">{items.map((e) => <li key={e.id}><button type="button" onClick={() => onOpen(e.id)} className="group flex w-full gap-4 py-3 text-left"><StateLine state={state} className="mt-2.5 text-soft" /><span className="min-w-0"><span lang={e.meta.language} className="block leading-snug group-hover:text-accent">{e.name}</span><span className="text-[13.5px] text-mute">{entityDate(e)}</span></span></button></li>)}</ul></section>
  )
}

function CountryTable({ world, onSelect }: { world?: World; onSelect: (iso: string) => void }) {
  if (!world) return <Etching lines={8} className="p-6" />
  const rows = [...world.countries].sort((a, b) => b.recorded + b.press - a.recorded - a.press)
  return (
    <div className="absolute inset-0 overflow-y-auto px-4 py-4 lg:px-6"><table className="w-full max-w-2xl text-left"><thead className="text-[13px] text-mute"><tr><th className="py-2 font-normal">Country</th><th className="py-2 text-right font-normal">On record</th><th className="py-2 text-right font-normal">Recent press</th></tr></thead>
      <tbody>{rows.map((r) => <tr key={r.iso} className="border-t border-rule"><td><button type="button" className="py-2 hover:text-accent" onClick={() => onSelect(r.iso)}>{place(r.iso)?.name ?? r.iso}</button></td><td className="text-right tabular-nums">{count(r.recorded)}</td><td className="text-right tabular-nums">{count(r.press)}</td></tr>)}</tbody></table>
      <p className="mt-4 text-[14px] text-mute">{plural(world.withoutCountry, 'incident names', 'incidents name')} no country.</p></div>
  )
}
