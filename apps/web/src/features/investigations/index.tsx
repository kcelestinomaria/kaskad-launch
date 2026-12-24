import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Etching, Problem } from '@/components/feedback'
import { investigationsQuery } from '@/components/investigate'
import { ProLink } from '@/features/pro/features'
import { useTitle } from '@/hooks'
import { ago, plural } from '@/lib/words'
import { NewInvestigation } from './create'

export default function Investigations() {
  useTitle('Investigations')
  const q = useQuery(investigationsQuery)
  return (
    <div className="h-full overflow-y-auto px-5 pt-7 pb-24 lg:px-10"><div className="mx-auto max-w-[900px]">
      <header className="mb-8 flex flex-wrap items-end justify-between gap-4"><div className="max-w-xl"><h1 className="text-lead font-semibold">Investigations</h1><p className="mt-1.5 text-soft">Collect records around a question, note what you find and turn it into a report. Only you can open them.</p><div className="mt-3"><ProLink to="team">Work on these with your team</ProLink></div></div>{!!q.data?.length && <NewInvestigation />}</header>
      {q.isPending ? <Etching /> : q.error ? <Problem error={q.error} retry={() => void q.refetch()} /> : q.data.length ? (
        <ul className="divide-y divide-rule border-y border-rule">{q.data.map((i) => <li key={i.id}><Link to={`/investigations/${i.id}`} className="group grid gap-x-6 py-4 sm:grid-cols-[1fr_auto]"><span className="min-w-0"><span className="block text-[17px] font-medium group-hover:text-accent">{i.title}</span>{i.question && <span className="block truncate text-mute">{i.question}</span>}</span><span className="text-[14px] text-mute sm:text-right">{plural(i.items, 'item')}, {plural(typeof i.findings === 'number' ? i.findings : 0, 'finding')}<span className="block">{i.status === 'closed' ? 'Closed' : 'Changed'} {ago(i.updatedAt)}</span></span></Link></li>)}</ul>
      ) : (
        <div className="grid gap-8 border-t border-rule pt-8 md:grid-cols-2"><section><h2 className="mb-2 text-lg font-semibold">Start with a worked example</h2><p className="mb-5 text-soft">Follow the Log4j flaw from 2021: a small, unseen component that turned out to be inside over a thousand products. Every record in it is real.</p><NewInvestigation example /></section><section><h2 className="mb-2 text-lg font-semibold">Or start your own</h2><p className="mb-5 text-soft">Write down the question first. You can add records as you come across them.</p><NewInvestigation /></section></div>
      )}
    </div></div>
  )
}
