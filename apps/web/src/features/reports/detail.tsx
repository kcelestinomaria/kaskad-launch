import { Report } from '@kaskad/shared-types'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { AnalysisView } from '@/components/claims'
import { Etching, Problem } from '@/components/feedback'
import { Mark, StateLine, UiIcon } from '@/components/glyphs'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { useTitle } from '@/hooks'
import { download, get, request } from '@/lib/api'
import { STATE, STATES, date } from '@/lib/words'

export default function ReportPage() {
  const { id = '' } = useParams(), nav = useNavigate(), qc = useQueryClient()
  const [removing, setRemoving] = useState(false)
  const q = useQuery({ queryKey: ['reports', id], queryFn: () => get(Report, `/reports/${id}`) })
  useTitle(q.data?.title ?? 'Report')
  const save = useMutation({ mutationFn: async (f: 'md' | 'json' | 'stix') => { const r = await request(`/reports/${id}/export?format=${f}`); const name = (q.data?.title ?? 'report').toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 60); if (f === 'md') download(`${name}.md`, await r.text(), 'text/markdown'); else download(`${name}${f === 'stix' ? '.stix' : ''}.json`, JSON.stringify(await r.json(), null, 2), 'application/json') } })
  const remove = useMutation({ mutationFn: () => request(`/reports/${id}`, { method: 'DELETE' }), onSuccess: () => { nav('/reports'); void qc.invalidateQueries({ queryKey: ['reports'], exact: true }) } })
  if (q.isPending) return <Etching className="max-w-lg p-10" />
  if (q.error) return <Problem error={q.error} retry={() => void q.refetch()} className="p-10" />
  const r = q.data, a = r.body
  return (
    <div className="print-flow h-full overflow-y-auto px-3 pt-5 pb-24 lg:px-10 lg:pt-8">
      <div className="no-print mx-auto mb-5 flex max-w-[820px] flex-wrap items-center gap-2"><Link to="/reports" className="mr-auto flex items-center gap-2 text-[14px] text-mute hover:text-ink"><UiIcon name="back" className="size-4" />Reports</Link>
        <Button size="sm" onClick={() => window.print()}>Print or save as PDF</Button><Button size="sm" onClick={() => save.mutate('md')}>Markdown</Button><Button size="sm" onClick={() => save.mutate('json')}>JSON</Button><Button size="sm" onClick={() => save.mutate('stix')}>STIX</Button><Button size="sm" variant="ghost" onClick={() => setRemoving(true)}>Delete</Button></div>
      {save.error && <p role="alert" className="mx-auto mb-3 max-w-[820px] text-crit">{save.error.message}</p>}
      <article className="mx-auto max-w-[820px] bg-paper px-6 py-10 text-print sm:px-14 sm:py-14 print:max-w-none print:bg-white print:p-0">
        <header className="mb-9 border-b-2 border-print pb-7"><p className="mb-8 flex items-center gap-2.5 font-semibold tracking-wide"><Mark className="h-5" />KASKAD</p><h1 className="text-[2.2rem] leading-[1.1] font-semibold">{r.title}</h1>{a.question !== r.title && <p className="mt-3 text-[18px]">{a.question}</p>}<p className="mt-4 text-[14px] text-print/70">Data as of {date(a.asOf)}</p>
          {a.synthetic && <p className="mt-4 border border-print px-3 py-2 font-medium">This report uses invented organisations.</p>}</header>
        <AnalysisView a={a} paper />
        <footer className="mt-10 border-t-2 border-print pt-5 text-[13px]"><ul className="mb-5 grid gap-x-8 gap-y-1.5 sm:grid-cols-2">{STATES.map((s) => <li key={s} className="flex gap-3"><StateLine state={s} className="mt-2" /><span><strong className="font-semibold">{STATE[s].name}.</strong> {STATE[s].meaning}</span></li>)}</ul><p className="text-print/70">Content fingerprint (SHA-256): <span className="font-mono text-[12px] break-all">{r.digest}</span></p></footer>
      </article>
      <Dialog open={removing} onOpenChange={setRemoving} title="Delete this report?" description="Copies you downloaded are not affected."><div className="flex gap-3"><Button variant="danger" disabled={remove.isPending} onClick={() => remove.mutate()}>Delete report</Button><Button onClick={() => setRemoving(false)}>Keep it</Button></div></Dialog>
    </div>
  )
}
