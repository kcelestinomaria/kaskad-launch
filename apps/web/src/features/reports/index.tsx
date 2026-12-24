import { ReportRow } from '@kaskad/shared-types'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { z } from 'zod'
import { Empty, Etching, Problem } from '@/components/feedback'
import { Button } from '@/components/ui/button'
import { ProLink } from '@/features/pro/features'
import { useTitle } from '@/hooks'
import { get } from '@/lib/api'
import { date } from '@/lib/words'

const KIND = { investigation: 'From an investigation', scenario: 'Hypothetical scenario', answer: 'Answer to a question' }
export default function Reports() {
  useTitle('Reports')
  const q = useQuery({ queryKey: ['reports'], queryFn: () => get(z.array(ReportRow), '/reports') })
  return (
    <div className="h-full overflow-y-auto px-5 pt-7 pb-24 lg:px-10"><div className="mx-auto max-w-[900px]">
      <header className="mb-8 max-w-xl"><h1 className="text-lead font-semibold">Reports</h1><p className="mt-1.5 text-soft">A report is a fixed copy. It keeps the wording, the sources and the date, even when the data moves on.</p><div className="mt-3"><ProLink to="reports">Have reports written and sent on a schedule</ProLink></div></header>
      {q.isPending ? <Etching /> : q.error ? <Problem error={q.error} retry={() => void q.refetch()} /> : q.data.length ? <ul className="divide-y divide-rule border-y border-rule">{q.data.map((r) => <li key={r.id}><Link to={`/reports/${r.id}`} className="group grid gap-x-6 py-4 sm:grid-cols-[1fr_auto]"><span className="text-[17px] font-medium group-hover:text-accent">{r.title}</span><span className="text-[14px] text-mute sm:text-right">{KIND[r.kind]}<span className="block">{date(r.createdAt)}</span></span></Link></li>)}</ul> : <Empty title="No reports yet" action={<Button asChild><Link to="/investigations">Go to investigations</Link></Button>}>Save an answer, a scenario or an investigation to create one.</Empty>}
    </div></div>
  )
}
