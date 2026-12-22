import type { Analysis, Claim, Evidence } from '@kaskad/shared-types'
import { EVIDENCE, STATE, date, evidenceState, host, language } from '@/lib/words'
import { cn } from '@/lib/cn'
import { StateLine, UiIcon } from './glyphs'

export function EvidenceItem({ e, n, paper }: { e: Evidence; n?: number; paper?: boolean }) {
  const s = evidenceState(e)
  const facts = [EVIDENCE[e.evidenceType], e.publishedAt ? date(e.publishedAt) : null, e.language !== 'en' ? `In ${language(e.language)}` : null].filter(Boolean)
  return (
    <li id={n ? `source-${n}` : undefined} className="flex gap-3 scroll-mt-24 target:bg-raised/60">
      <span className="w-7 shrink-0 pt-0.5">{n ? <span className="tabular-nums">{n}</span> : <StateLine state={s} className="mt-2 text-mute" />}</span>
      <div className="min-w-0 flex-1">
        <a href={e.sourceUrl} target="_blank" rel="noreferrer noopener" className={cn('quiet-link font-medium break-words', paper && 'decoration-print/40')} lang={e.language}>
          {e.title}<UiIcon name="out" className="ml-1 inline size-3.5 align-baseline opacity-60" />
        </a>
        <p className={cn('text-[13px]', paper ? 'text-print/70' : 'text-mute')}>{e.sourceName === host(e.sourceUrl) ? e.sourceName : `${e.sourceName}, ${host(e.sourceUrl)}`}. {facts.join('. ')}.</p>
        {e.excerpt && !paper && <p lang={e.language} className="mt-1 line-clamp-3 text-[14px] text-soft">{e.excerpt}</p>}
      </div>
    </li>
  )
}

export function ClaimText({ c, refs, paper, bare }: { c: Claim; refs: Map<string, number>; paper?: boolean; bare?: boolean }) {
  const cited = c.evidence.map((id) => refs.get(id)).filter((n): n is number => !!n).sort((a, b) => a - b)
  return (
    <>
      <span className={cn(!bare && ['state-line', `state-${c.state}`, paper && 'decoration-print/45'])} title={`${STATE[c.state].name}. ${STATE[c.state].meaning}`}>{c.text}</span>
      <span className="sr-only"> ({STATE[c.state].name})</span>
      {cited.map((n) => <a key={n} href={`#source-${n}`} aria-label={`Source ${n}`} className={cn('ml-1 align-super text-[11px] font-semibold tabular-nums hover:underline', paper ? 'text-print' : 'text-accent')}>{n}</a>)}
    </>
  )
}

const SECTIONS = [['known', 'What is known'], ['why', 'Why it matters'], ['connections', 'How it connects']] as const

/** The nine-part answer, used by questions, investigations and printed reports alike. */
export function AnalysisView({ a, paper }: { a: Analysis; paper?: boolean }) {
  const refs = new Map(a.evidence.map((e, i) => [e.id, i + 1]))
  const h = cn('mb-3 text-lg font-semibold', paper && 'text-print')
  return (
    <div className="space-y-9">
      <div className="space-y-2 text-[20px] leading-snug">{a.summary.map((c, i) => <p key={i}><ClaimText c={c} refs={refs} paper={paper} /></p>)}</div>
      {SECTIONS.map(([k, title]) => a[k].length > 0 && (
        <section key={k}><h2 className={h}>{title}</h2><ul className="space-y-3.5 leading-relaxed">{a[k].map((c, i) => <li key={i} className="flex gap-4"><StateLine state={c.state} className={cn('mt-[0.72em]', paper ? 'text-print' : 'text-mute')} /><div className="min-w-0"><ClaimText c={c} refs={refs} paper={paper} bare /></div></li>)}</ul></section>
      ))}
      <section><h2 className={h}>How sure this is</h2><p className="leading-relaxed">{a.confidence}</p></section>
      {a.unknown.length > 0 && <section><h2 className={h}>What nobody knows yet</h2><ul className="space-y-2 leading-relaxed">{a.unknown.map((u) => <li key={u}>{u}</li>)}</ul></section>}
      {a.steps.length > 0 && <section><h2 className={h}>What to do next</h2><ol className="list-decimal space-y-2 pl-5 leading-relaxed">{a.steps.map((u) => <li key={u} className="pl-1">{u}</li>)}</ol></section>}
      {a.evidence.length > 0 && <section><h2 className={h}>Sources</h2><ol className="space-y-4">{a.evidence.map((e, i) => <EvidenceItem key={e.id} e={e} n={i + 1} paper={paper} />)}</ol></section>}
      <details className={cn('group border-t pt-4', paper ? 'border-print/25' : 'border-rule')}>
        <summary className={cn('text-[14px]', paper ? 'text-print/70' : 'text-mute hover:text-ink')}>How KASKAD worked this out</summary>
        <p className={cn('mt-3 text-[14px]', paper ? 'text-print/70' : 'text-mute')}>{a.engine === 'rules' ? 'Fixed rules over stored records. The same question over the same data gives the same answer.' : `Written by a language model (${a.engine.slice(6)}) from the lookups below. Sentences without a real source were removed.`}</p>
        <ol className="mt-3 space-y-1 font-mono text-[12.5px]">{a.trace.map((t, i) => <li key={i} className="break-words">{t.tool}({Object.entries(t.args).map(([k, v]) => `${k}: ${v}`).join(', ')}) → {t.found}</li>)}</ol>
      </details>
    </div>
  )
}
