import { Analysis, Entity, Investigation, Report, type State } from '@kaskad/shared-types'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { z } from 'zod'
import { AnalysisView } from '@/components/claims'
import { Etching, Problem } from '@/components/feedback'
import { StateLine, TypeGlyph, UiIcon } from '@/components/glyphs'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Choice, Input, Select, Textarea } from '@/components/ui/field'
import { GraphCanvas } from '@/features/intelligence/canvas'
import { arrange } from '@/features/intelligence/layout'
import { useDebounced, usePanel, useTitle } from '@/hooks'
import { get, query, request, send } from '@/lib/api'
import { STATE, STATES, TYPE, shortName } from '@/lib/words'

type Tab = 'analysis' | 'findings' | 'notes'
type FindingRow = { id: string; statement: string; state: State; evidenceIds: string[] }

export default function InvestigationPage() {
  const { id = '' } = useParams()
  const qc = useQueryClient(), nav = useNavigate(), { entity, link, openEntity, openLink } = usePanel()
  const q = useQuery({ queryKey: ['investigations', id], queryFn: () => get(Investigation, `/investigations/${id}`) })
  const [tab, setTab] = useState<Tab>('analysis'), [removing, setRemoving] = useState(false)
  const inv = q.data
  useTitle(inv?.title ?? 'Investigation')
  const stamp = `${inv?.order.join()}|${Array.isArray(inv?.findings) ? inv.findings.map((f) => f.id).join() : ''}|${inv?.question}|${inv?.title}`
  const analysis = useQuery({ queryKey: ['analysis', id, stamp], enabled: !!inv, queryFn: () => get(Analysis, `/investigations/${id}/analysis`), placeholderData: (p) => p })
  const refresh = () => qc.invalidateQueries({ queryKey: ['investigations'] })
  const patch = useMutation({ mutationFn: (b: object) => send(Investigation, 'PATCH', `/investigations/${id}`, b), onSuccess: (d) => { qc.setQueryData(['investigations', id], d); void qc.invalidateQueries({ queryKey: ['investigations'], exact: true }) } })
  const drop = useMutation({ mutationFn: (e: string) => request(`/investigations/${id}/items/${e}`, { method: 'DELETE' }), onSuccess: refresh })
  const remove = useMutation({ mutationFn: () => request(`/investigations/${id}`, { method: 'DELETE' }), onSuccess: () => { nav('/investigations'); qc.removeQueries({ queryKey: ['investigations', id] }); void qc.invalidateQueries({ queryKey: ['investigations'], exact: true }) } })
  const report = useMutation({ mutationFn: () => send(Report, 'POST', '/reports', { kind: 'investigation', investigationId: id }), onSuccess: (r) => nav(`/reports/${r.id}`) })
  // The record with the most links sits in the middle.
  const hub = useMemo(() => { const n = (x: string) => inv?.graph.edges.filter((e) => e.source === x || e.target === x).length ?? 0; return [...(inv?.order ?? [])].sort((a, b) => n(b) - n(a))[0] }, [inv?.order, inv?.graph.edges])
  const at = useMemo(() => (hub && inv ? arrange(hub, inv.graph.nodes) : new Map()), [hub, inv?.graph.nodes]) // eslint-disable-line react-hooks/exhaustive-deps
  if (q.isPending) return <Etching className="max-w-lg p-10" />
  if (q.error || !inv) return <div className="p-10"><Problem error={q.error} /><p className="mt-4"><Link className="quiet-link" to="/investigations">All investigations</Link></p></div>
  const nodes = inv.order.flatMap((x) => inv.graph.nodes.find((n) => n.id === x) ?? []), findings = (Array.isArray(inv.findings) ? inv.findings : []) as FindingRow[]
  const failed = patch.error ?? drop.error ?? report.error
  return (
    <div className="h-full overflow-y-auto pb-20 lg:grid lg:grid-rows-[minmax(0,1fr)] lg:grid-cols-[minmax(0,1fr)_minmax(320px,40%)] lg:overflow-hidden lg:pb-0">
      <div className="lg:h-full lg:overflow-y-auto"><div className="mx-auto max-w-[76ch] px-5 py-7 lg:px-10">
        <Link to="/investigations" className="mb-4 flex w-fit items-center gap-2 text-[14px] text-mute hover:text-ink"><UiIcon name="back" className="size-4" />Investigations</Link>
        <Editable value={inv.title} label="Title" onSave={(title) => patch.mutate({ title })} className="text-[1.9rem] leading-tight font-semibold" required />
        <Editable value={inv.question} label="Question" placeholder="What do you want to find out?" onSave={(question) => patch.mutate({ question })} className="mt-1 text-[17px] text-soft" />
        <div className="mt-5 flex flex-wrap gap-2"><Button variant="solid" disabled={report.isPending || !nodes.length} onClick={() => report.mutate()}><UiIcon name="report" />{report.isPending ? 'Writing' : 'Create report'}</Button><Button onClick={() => patch.mutate({ status: inv.status === 'open' ? 'closed' : 'open' })}>{inv.status === 'open' ? 'Mark as closed' : 'Reopen'}</Button><Button variant="ghost" onClick={() => setRemoving(true)}>Delete</Button></div>
        {failed && <p role="alert" className="mt-3 text-crit">{failed.message}</p>}
        <Choice label="View" className="mt-8 mb-7" value={tab} onChange={setTab} options={[{ value: 'analysis', label: 'Analysis' }, { value: 'findings', label: `Findings (${findings.length})` }, { value: 'notes', label: 'Notes' }]} />
        {tab === 'analysis' && (analysis.data ? <AnalysisView a={analysis.data} /> : analysis.error ? <Problem error={analysis.error} retry={() => void analysis.refetch()} /> : <Etching lines={8} />)}
        {tab === 'findings' && <Findings id={id} rows={findings} evidence={inv.evidence} onChange={refresh} />}
        {tab === 'notes' && <Notes value={inv.notes} onSave={(notes) => patch.mutate({ notes })} saving={patch.isPending} />}
      </div></div>
      <div className="flex min-h-0 flex-col border-rule max-lg:border-t lg:border-l">
        <div className="relative h-[340px] shrink-0 border-b border-rule lg:h-[52%]">{nodes.length ? <GraphCanvas nodes={nodes} edges={inv.graph.edges} at={at} focus={hub} selected={entity ?? link} onNode={openEntity} onEdge={openLink} /> : <p className="p-6 text-mute">Records you add appear here, joined by the links on record.</p>}</div>
        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4"><AddItem id={id} have={inv.order} onAdded={refresh} />
          <ul className="mt-3 divide-y divide-rule">{nodes.map((n) => <li key={n.id} className="flex items-center gap-3 py-2"><TypeGlyph type={n.type} className="text-mute" /><button type="button" onClick={() => openEntity(n.id)} className="min-w-0 flex-1 truncate text-left hover:text-accent">{shortName(n)}</button><Button variant="ghost" size="iconSm" aria-label={`Remove ${shortName(n)}`} disabled={drop.isPending} onClick={() => drop.mutate(n.id)}><UiIcon name="close" /></Button></li>)}</ul></div>
      </div>
      <Dialog open={removing} onOpenChange={setRemoving} title="Delete this investigation?" description="Its findings and notes go with it. Reports you already created are kept."><div className="flex gap-3"><Button variant="danger" onClick={() => remove.mutate()} disabled={remove.isPending}>Delete investigation</Button><Button onClick={() => setRemoving(false)}>Keep it</Button></div>{remove.error && <p role="alert" className="mt-3 text-crit">{remove.error.message}</p>}</Dialog>
    </div>
  )
}

function Editable({ value, label, onSave, className, placeholder, required }: { value: string; label: string; onSave: (v: string) => void; className: string; placeholder?: string; required?: boolean }) {
  const [v, set] = useState(value), ref = useRef<HTMLTextAreaElement>(null)
  useEffect(() => set(value), [value])
  useEffect(() => { const el = ref.current; if (el) { el.style.height = '0'; el.style.height = `${el.scrollHeight}px` } }, [v])
  return <textarea ref={ref} rows={1} aria-label={label} placeholder={placeholder} value={v} maxLength={required ? 200 : 2000} onChange={(e) => set(e.target.value.replace(/\n/g, ' '))} onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); e.currentTarget.blur() } if (e.key === 'Escape') { set(value); requestAnimationFrame(() => ref.current?.blur()) } }}
    onBlur={() => { const t = v.trim(); if (required && !t) return set(value); if (t !== value) onSave(t) }} className={`-mx-2 block w-[calc(100%+1rem)] resize-none overflow-hidden rounded-[3px] border border-transparent bg-transparent px-2 py-1 placeholder:text-mute hover:border-rule focus:border-accent focus:outline-none ${className}`} />
}

function Notes({ value, onSave, saving }: { value: string; onSave: (v: string) => void; saving: boolean }) {
  const [v, set] = useState(value), late = useDebounced(v, 800), last = useRef(value)
  useEffect(() => { if (late !== last.current) { last.current = late; onSave(late) } }, [late]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => { cur.current !== last.current && onSave(cur.current) }, []) // eslint-disable-line react-hooks/exhaustive-deps
  const cur = useRef(v); cur.current = v
  return <div><Textarea aria-label="Notes" value={v} onChange={(e) => set(e.target.value)} maxLength={50000} className="min-h-[50vh] text-[16px]" placeholder="Leads, doubts, people to call" /><p className="mt-2 text-[13.5px] text-mute" role="status">{v !== late || saving ? 'Saving' : 'Saved. Notes stay out of reports.'}</p></div>
}

function Findings({ id, rows, evidence, onChange }: { id: string; rows: FindingRow[]; evidence: Investigation['evidence']; onChange: () => void }) {
  const [text, setText] = useState(''), [state, setState] = useState<State>('reported'), [cited, setCited] = useState<string[]>([])
  const add = useMutation({ mutationFn: () => request(`/investigations/${id}/findings`, { method: 'POST', body: JSON.stringify({ statement: text, state, evidenceIds: cited }) }), onSuccess: () => { setText(''); setCited([]); onChange() } })
  const drop = useMutation({ mutationFn: (f: string) => request(`/investigations/${id}/findings/${f}`, { method: 'DELETE' }), onSuccess: onChange })
  const needs = (state === 'observed' || state === 'reported') && !cited.length
  return (
    <div className="space-y-8">
      {rows.length ? <ul className="divide-y divide-rule border-y border-rule">{rows.map((f) => <li key={f.id} className="flex gap-4 py-4"><StateLine state={f.state} className="mt-2.5" /><div className="min-w-0 flex-1"><p className="leading-relaxed">{f.statement}</p><p className="mt-1 text-[14px] text-mute">{STATE[f.state].name}{f.evidenceIds.map((x) => evidence.find((e) => e.id === x)).filter((e) => !!e).map((e) => <span key={e.id}>. <a className="quiet-link" href={e.sourceUrl} target="_blank" rel="noreferrer noopener">{e.title}</a></span>)}</p></div><Button variant="ghost" size="iconSm" aria-label="Remove finding" onClick={() => drop.mutate(f.id)}><UiIcon name="close" /></Button></li>)}</ul> : <p className="text-mute">Write down what you have established. Findings are included in the report, with their sources.</p>}
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); add.mutate() }}>
        <label className="block"><span className="mb-1.5 block font-medium">New finding</span><Textarea value={text} onChange={(e) => setText(e.target.value)} maxLength={2000} required /></label>
        <label className="flex flex-wrap items-center gap-3">How certain is it?<Select wrap="w-44" value={state} onChange={(e) => setState(e.target.value as State)}>{STATES.map((s) => <option key={s} value={s}>{STATE[s].name}</option>)}</Select><span className="basis-full text-[14px] text-mute">{STATE[state].meaning}</span></label>
        {evidence.length > 0 && <fieldset><legend className="mb-1.5 font-medium">Sources</legend><div className="max-h-56 overflow-y-auto border border-rule">{evidence.map((e) => <label key={e.id} className="flex cursor-pointer gap-3 px-3 py-2 hover:bg-surface"><input type="checkbox" className="mt-1 size-4 shrink-0 accent-[#72B7FF]" checked={cited.includes(e.id)} onChange={() => setCited((c) => (c.includes(e.id) ? c.filter((x) => x !== e.id) : [...c, e.id]))} /><span className="min-w-0"><span className="line-clamp-1">{e.title}</span><span className="text-[13px] text-mute">{e.sourceName}</span></span></label>)}</div></fieldset>}
        <div className="flex flex-wrap items-center gap-4"><Button type="submit" variant="solid" disabled={!text.trim() || needs || add.isPending}>Add finding</Button>{needs && text.trim() && <span className="text-[14px] text-warn">Pick a source, or mark it as inferred.</span>}{add.error && <span role="alert" className="text-crit">{add.error.message}</span>}</div>
      </form>
    </div>
  )
}

function AddItem({ id, have, onAdded }: { id: string; have: string[]; onAdded: () => void }) {
  const [q, setQ] = useState(''), term = useDebounced(q.trim())
  const hits = useQuery({ queryKey: ['search', term, 6], enabled: term.length > 1, queryFn: () => get(z.array(Entity), `/search${query({ q: term, limit: 6 })}`) })
  const add = useMutation({ mutationFn: (e: string) => request(`/investigations/${id}/items/${e}`, { method: 'PUT' }), onSuccess: () => { setQ(''); onAdded() } })
  const rows = (term && q.trim() ? hits.data : undefined)?.filter((e) => !have.includes(e.id))
  return <div><Input type="search" aria-label="Add a record" placeholder="Add a record by name" value={q} onChange={(e) => setQ(e.target.value)} />{add.error && <p role="alert" className="mt-1 text-crit">{add.error.message}</p>}
    {rows && <ul className="border border-t-0 border-rule bg-surface">{rows.map((e) => <li key={e.id}><button type="button" disabled={add.isPending} onClick={() => add.mutate(e.id)} className="flex w-full items-center gap-3 px-3 py-2 text-left hover:bg-raised"><UiIcon name="plus" className="size-4 text-mute" /><span className="min-w-0 flex-1 truncate">{shortName(e)}</span><span className="text-[13px] text-mute">{TYPE[e.type].one}</span></button></li>)}{!rows.length && <li className="px-3 py-2 text-mute">Nothing new by that name</li>}</ul>}</div>
}
