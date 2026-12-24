import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigation, useRouteError } from 'react-router-dom'
import { GLYPH, Mark, StateLine, UiIcon } from '@/components/glyphs'
import { Inspector } from '@/components/inspector'
import { SearchBar } from '@/components/search'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Select } from '@/components/ui/field'
import { ProTag } from '@/features/pro/features'
import { useRegion } from '@/hooks'
import { accountQuery } from '@/lib/account'
import { cn } from '@/lib/cn'
import { PLACES } from '@/lib/region'
import { STATE, STATES } from '@/lib/words'

const NAV = [
  { to: '/', label: 'Overview', d: GLYPH.country, hint: 'What is happening' }, { to: '/intelligence', label: 'Intelligence', ui: 'graph', hint: 'How things connect' },
  { to: '/exposure', label: 'Exposure', d: GLYPH.vulnerability, hint: 'Flaws used in attacks' }, { to: '/infrastructure', label: 'Infrastructure', d: GLYPH.infrastructure, hint: 'Who makes what' },
  { to: '/scenarios', label: 'Scenarios', ui: 'cascade', hint: 'What if something fails' }, { to: '/investigations', label: 'Investigations', ui: 'case', hint: 'Your private work' },
  { to: '/reports', label: 'Reports', ui: 'report', hint: 'Saved and shareable' }, { to: '/pro/watchlist', label: 'Watchlist', ui: 'bell', hint: 'Alerts for what you use', pro: true }, { to: '/sources', label: 'Sources', ui: 'sources', hint: 'Where data comes from' },
] as const
type Item = (typeof NAV)[number]
const NavIcon = ({ n, className }: { n: Item; className?: string }) => 'ui' in n ? <UiIcon name={n.ui} className={className} /> : <svg viewBox="0 0 24 24" className={cn('size-5', className)} fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden><path d={n.d} /></svg>

/** Servers without accounts have no Pro features to point to. */
function useNav() {
  const enabled = useQuery(accountQuery).data?.enabled
  return NAV.filter((n) => !('pro' in n) || enabled)
}
const name = (n: Item) => 'pro' in n ? <span className="flex items-center gap-1">{n.label}<ProTag /></span> : n.label

function Rail() {
  const items = useNav()
  return (
    <nav aria-label="Main" className="no-print hidden w-[104px] shrink-0 flex-col border-r border-rule lg:flex">
      <Link to="/" aria-label="KASKAD, overview" className="flex h-16 items-center justify-center text-ink"><Mark className="h-6" /></Link>
      <ul className="flex flex-1 flex-col [&>li:last-child]:mt-auto">
        {items.map((n) => (
          <li key={n.to} className="max-h-[62px] min-h-[46px] flex-1"><NavLink to={n.to} end={n.to === '/'} title={n.hint}
            className={({ isActive }) => cn('relative flex h-full flex-col items-center justify-center gap-1 text-[12px] transition-colors', isActive ? 'text-ink before:absolute before:inset-y-2.5 before:left-0 before:w-[2px] before:bg-ink' : 'text-mute hover:text-ink')}>
            <NavIcon n={n} />{name(n)}</NavLink></li>
        ))}
      </ul>
    </nav>
  )
}

function BottomBar() {
  const [more, setMore] = useState(false)
  const { pathname } = useLocation()
  useEffect(() => setMore(false), [pathname])
  const items = useNav(), main = items.filter((n) => ['/', '/intelligence', '/exposure', '/scenarios'].includes(n.to)), rest = items.filter((n) => !main.includes(n))
  const cls = 'flex h-14 flex-1 flex-col items-center justify-center gap-0.5 text-[11px]'
  return (
    <nav aria-label="Main" className="no-print fixed inset-x-0 bottom-0 z-40 border-t border-rule bg-ground pb-[env(safe-area-inset-bottom)] lg:hidden">
      {more && <ul className="animate-rise grid grid-cols-2 border-b border-rule">{rest.map((n) => <li key={n.to}><NavLink to={n.to} className="flex h-14 items-center gap-3 px-5"><NavIcon n={n} />{name(n)}</NavLink></li>)}</ul>}
      <div className="flex">{main.map((n) => <NavLink key={n.to} to={n.to} end={n.to === '/'} className={({ isActive }) => cn(cls, isActive ? 'text-ink' : 'text-mute')}><NavIcon n={n} />{n.label}</NavLink>)}
        <button type="button" aria-expanded={more} onClick={() => setMore(!more)} className={cn(cls, more || rest.some((n) => pathname.startsWith(n.to)) ? 'text-ink' : 'text-mute')}><UiIcon name="more" />More</button></div>
    </nav>
  )
}

/** The key to the line grammar, one click from anywhere. */
export function LineKey() {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} className="flex h-10 items-center gap-2.5 rounded-[3px] px-2 text-[14px] text-mute transition-colors hover:text-ink" aria-label="How to read the lines">
        <span className="flex flex-col gap-[3px]" aria-hidden>{STATES.map((s) => <StateLine key={s} state={s} className="h-[4px]" />)}</span><span className="hidden whitespace-nowrap 2xl:inline">How to read the lines</span>
      </button>
      <Dialog open={open} onOpenChange={setOpen} title="How to read the lines" description="A line’s style tells you how certain something is. It means the same in text, on the graph and in scenarios.">
        <dl className="divide-y divide-rule border-y border-rule">{STATES.map((s) => (
          <div key={s} className="grid grid-cols-[56px_1fr] items-start py-3"><StateLine state={s} className="mt-2.5 scale-125 origin-left" /><div><dt className={cn('state-line w-fit font-medium', `state-${s}`)}>{STATE[s].name}</dt><dd className="mt-0.5 text-mute">{STATE[s].meaning}</dd></div></div>))}</dl>
        <p className="mt-4 text-mute">In lists, each upright stroke is one source. More strokes mean more documents behind it.</p>
      </Dialog>
    </>
  )
}

function Region() {
  const [iso, set] = useRegion()
  return (
    <label className="hidden items-center gap-2 text-[14px] text-mute md:flex"><span className="sr-only whitespace-nowrap 2xl:not-sr-only">Near you</span>
      <Select wrap="w-40" value={iso ?? ''} onChange={(e) => set(e.target.value)} title="Guessed from your device’s time zone. Nothing is looked up online.">
        <option value="">Anywhere</option>{PLACES.map((p) => <option key={p.iso} value={p.iso}>{p.name}</option>)}
      </Select></label>
  )
}

function AccountLink() {
  const a = useQuery(accountQuery).data
  if (!a?.enabled) return null
  return <Link to="/account" title={a.email ?? undefined} aria-label={a.email ? `Account, ${a.email}` : 'Sign in'} className="flex h-10 shrink-0 items-center gap-2 rounded-[3px] px-2 text-[14px] text-mute transition-colors hover:text-ink"><UiIcon name="user" /><span className="hidden sm:inline">{a.email ? 'Account' : 'Sign in'}</span></Link>
}

export function Shell() {
  const nav = useNavigation()
  return (
    <div className="print-flow flex h-dvh overflow-hidden">
      <a href="#main" className="sr-only z-50 bg-ink px-4 py-2 text-ground focus:not-sr-only focus:fixed focus:top-2 focus:left-2">Skip to content</a>
      <Rail />
      <div className="print-flow flex min-w-0 flex-1 flex-col">
        <header className="no-print relative z-20 flex h-16 shrink-0 items-center gap-3 border-b border-rule px-3 lg:px-6">
          <Link to="/" aria-label="KASKAD, overview" className="px-1 lg:hidden"><Mark className="h-5" /></Link>
          <SearchBar /><div className="ml-auto flex items-center gap-2 lg:gap-4"><LineKey /><Region /><AccountLink /></div>
          {nav.state !== 'idle' && <div className="etching absolute inset-x-0 -bottom-px h-[2px]" aria-hidden />}
        </header>
        <div className="print-flow flex min-h-0 flex-1"><main id="main" tabIndex={-1} className="print-flow relative min-w-0 flex-1 overflow-hidden outline-none"><Outlet /></main><Inspector /></div>
      </div>
      <BottomBar />
    </div>
  )
}

export function NotFound({ crash }: { crash?: boolean }) {
  const error = useRouteError()
  if (crash) console.error(error)
  return <div className="flex h-full min-h-[60dvh] flex-col justify-center gap-3 px-8 lg:px-16"><h1 className="text-lead font-semibold">{crash ? 'This page stopped working' : 'There is no page here'}</h1><p className="max-w-md text-mute">{crash ? 'Reload to try again. Your investigations are safe on the server.' : 'The address may be mistyped, or the page may have moved.'}</p><div className="mt-2 flex gap-3">{crash && <Button variant="solid" onClick={() => location.reload()}>Reload</Button>}<Button asChild><a href="/">Go to the overview</a></Button></div></div>
}
