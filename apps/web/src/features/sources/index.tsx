import { SourceRow } from '@kaskad/shared-types'
import { useQuery } from '@tanstack/react-query'
import { z } from 'zod'
import { Etching, Problem } from '@/components/feedback'
import { UiIcon } from '@/components/glyphs'
import { ProLink } from '@/features/pro/features'
import { useTitle } from '@/hooks'
import { cn } from '@/lib/cn'
import { get } from '@/lib/api'
import { place } from '@/lib/region'
import { ago, count, date, plural } from '@/lib/words'

const FRESH = { current: ['Up to date', 'text-ok'], late: ['Late', 'text-warn'], stale: ['Out of date', 'text-crit'], snapshot: ['Stored copy', 'text-warn'] } as const
export default function Sources() {
  useTitle('Sources')
  const q = useQuery({ queryKey: ['sources'], queryFn: () => get(z.array(SourceRow), '/sources'), refetchInterval: 60 * 60_000 })
  const rows = q.data?.filter((s) => s.id !== 'kaskad'), own = q.data?.find((s) => s.id === 'kaskad')
  return (
    <div className="h-full overflow-y-auto px-5 pt-7 pb-24 lg:px-10"><div className="mx-auto max-w-[1000px]">
      <header className="mb-8 max-w-2xl"><h1 className="text-lead font-semibold">Where this comes from</h1><p className="mt-1.5 text-[16px] leading-relaxed text-soft">Everything in KASKAD comes from these public sources, and every statement links back to one. When a source stops answering, it says so here.</p><div className="mt-3"><ProLink to="api">Use this data in your own tools</ProLink></div></header>
      {q.isPending ? <Etching lines={9} /> : q.error ? <Problem error={q.error} retry={() => void q.refetch()} /> : (
        <ul className="divide-y divide-rule border-y border-rule">{rows!.map((s) => (
          <li key={s.id} className="grid gap-x-8 gap-y-3 py-5 md:grid-cols-[1fr_250px]">
            <div><h2 className="text-[17px] font-semibold"><a href={s.url} target="_blank" rel="noreferrer noopener" className="hover:text-accent">{s.name}<UiIcon name="out" className="ml-1.5 inline size-3.5 opacity-60" /></a></h2><p className="mt-0.5 text-soft">{s.description}</p>{s.coverage && <p className="mt-1.5 text-[14px] text-mute">{s.coverage}</p>}<p className="mt-1.5 text-[14px] text-mute">{s.country ? `${place(s.country)?.name}. ` : ''}Terms: {s.licence}</p>
              {!!s.lastRun?.errorCount && <details className="mt-2 text-[14px]"><summary className="w-fit text-warn">{s.lastRun.status === 'failed' ? 'The last update failed' : `${plural(s.lastRun.errorCount, 'record')} could not be read`}</summary><ul className="mt-1 font-mono text-[12.5px] text-mute">{s.lastRun.errors.map((e, i) => <li key={i} className="break-words">{e.error}</li>)}</ul></details>}</div>
            <div className="text-[14px] text-mute md:text-right"><p className={cn('text-[15px] font-medium', FRESH[s.freshness][1])}>{FRESH[s.freshness][0]}</p>{s.id !== 'synthetic-demo' && <><p>{s.lastSuccessAt ? `Checked ${ago(s.lastSuccessAt)}` : 'Not yet checked live here'}</p>{s.newestRecordAt && <p>Newest entry {date(s.newestRecordAt)}</p>}</>}<p>{plural(s.documents, 'document')}, {count(s.links)} links</p></div>
          </li>))}</ul>)}
      {own && <p className="mt-6 max-w-2xl text-[14px] text-mute">KASKAD also worked out {plural(own.links, 'possible link')} between press reports by comparing headlines. Those are always marked as inferred.</p>}
    </div></div>
  )
}
