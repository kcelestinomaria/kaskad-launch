import { EntityDetail, LinkDetail, type Entity, type EntityType } from '@kaskad/shared-types'
import { useQuery } from '@tanstack/react-query'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { usePanel } from '@/hooks'
import { get } from '@/lib/api'
import { place } from '@/lib/region'
import { KIND, LINK, STATE, TYPE, confidenceWord, count, date, entityDate, language, shortName } from '@/lib/words'
import { EvidenceItem } from './claims'
import { Etching, Problem } from './feedback'
import { StateLine, TypeGlyph, UiIcon } from './glyphs'
import { AddToInvestigation } from './investigate'
import { Button } from './ui/button'

export const entityQuery = (id: string) => ({ queryKey: ['entity', id], queryFn: () => get(EntityDetail, `/entities/${id}`) })

export function Inspector() {
  const { entity, link, close } = usePanel()
  const id = entity ?? link
  const ref = useRef<HTMLElement>(null)
  useEffect(() => { if (id) ref.current?.focus({ preventScroll: true }) }, [id])
  useEffect(() => {
    if (!id) return
    const f = (e: KeyboardEvent) => { if (e.key === 'Escape' && !document.querySelector('[role=dialog]')) close() }
    addEventListener('keydown', f)
    return () => removeEventListener('keydown', f)
  }, [id, close])
  if (!id) return null
  return (
    <aside ref={ref} tabIndex={-1} aria-label="Details" key={id}
      className="no-print animate-panel fixed inset-x-0 bottom-0 z-30 max-h-[82dvh] overflow-y-auto border-t border-rule bg-surface pb-24 outline-none lg:static lg:z-auto lg:max-h-none lg:w-[430px] lg:shrink-0 lg:border-t-0 lg:border-l lg:pb-10">
      <div className="sticky top-0 z-10 flex justify-end bg-gradient-to-b from-surface from-60% to-transparent px-3 pt-3 pb-3"><Button variant="ghost" size="iconSm" aria-label="Close details" onClick={close}><UiIcon name="close" /></Button></div>
      <div className="-mt-9 px-6">{entity ? <EntityBody id={entity} /> : <LinkBody id={link!} />}</div>
    </aside>
  )
}

const Head = ({ children }: { children: ReactNode }) => <h3 className="mb-3 text-[16px] font-semibold">{children}</h3>

function EntityBody({ id }: { id: string }) {
  const q = useQuery(entityQuery(id))
  const { pathname } = useLocation()
  if (q.isPending) return <Etching lines={9} className="pt-2" />
  if (q.error) return <Problem error={q.error} retry={() => void q.refetch()} className="pt-2" />
  const { entity: e, plain, evidence, neighbours, connections, freshness } = q.data
  const late = Object.values(freshness).some((f) => f !== 'current')
  const countryOf = e.type === 'country' ? place(e.meta.iso) : null
  return (
    <div className="space-y-8">
      <header className="space-y-3">
        <p className="flex items-center gap-2 pr-10 text-[14px] text-mute"><TypeGlyph type={e.type} />{TYPE[e.type].one}{e.firstSeen && ['incident', 'advisory', 'campaign'].includes(e.type) ? `, ${entityDate(e)}` : ''}</p>
        <h2 lang={e.meta.language} className="text-[23px] leading-tight font-semibold break-words">{e.type === 'vulnerability' ? shortName(e) : e.name}</h2>
        {e.synthetic && <p className="border-y border-warn/50 py-2 text-[14px] text-warn">Invented for practice. This does not exist.</p>}
        {plain.summary && <p lang={e.meta.text_language ?? e.meta.language} className="text-[16px] leading-relaxed text-soft">{plain.summary}</p>}
        {e.meta.text_language && e.meta.text_language !== 'en' && <p className="text-[13px] text-mute">Summary in {language(e.meta.text_language)}, as written by the source.{e.meta.headline_from_address ? ' The headline is taken from the article’s address.' : ''}</p>}
        {plain.why && <p className="text-[16px] leading-relaxed">{e.meta.exploited && <span className="mr-2 inline-block size-2.5 translate-y-px rotate-45 bg-crit" aria-hidden />}{plain.why}</p>}
        {e.type === 'incident' && <PlaceNote e={e} />}
      </header>
      <div className="flex flex-wrap gap-2">
        {!pathname.startsWith('/intelligence') && <Button variant="solid" asChild><Link to={`/intelligence?focus=${e.id}`}><UiIcon name="graph" />See connections</Link></Button>}
        {countryOf && pathname !== '/' && <Button asChild><Link to={`/?country=${countryOf.iso}`}>Show on the map</Link></Button>}
        <AddToInvestigation ids={[e.id]} suggestion={shortName(e)} />
      </div>
      <Technical e={e} />
      <Connections e={e} nodes={neighbours.nodes} edges={neighbours.edges} totals={connections} />
      <section>
        <Head>Evidence</Head>
        {evidence.length ? <EvidenceList items={evidence} /> : <p className="text-mute">{e.synthetic ? 'Invented records have no sources.' : 'KASKAD knows this only as a name in other records.'}</p>}
        {late && <p className="mt-4 text-[13px] text-warn">Some of these sources have not been refreshed on time. <Link to="/sources" className="quiet-link">See their status</Link></p>}
      </section>
    </div>
  )
}

function PlaceNote({ e }: { e: Entity }) {
  const names = ((e.meta.countries ?? []) as string[]).map((i) => place(i)?.name ?? i)
  const origin = e.meta.suspected_origin as { countries: string[]; basis: string } | undefined
  const kinds = ((e.meta.kinds ?? []) as string[]).map((k) => KIND[k] ?? k)
  return (
    <dl className="grid grid-cols-[7rem_1fr] gap-x-3 gap-y-2 pt-1 text-[14px]">
      <dt className="text-mute">What</dt><dd>{kinds.join(', ') || 'Not stated'}</dd>
      <dt className="text-mute">Where</dt>
      <dd>{names.length ? <>{names.slice(0, 6).join(', ')}{names.length > 6 && ` and ${names.length - 6} more`}<span className="block text-[13px] text-mute">{e.meta.place_meaning === 'named_in_report' ? 'Named in the report. KASKAD inferred the place from the text.' : 'Home of the affected organisation, not proof that national systems were hit.'}</span></> : 'Unknown location'}</dd>
      {origin && <><dt className="text-mute">Suspected origin</dt><dd>{origin.countries.map((i) => place(i)?.name ?? i).join(', ')}<span className="block text-[13px] text-mute">A published claim. Basis: {origin.basis.toLowerCase()}.</span></dd></>}
    </dl>
  )
}

function EvidenceList({ items }: { items: EntityDetail['evidence'] }) {
  const [all, setAll] = useState(false)
  return <><ul className="space-y-4">{(all ? items : items.slice(0, 5)).map((v) => <EvidenceItem key={v.id} e={v} />)}</ul>{items.length > 5 && !all && <button type="button" className="quiet-link mt-4 text-[14px]" onClick={() => setAll(true)}>Show all {items.length} sources</button>}</>
}

const FIRST: EntityType[] = ['incident', 'vulnerability', 'software', 'threat_actor', 'campaign', 'advisory', 'organisation', 'malware', 'country', 'sector', 'infrastructure', 'technology', 'technique']

function Connections({ e, nodes, edges, totals }: { e: Entity; nodes: Entity[]; edges: EntityDetail['neighbours']['edges']; totals: Record<string, number> }) {
  const { openEntity } = usePanel()
  const types = FIRST.filter((t) => totals[t])
  if (!types.length) return <section><Head>Connections</Head><p className="text-mute">No link to anything else is recorded.</p></section>
  return (
    <section>
      <Head>Connections</Head>
      <div className="divide-y divide-rule border-y border-rule">
        {types.map((t) => {
          const rows = nodes.filter((n) => n.type === t && n.id !== e.id)
          return (
            <details key={t} className="group" open={types.length <= 2}>
              <summary className="flex list-none items-center gap-3 py-2.5 hover:text-accent [&::-webkit-details-marker]:hidden"><TypeGlyph type={t} className="text-mute" /><span className="flex-1">{TYPE[t].many}</span><span className="text-mute tabular-nums">{count(totals[t])}</span><UiIcon name="down" className="size-4 text-mute transition-transform group-open:rotate-180" /></summary>
              <ul className="pb-3 pl-8">
                {rows.slice(0, 12).map((n) => {
                  const r = edges.find((x) => (x.source === e.id && x.target === n.id) || (x.target === e.id && x.source === n.id))
                  return <li key={n.id}><button type="button" onClick={() => openEntity(n.id)} className="flex w-full items-baseline gap-3 py-1 text-left text-[14px] hover:text-accent">{r && <span title={STATE[r.state].name} className="translate-y-[-3px]"><StateLine state={r.state} className="text-mute" /></span>}<span className="min-w-0 break-words"><span className="text-mute">{r ? LINK[r.type]?.[r.source === e.id ? 0 : 1] : ''} </span>{n.type === 'vulnerability' ? n.name.replace(/ Vulnerability$/, '') : shortName(n)}</span></button></li>
                })}
                {totals[t] > Math.min(rows.length, 12) && <li className="pt-1 text-[13px]"><Link className="quiet-link text-mute" to={`/intelligence?focus=${e.id}&type=${t}`}>{count(totals[t] - Math.min(rows.length, 12))} more in the graph</Link></li>}
              </ul>
            </details>
          )
        })}
      </div>
    </section>
  )
}

function Technical({ e }: { e: Entity }) {
  const m = e.meta, rows: [string, ReactNode, string?][] = []
  const mono = (v: ReactNode) => <span className="font-mono text-[13px] break-all">{v}</span>
  if (m.cve) rows.push(['CVE', mono(m.cve), 'The flaw’s worldwide reference number.'])
  if (m.cvss) rows.push(['Severity (CVSS)', `${m.cvss.score} of 10${m.cvss.severity ? `, ${m.cvss.severity}` : ''}`, 'How bad it could be if used. Not how likely that is.'])
  if (m.epss) rows.push(['Likelihood (EPSS)', `${(m.epss.score * 100).toFixed(m.epss.score < 0.1 ? 1 : 0)}% within 30 days`, 'Estimated chance of use somewhere on the internet. Not the chance that you are attacked.'])
  if (m.kev_added) rows.push(['Confirmed in use', date(m.kev_added), 'When CISA listed it as exploited.'])
  if (m.ransomware) rows.push(['Ransomware', 'Known use in ransomware attacks'])
  if (m.cwes?.length) rows.push(['Weakness', mono(m.cwes.join(', ')), 'The class of programming error.'])
  if (m.affected_versions?.length) rows.push(['Affected versions', m.affected_versions.join('; ')])
  if (m.action) rows.push(['Official instruction', m.action])
  if (m.cvss?.vector) rows.push(['Vector', mono(m.cvss.vector)])
  if (m.attack_id) rows.push(['ATT&CK', mono(m.attack_id)])
  if (m.tactics?.length) rows.push(['Stage of attack', m.tactics.join(', ').replaceAll('-', ' ')])
  if (m.platforms?.length) rows.push(['Platforms', m.platforms.join(', ')])
  if (m.intensity != null && e.type === 'incident') rows.push(['Intensity', `${m.intensity}`, 'EuRepoC’s impact score. Higher means more severe.'])
  if (e.aliases.filter((a) => a !== m.cve && a !== m.attack_id).length) rows.push(['Also known as', e.aliases.filter((a) => a !== m.cve && a !== m.attack_id).join(', ')])
  if (e.type === 'vulnerability' && e.description) rows.push(['Original description', e.description])
  if (!rows.length) return null
  return (
    <details className="group border-y border-rule">
      <summary className="flex list-none items-center justify-between py-3 font-medium hover:text-accent [&::-webkit-details-marker]:hidden">Technical detail<UiIcon name="down" className="size-4 text-mute transition-transform group-open:rotate-180" /></summary>
      <dl className="space-y-4 pb-5">{rows.map(([k, v, help]) => <div key={k}><dt className="text-[13px] text-mute">{k}</dt><dd className="break-words">{v}</dd>{help && <dd className="text-[13px] text-mute">{help}</dd>}</div>)}</dl>
    </details>
  )
}

function LinkBody({ id }: { id: string }) {
  const q = useQuery({ queryKey: ['link', id], queryFn: () => get(LinkDetail, `/relationships/${id}`) })
  const { openEntity } = usePanel()
  if (q.isPending) return <Etching lines={6} className="pt-2" />
  if (q.error) return <Problem error={q.error} retry={() => void q.refetch()} className="pt-2" />
  const { relationship: r, source, target, evidence } = q.data
  const name = (e: Entity) => <button type="button" onClick={() => openEntity(e.id)} className="quiet-link text-left font-semibold">{shortName(e)}</button>
  return (
    <div className="space-y-8">
      <header className="space-y-4"><p className="pr-10 text-[14px] text-mute">Connection</p>
        <p className="text-[21px] leading-snug">{name(source)} <span className="text-mute">{LINK[r.type]?.[0] ?? r.type}</span> {name(target)}</p></header>
      <section className="flex gap-4 border-y border-rule py-4"><StateLine state={r.state} className="mt-2.5" /><div><p className="font-medium">{STATE[r.state].name}</p><p className="text-soft">{STATE[r.state].meaning}</p></div></section>
      {r.rationale && <section><Head>Basis</Head><p className="leading-relaxed text-soft">{r.rationale}</p></section>}
      <section><Head>Confidence</Head><p>{r.state === 'hypothetical' ? 'Not applicable to an invented link.' : `${confidenceWord(r.confidence)} (${Math.round(r.confidence * 100)} of 100), set by the kind of source behind it.`}</p>{r.firstSeen && <p className="mt-1 text-mute">On record since {date(r.firstSeen)}</p>}</section>
      <section><Head>Evidence</Head>{evidence ? <ul><EvidenceItem e={evidence} /></ul> : <p className="text-mute">{r.sourceName}: {r.sourceReference || 'no document attached'}</p>}</section>
    </div>
  )
}
