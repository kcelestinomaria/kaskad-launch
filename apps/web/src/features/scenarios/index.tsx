import { Entity, Report, Scenario } from '@kaskad/shared-types'
import { useMutation, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { z } from 'zod'
import { Empty, Etching, Problem } from '@/components/feedback'
import { UiIcon } from '@/components/glyphs'
import { useSignedIn } from '@/components/sign-in'
import { Button } from '@/components/ui/button'
import { Choice, Select } from '@/components/ui/field'
import { usePanel, useTitle } from '@/hooks'
import { get, query, send } from '@/lib/api'
import { TYPE, count, plural } from '@/lib/words'
import { Waterfall } from './waterfall'

const Points = z.array(z.object({ entity: Entity, dependents: z.number() }))

export default function Scenarios() {
  useTitle('Scenarios')
  const [params, set] = useSearchParams()
  const nav = useNavigate(), { openEntity } = usePanel()
  const points = useQuery({ queryKey: ['scenario-points'], queryFn: () => get(Points, '/scenarios') })
  const id = params.get('start') ?? points.data?.[0]?.entity.id
  const picked = params.get('event')
  const event = picked === 'unavailable' || picked === 'compromised' ? picked : points.data?.find((p) => p.entity.id === id)?.entity.type === 'software' ? 'compromised' : 'unavailable'
  const run = useQuery({ queryKey: ['scenario', id, event], enabled: !!id && !!points.data, queryFn: () => get(Scenario, `/scenarios/run${query({ entity: id, event })}`), placeholderData: (p) => p })
  const [guard, signIn] = useSignedIn()
  const report = useMutation({ mutationFn: () => send(Report, 'POST', '/reports', { kind: 'scenario', entityId: id, event }), onSuccess: (r) => nav(`/reports/${r.id}`) })
  const change = (k: string, v: string) => set((p) => { p.set(k, v); if (k === 'start') p.delete('event'); p.delete('entity'); return p })
  if (points.error) return <Problem error={points.error} retry={() => void points.refetch()} className="p-8" />
  if (points.data && !points.data.length && !id) return <Empty title="No dependencies on record">Scenarios need to know what relies on what. Run the data import first.</Empty>
  const real = points.data?.filter((p) => !p.entity.synthetic) ?? [], demo = points.data?.filter((p) => p.entity.synthetic) ?? []
  const s = run.data
  return (
    <div className="h-full overflow-y-auto pb-20 lg:pb-0">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-3 px-5 pt-6 lg:px-10">
        <label className="flex items-center gap-3 text-[15px] text-mute">What if
          <Select wrap="w-64" value={id ?? ''} onChange={(e) => change('start', e.target.value)}>
            {s && !points.data?.some((p) => p.entity.id === s.root.id) && <option value={s.root.id}>{s.root.name}</option>}
            <optgroup label="Documented dependencies">{real.map((p) => <option key={p.entity.id} value={p.entity.id}>{p.entity.name} ({count(p.dependents)})</option>)}</optgroup>
            <optgroup label="Invented practice region">{demo.map((p) => <option key={p.entity.id} value={p.entity.id}>{p.entity.name} ({count(p.dependents)})</option>)}</optgroup>
          </Select></label>
        <Choice label="Event" value={event} onChange={(v) => change('event', v)} options={[{ value: 'unavailable', label: 'stopped working' }, { value: 'compromised', label: 'were compromised' }]} />
        <Button className="ml-auto" onClick={() => guard(() => report.mutate())} disabled={!s || report.isPending}><UiIcon name="report" />{report.isPending ? 'Saving' : 'Save as report'}</Button>{signIn}
      </div>
      {report.error && <p role="alert" className="px-5 pt-2 text-crit lg:px-10">{report.error.message}</p>}
      {run.error ? <Problem error={run.error} retry={() => void run.refetch()} className="p-10" /> : !s ? <Etching className="max-w-lg p-10" /> : (
        <>
          <header className="max-w-3xl px-5 pt-6 lg:px-10">
            <h1 className="state-line state-hypothetical text-lead font-medium underline-offset-[0.2em]">{s.summary}</h1>
            <p className="mt-4 text-[15px] text-mute">{s.synthetic ? <span className="text-warn">This region and everyone in it are invented. </span> : 'The dependencies are real and documented. '}The failure is hypothetical. This is not a forecast.</p>
          </header>
          {s.affected > 0 ? <div className="relative mx-5 mt-4 h-[620px] lg:mx-10 lg:h-[calc(100dvh-19rem)] lg:min-h-[520px]"><Waterfall scenario={s} onPick={openEntity} key={s.root.id} /></div> : <div className="px-5 lg:px-10"><Empty title="Nothing on record relies on it" /></div>}
          <div className="grid gap-10 border-t border-rule px-5 py-10 lg:grid-cols-2 lg:px-10">
            <section className="max-w-xl"><h2 className="mb-3 text-lg font-semibold">What this assumes</h2><ul className="space-y-2.5 text-soft">{s.assumptions.map((a) => <li key={a}>{a}</li>)}</ul></section>
            <section className="max-w-xl"><h2 className="mb-3 text-lg font-semibold">What it cannot know</h2><ul className="space-y-2.5 text-soft">{s.unknown.map((a) => <li key={a}>{a}</li>)}</ul></section>
            <Everything s={s} onPick={openEntity} />
          </div>
        </>
      )}
    </div>
  )
}

function Everything({ s, onPick }: { s: Scenario; onPick: (id: string) => void }) {
  const [q, setQ] = useState('')
  const [max, setMax] = useState(40)
  const names = new Map(s.items.map((i) => [i.id, i.name]))
  const rows = s.items.filter((i) => i.depth > 0 && `${i.name} ${i.maker ?? ''} ${i.service ?? ''}`.toLowerCase().includes(q.toLowerCase()))
  if (!s.affected) return null
  return (
    <section className="lg:col-span-2">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3"><h2 className="text-lg font-semibold">Everything affected</h2><input type="search" aria-label="Filter the list" placeholder="Filter by name or maker" value={q} onChange={(e) => { setQ(e.target.value); setMax(40) }} className="h-9 w-64 rounded-[3px] border border-rule bg-ground px-3 placeholder:text-mute focus:border-accent focus:outline-none" /></div>
      <ul className="divide-y divide-rule border-y border-rule">{rows.slice(0, max).map((i) => (
        <li key={i.id}><button type="button" onClick={() => onPick(i.id)} className="grid w-full gap-x-6 py-2.5 text-left hover:text-accent sm:grid-cols-[1.4fr_1fr_auto]"><span className="font-medium">{i.name}</span><span className="text-soft">{i.service ?? (i.maker ? `Made by ${i.maker}` : TYPE[i.type].one)}</span><span className="text-[14px] text-mute">{i.depth === 1 ? 'Directly' : `Through ${i.via.map((v) => names.get(v)).join(' and ')}`}</span></button></li>))}</ul>
      {!rows.length && <p className="py-4 text-mute">Nothing matches “{q}”.</p>}
      {rows.length > max && <Button className="mt-4" onClick={() => setMax(max + 200)}>Show more of {plural(rows.length, 'item')}</Button>}
    </section>
  )
}
