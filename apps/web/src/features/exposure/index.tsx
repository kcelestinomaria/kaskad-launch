import { Entity } from '@kaskad/shared-types'
import { keepPreviousData, useInfiniteQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { z } from 'zod'
import { Empty, Etching, Problem } from '@/components/feedback'
import { Button } from '@/components/ui/button'
import { Choice, Input, Select } from '@/components/ui/field'
import { ProLink } from '@/features/pro/features'
import { useDebounced, usePanel, useTitle } from '@/hooks'
import { get, query } from '@/lib/api'
import { count, date, plural, shortName } from '@/lib/words'
import { Field } from './field'

const Page = z.object({ total: z.number(), items: z.array(Entity) })
type Show = 'exploited' | 'ransomware' | 'all'

export default function Exposure() {
  useTitle('Exposure')
  const [params, set] = useSearchParams()
  const { openEntity } = usePanel()
  const [q, setQ] = useState(params.get('q') ?? '')
  useEffect(() => { setQ(params.get('q') ?? '') }, [params])
  const [show, setShow] = useState<Show>('exploited'), [sort, setSort] = useState('added')
  const term = useDebounced(q)
  useEffect(() => { if (term !== (params.get('q') ?? '')) set((p) => { if (term) p.set('q', term); else p.delete('q'); return p }, { replace: true }) }, [term]) // eslint-disable-line react-hooks/exhaustive-deps
  const list = useInfiniteQuery({
    queryKey: ['vulns', term, show, sort], initialPageParam: 0, placeholderData: keepPreviousData,
    queryFn: ({ pageParam }) => get(Page, `/vulnerabilities${query({ q: term, sort, offset: pageParam, limit: 40, exploited: show === 'exploited' ? 'true' : null, ransomware: show === 'ransomware' })}`),
    getNextPageParam: (last, all) => { const n = all.reduce((s, p) => s + p.items.length, 0); return n < last.total ? n : undefined },
  })
  const rows = list.data?.pages.flatMap((p) => p.items) ?? [], total = list.data?.pages[0].total ?? 0
  return (
    <div className="h-full overflow-y-auto px-5 pt-7 pb-24 lg:px-10 lg:pb-12">
      <div className="mx-auto max-w-[1180px]">
        <header className="mb-7 max-w-2xl"><h1 className="text-lead font-semibold">Is your software on this list?</h1><p className="mt-2 text-[16px] leading-relaxed text-soft">These flaws have been used in real attacks, or are critical and new. Search for a product you use. If it is here, install the maker’s update.</p><div className="mt-3"><ProLink to="watchlist">Get an alert when something you use is added</ProLink></div></header>
        <div className="mb-8 max-w-xl"><Input type="search" aria-label="Search by product or maker" placeholder="Try Cisco, Chrome or WordPress" value={q} onChange={(e) => setQ(e.target.value)} className="h-12 bg-surface text-[17px]" /></div>
        <Field match={term} onPick={openEntity} />
        <div className="mt-10 flex flex-wrap items-end justify-between gap-4">
          <Choice label="Show" value={show} onChange={setShow} className="flex-1" options={[{ value: 'exploited', label: 'Used in attacks' }, { value: 'ransomware', label: 'Used in ransomware' }, { value: 'all', label: 'Everything' }]} />
          <Select aria-label="Sort" wrap="w-44" value={sort} onChange={(e) => setSort(e.target.value)}><option value="added">Newest first</option><option value="severity">Most severe first</option><option value="likelihood">Most likely first</option></Select>
        </div>
        {list.error ? <Problem error={list.error} retry={() => void list.refetch()} className="py-8" /> : list.isPending ? <Etching lines={8} className="py-8" /> : !rows.length ? (
          <Empty title={`Nothing found for “${term}”`} action={show !== 'all' && <Button onClick={() => setShow('all')}>Search everything</Button>}>That is good news, but not proof. KASKAD only knows flaws that have been made public.</Empty>
        ) : (
          <>
            <p className="py-3 text-[14px] text-mute" role="status">{plural(total, 'flaw')}</p>
            <table className="w-full text-left">
              <thead className="hidden text-[13px] text-mute md:table-header-group"><tr><th className="pb-2 font-normal">Product</th><th className="pb-2 font-normal">Severity</th><th className="pb-2 font-normal">Likelihood</th><th className="pb-2 text-right font-normal">Date</th></tr></thead>
              <tbody>{rows.map((v) => (
                <tr key={v.id} className="group cursor-pointer border-t border-rule max-md:block max-md:py-3" onClick={() => openEntity(v.id)}>
                  <td className="max-md:block md:py-3 md:pr-6"><button type="button" className="text-left leading-snug font-medium group-hover:text-accent" onClick={(e) => { e.stopPropagation(); openEntity(v.id) }}>{shortName(v)}</button><span className="mt-0.5 block text-[14px] text-mute"><span className="font-mono text-[13px]">{v.meta.cve}</span>{v.meta.ransomware && <span className="ml-3 text-crit">Used in ransomware</span>}</span></td>
                  <td className="max-md:mr-6 max-md:inline-block max-md:text-[14px] md:w-40"><Bar v={(v.meta.cvss?.score ?? 0) / 10} text={v.meta.cvss ? `${v.meta.cvss.score}` : 'Not rated'} hint="Severity" /></td>
                  <td className="max-md:mr-6 max-md:inline-block max-md:text-[14px] md:w-40"><Bar v={v.meta.epss?.score ?? 0} text={v.meta.epss ? `${(v.meta.epss.score * 100).toFixed(v.meta.epss.score < 0.1 ? 1 : 0)}%` : 'No estimate'} hint="Likelihood" /></td>
                  <td className="text-[14px] text-mute max-md:inline-block md:w-40 md:text-right">{date(v.meta.kev_added ?? v.firstSeen)}</td>
                </tr>))}</tbody>
            </table>
            {list.hasNextPage && <Button className="mt-6 w-full" disabled={list.isFetchingNextPage} onClick={() => void list.fetchNextPage()}>{list.isFetchingNextPage ? 'Loading' : `Show more (${count(total - rows.length)} left)`}</Button>}
          </>
        )}
      </div>
    </div>
  )
}
const Bar = ({ v, text, hint }: { v: number; text: string; hint: string }) => <span className="block"><span><span className="text-mute md:hidden">{hint} </span>{text}</span><span className="mt-1 hidden h-[2px] w-28 bg-rule md:block"><span className="block h-full bg-soft" style={{ width: `${v * 100}%` }} /></span></span>
