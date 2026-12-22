import { Entity } from '@kaskad/shared-types'
import { useQuery } from '@tanstack/react-query'
import { useEffect, useId, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { z } from 'zod'
import { useDebounced, useDesktop, usePanel } from '@/hooks'
import { cn } from '@/lib/cn'
import { get, query } from '@/lib/api'
import { TYPE, entityDate, shortName } from '@/lib/words'
import { TypeGlyph, UiIcon } from './glyphs'

export const SUGGESTIONS = ['Which flaws are attackers using now?', 'What if Log4j is compromised?', 'What is happening in Europe?', 'What if a major cloud provider goes down?', 'What is happening in the United States?']

export function SearchBar() {
  const [params] = useSearchParams()
  const desktop = useDesktop()
  const [text, setText] = useState(params.get('q') && location.pathname === '/ask' ? params.get('q')! : '')
  const [open, setOpen] = useState(false)
  const [at, setAt] = useState(0)
  const box = useRef<HTMLDivElement>(null), input = useRef<HTMLInputElement>(null)
  const id = useId(), nav = useNavigate(), { openEntity } = usePanel()
  const term = useDebounced(text.trim(), 180)
  const hits = useQuery({ queryKey: ['search', term], queryFn: () => get(z.array(Entity), `/search${query({ q: term, limit: 7 })}`), enabled: open && term.length > 1, placeholderData: (p) => p })
  const things = term.length > 1 && text.trim() ? (hits.data ?? []) : []
  const typed = text.trim().length > 1
  const rows: ({ ask: string } | { e: Entity })[] = typed ? [{ ask: text.trim() }, ...things.map((e) => ({ e }))] : SUGGESTIONS.map((ask) => ({ ask }))

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement
      if ((e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(t.tagName)) || (e.key === 'k' && (e.metaKey || e.ctrlKey))) { e.preventDefault(); input.current?.focus() }
    }
    const down = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false) }
    addEventListener('keydown', key); addEventListener('pointerdown', down)
    return () => { removeEventListener('keydown', key); removeEventListener('pointerdown', down) }
  }, [])

  const choose = (r: (typeof rows)[number]) => {
    setOpen(false); input.current?.blur()
    if ('ask' in r) { setText(r.ask); nav(`/ask${query({ q: r.ask })}`) } else { setText(''); openEntity(r.e.id) }
  }
  return (
    <div ref={box} className="relative w-full max-w-[620px]">
      <form role="search" onSubmit={(e) => { e.preventDefault(); if (rows[at]) choose(rows[at]) }}>
        <UiIcon name="search" className="pointer-events-none absolute top-2.5 left-3 text-mute" />
        <input ref={input} value={text} onChange={(e) => { setText(e.target.value); setAt(0); setOpen(true) }} onFocus={() => { setOpen(true); setAt(0) }}
          onKeyDown={(e) => {
            if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); setAt((at + (e.key === 'ArrowDown' ? 1 : rows.length - 1)) % rows.length) }
            if (e.key === 'Escape') { setOpen(false); input.current?.blur() }
            if (e.key === 'Tab') setOpen(false)
          }}
          role="combobox" aria-expanded={open} aria-controls={id} aria-activedescendant={open ? `${id}-${at}` : undefined} aria-label="Ask a question or search" autoComplete="off" spellCheck={false} enterKeyHint="search"
          placeholder={desktop ? 'Ask about a country, product, group or incident' : 'Ask or search'} className="h-10 w-full rounded-[3px] border border-rule bg-surface pr-9 pl-10 text-[16px] text-ink placeholder:text-mute hover:border-mute/60 focus:border-accent focus:outline-none lg:text-[15px]" />
        {!text && <kbd className="pointer-events-none absolute top-2.5 right-3 hidden font-mono text-[13px] text-mute lg:block">/</kbd>}
        {text && <button type="button" aria-label="Clear" onClick={() => { setText(''); input.current?.focus() }} className="absolute top-1 right-1 grid size-8 place-items-center text-mute hover:text-ink"><UiIcon name="close" className="size-4" /></button>}
      </form>
      {open && (
        <ul id={id} role="listbox" aria-label="Suggestions" className="animate-rise absolute inset-x-0 top-12 z-50 border border-rule bg-surface py-1.5 shadow-2xl shadow-black/60">
          {rows.map((r, i) => (
            <li key={'ask' in r ? r.ask : r.e.id} id={`${id}-${i}`} role="option" aria-selected={i === at} onPointerEnter={() => setAt(i)} onClick={() => choose(r)} className={cn('flex cursor-pointer items-center gap-3 px-3 py-2', i === at && 'bg-raised')}>
              {'ask' in r ? <><UiIcon name="search" className="text-mute" /><span className="truncate">{typed ? <>Ask “{r.ask}”</> : r.ask}</span></> : <><TypeGlyph type={r.e.type} className="text-mute" /><span className="min-w-0 flex-1 truncate">{shortName(r.e)}</span><span className="shrink-0 text-[13px] text-mute">{r.e.synthetic ? 'Invented' : TYPE[r.e.type].one}{['incident', 'advisory'].includes(r.e.type) && `, ${entityDate(r.e, 'short')}`}</span></>}
            </li>
          ))}
          {typed && hits.isFetched && !hits.isFetching && !things.length && <li className="px-3 py-2 text-[14px] text-mute">No record has this name. You can still ask.</li>}
        </ul>
      )}
    </div>
  )
}
