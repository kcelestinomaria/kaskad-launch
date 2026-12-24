import { Analysis, Report } from '@kaskad/shared-types'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { AnalysisView } from '@/components/claims'
import { Etching, Problem } from '@/components/feedback'
import { TypeGlyph, UiIcon } from '@/components/glyphs'
import { AddToInvestigation } from '@/components/investigate'
import { SUGGESTIONS } from '@/components/search'
import { useSignedIn } from '@/components/sign-in'
import { Button } from '@/components/ui/button'
import { usePanel, useTitle } from '@/hooks'
import { get, query, send } from '@/lib/api'
import { shortName } from '@/lib/words'

export default function Ask() {
  const [params] = useSearchParams()
  const q = params.get('q')?.trim() ?? ''
  useTitle(q || 'Ask')
  const nav = useNavigate(), { openEntity } = usePanel()
  const a = useQuery({ queryKey: ['ask', q], enabled: q.length > 1, queryFn: () => get(Analysis, `/ask${query({ q })}`) })
  const [guard, signIn] = useSignedIn()
  const report = useMutation({ mutationFn: () => send(Report, 'POST', '/reports', { kind: 'answer', question: q }), onSuccess: (r) => nav(`/reports/${r.id}`) })
  return (
    <div className="h-full overflow-y-auto px-5 pt-8 pb-24 lg:px-10 lg:pb-16">
      <div className="mx-auto grid max-w-[1080px] gap-10 xl:grid-cols-[minmax(0,68ch)_1fr]">
        <article>
          <h1 className="mb-7 text-[2.1rem] leading-[1.12] font-semibold">{q || 'Ask a question'}</h1>
          {!q ? <ul className="space-y-2 text-[17px]">{SUGGESTIONS.map((s) => <li key={s}><Link className="quiet-link" to={`/ask${query({ q: s })}`}>{s}</Link></li>)}</ul> : a.isPending ? <Etching lines={9} /> : a.error ? <Problem error={a.error} retry={() => void a.refetch()} /> : <AnalysisView a={a.data} />}
        </article>
        {a.data && (
          <aside className="space-y-8 xl:pt-16">
            <div className="flex flex-wrap gap-2 xl:flex-col xl:items-stretch">
              {a.data.link && <Button variant="solid" asChild><Link to={a.data.link}>{a.data.link.startsWith('/scenarios') ? 'Open the scenario' : a.data.link.startsWith('/intelligence') ? 'See the connections' : a.data.link.startsWith('/exposure') ? 'See the full list' : 'Show on the map'}</Link></Button>}
              {a.data.entities.length > 0 && <AddToInvestigation ids={a.data.entities.map((e) => e.id)} suggestion={a.data.title} question={q} label="Investigate this" />}
              <Button onClick={() => guard(() => report.mutate())} disabled={report.isPending}><UiIcon name="report" />{report.isPending ? 'Saving' : 'Save as report'}</Button>{signIn}
            </div>
            {report.error && <p role="alert" className="text-crit">{report.error.message}</p>}
            {a.data.entities.length > 0 && <section><h2 className="mb-2 font-semibold">In this answer</h2><ul className="divide-y divide-rule border-y border-rule">{a.data.entities.slice(0, 12).map((e) => <li key={e.id}><button type="button" onClick={() => openEntity(e.id)} className="flex w-full items-start gap-3 py-2.5 text-left text-[14.5px] leading-snug hover:text-accent"><TypeGlyph type={e.type} className="text-mute" /><span lang={e.meta.language} className="min-w-0 break-words">{shortName(e)}</span></button></li>)}</ul></section>}
          </aside>
        )}
      </div>
    </div>
  )
}
