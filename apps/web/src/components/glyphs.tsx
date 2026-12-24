import type { EntityType, State } from '@kaskad/shared-types'
import { cn } from '@/lib/cn'

/** One drawn sign per kind of thing. The graph uses the same paths. */
export const GLYPH: Record<EntityType, string> = {
  vulnerability: 'M3 12h6l3-7M21 12h-6l-3 7M10.5 10.5l3 3',
  software: 'M4 5h16v14H4zM4 9.5h16M8 14h5',
  incident: 'M12 3v5.5M12 15.500V21M3 12h5.500M15.5 12H21M5.6 5.600l3.2 3.200M15.2 15.200l3.2 3.200M18.4 5.600l-3.2 3.200M8.8 15.200l-3.2 3.2',
  advisory: 'M6 21V4M6 4.500h12l-3 4 3 4H6',
  threat_actor: 'M5 20c0-9 2-15.5 7-15.500S19 11 19 20M9 13h1.500M13.5 13H15',
  malware: 'M12 7.500a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9M12 3v4.500M12 16.500V21M3 12h4.500M16.5 12H21',
  campaign: 'M3 17l5-10 4 10 4-10 5 10',
  organisation: 'M5 20V7l7-3 7 3v13M3 20h18M10 20v-5h4v5M9 10.500h6',
  country: 'M12 3.500a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17M3.5 12h17M12 3.500c-5 5-5 12 0 17c5-5 5-12 0-17',
  sector: 'M5 20v-8M9.7 20V5M14.3 20v-9M19 20V8',
  infrastructure: 'M4 20h16M7 20V9M17 20V9M4 9h16M12 9V4M8.5 4h7',
  technology: 'M5 19L14 10M12.5 5.500a4.2 4.2 0 0 0 6 6L15.5 11.5 12.7 8.500z',
  technique: 'M4 19h5v-5h5V9h5V4',
  ip_address: 'M4 8h16M4 16h16M9 4v16M15 4v16',
  domain: 'M4 8h16M4 16h16M9 4v16M15 4v16',
  certificate: 'M5 4h14v11H5zM9 19l3-2 3 2v-4H9z',
}

const Icon = ({ d, className, w = 1.6 }: { d: string; className?: string; w?: number }) => (
  <svg viewBox="0 0 24 24" className={cn('size-5 shrink-0', className)} fill="none" stroke="currentColor" strokeWidth={w} strokeLinejoin="round" aria-hidden><path d={d} /></svg>
)
export const TypeGlyph = ({ type, className }: { type: EntityType; className?: string }) => <Icon d={GLYPH[type]} className={className} />

const UI = {
  user: 'M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8M4.5 20.500c0-9 15-9 15 0', bell: 'M6 17V11a6 6 0 0 1 12 0v6M4 17h16M10 20.500h4',
  search: 'M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13M15.2 15.200L20.5 20.5', close: 'M5.5 5.500l13 13M18.5 5.500l-13 13', out: 'M8 5h11v11M19 5L5 19', back: 'M20 12H5M11 5.500L4.5 12l6.5 6.5',
  graph: 'M6 7.500a2.5 2.5 0 1 0 0-.010M18 5.500a2 2 0 1 0 0-.010M15 19a2.5 2.5 0 1 0 0-.010M8.2 8.500l5.3 8M8.5 6.700L16 5.7', case: 'M4 5h7l2 2.500h7V19H4zM8 13h8', report: 'M6 3.500h9l4 4V20.500H6zM9.5 11h6M9.5 15h6',
  cascade: 'M4 4v4M8 4v7.500M12 4v11M16 4v13.500M20 4v16', sources: 'M4 7h16M4 12h16M4 17h10', plus: 'M12 5v14M5 12h14', check: 'M4.5 12.500l5 5L19.5 7', more: 'M5 12h.01M12 12h.01M19 12h.01', down: 'M6 9.500l6 6 6-6',
}
export const UiIcon = ({ name, className }: { name: keyof typeof UI; className?: string }) => <Icon d={UI[name]} className={className} w={name === 'more' ? 2.6 : 1.6} />

export const Mark = ({ className }: { className?: string }) => (
  <svg viewBox="0 0 26 24" className={className} stroke="currentColor" strokeWidth="2.4" aria-hidden><path d="M3 2v5M8 2v9M13 2v13M18 2v16.500M23 2v20" /></svg>
)

/** A sample of the line grammar. */
export function StateLine({ state, className, vertical }: { state: State; className?: string; vertical?: boolean }) {
  const dash = { observed: undefined, reported: '6 3.5', inferred: '0.1 4', hypothetical: undefined }[state]
  const [w, h] = vertical ? [6, 28] : [28, 6]
  const line = (o: number) => (vertical ? <line x1={3 + o} x2={3 + o} y1="1" y2="27" /> : <line y1={3 + o} y2={3 + o} x1="1" x2="27" />)
  return (
    <svg viewBox={`0 0 ${w} ${h}`} width={w} height={h} className={cn('shrink-0', className)} stroke="currentColor" strokeWidth={state === 'inferred' ? 2.2 : state === 'hypothetical' ? 1 : 1.7}
      strokeDasharray={dash} strokeLinecap={state === 'inferred' ? 'round' : 'butt'} aria-hidden>
      {state === 'hypothetical' ? <>{line(-1.5)}{line(1.5)}</> : line(0)}
    </svg>
  )
}

/** One stroke per source: the more strokes, the more independent documents stand behind a line. */
export function Tally({ n, state, className }: { n: number; state: State; className?: string }) {
  const shown = Math.min(n, 7)
  const dash = { observed: undefined, reported: '5 2.5', inferred: '0.1 3.6', hypothetical: '2 2' }[state]
  return (
    <svg viewBox="0 0 30 22" width="30" height="22" className={cn('shrink-0', className)} stroke="currentColor" strokeWidth="1.8" strokeLinecap={state === 'inferred' ? 'round' : 'butt'} role="img"
      aria-label={`${n} source${n === 1 ? '' : 's'}`}>
      {Array.from({ length: shown }, (_, i) => <line key={i} x1={2 + i * 4.2} x2={2 + i * 4.2} y1="1" y2={21 - (shown - 1 - i) * (shown > 1 ? 1.5 : 0)} strokeDasharray={dash} />)}
    </svg>
  )
}
