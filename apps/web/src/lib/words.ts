import type { Entity, EntityType, Evidence, State } from '@kaskad/shared-types'

export const STATES: State[] = ['observed', 'reported', 'inferred', 'hypothetical']
export const STATE: Record<State, { name: string; meaning: string }> = {
  observed: { name: 'Observed', meaning: 'Recorded directly by an official or technical source.' },
  reported: { name: 'Reported', meaning: 'Stated by researchers or the press. Not checked by KASKAD.' },
  inferred: { name: 'Inferred', meaning: 'Worked out from the text or a pattern. Could be wrong.' },
  hypothetical: { name: 'Hypothetical', meaning: 'Part of a thought experiment. Has not happened.' },
}

export const TYPE: Record<EntityType, { one: string; many: string }> = {
  incident: { one: 'Incident', many: 'Incidents' }, vulnerability: { one: 'Security flaw', many: 'Security flaws' }, software: { one: 'Software', many: 'Software' },
  advisory: { one: 'Official warning', many: 'Official warnings' }, threat_actor: { one: 'Attack group', many: 'Attack groups' }, campaign: { one: 'Attack campaign', many: 'Campaigns' },
  malware: { one: 'Malicious software', many: 'Malicious software' }, technology: { one: 'Tool', many: 'Tools' }, technique: { one: 'Attack method', many: 'Attack methods' },
  organisation: { one: 'Organisation', many: 'Organisations' }, country: { one: 'Country', many: 'Countries' }, sector: { one: 'Sector', many: 'Sectors' },
  infrastructure: { one: 'Infrastructure', many: 'Infrastructure' }, ip_address: { one: 'Internet address', many: 'Internet addresses' }, domain: { one: 'Web domain', many: 'Web domains' },
  certificate: { one: 'Certificate', many: 'Certificates' },
}

/** [read from source to target, read from target to source] */
export const LINK: Record<string, [string, string]> = {
  affects: ['affects', 'is affected by'], exploits: ['has exploited', 'has been exploited by'], uses: ['uses', 'is used by'], targets: ['affected', 'was named in'],
  associated_with: ['is linked to', 'is linked to'], depends_on: ['relies on', 'is relied on by'], supplied_by: ['is made by', 'makes'], operates_in: ['operates in', 'is home to'],
  related_to: ['is related to', 'is related to'], observed_in: ['was observed in', 'is where this was observed:'], communicates_with: ['communicates with', 'communicates with'], resolves_to: ['resolves to', 'is the address of'],
}

export const KIND: Record<string, string> = { intrusion: 'Break-in', disruption: 'Disruption', 'data theft': 'Data theft', 'data leak': 'Data leak', ransomware: 'Ransomware' }

export const EVIDENCE: Record<Evidence['evidenceType'], string> = {
  official_advisory: 'Official warning', government_report: 'Government publication', security_research: 'Security research', news_report: 'Press report', technical_record: 'Technical record',
}
export const evidenceState = (e: Evidence): State => (e.sourceId === 'first-epss' ? 'inferred' : e.verification === 'verified' ? 'observed' : 'reported')

export function confidenceWord(c: number): string {
  return c >= 0.9 ? 'Very high' : c >= 0.75 ? 'High' : c >= 0.55 ? 'Moderate' : c >= 0.4 ? 'Low' : 'Very low'
}

const LANG = new Intl.DisplayNames(['en'], { type: 'language' })
export const language = (code: string) => LANG.of(code) ?? code

/** The interface is in English, with the reader's own date order where their browser is set to a kind of English. */
export const LOCALE = typeof navigator !== 'undefined' && navigator.language.startsWith('en') ? navigator.language : 'en-GB'

type When = string | number | Date | null | undefined
export function date(d: When, style: 'long' | 'short' = 'long'): string {
  if (!d) return 'Undated'
  const at = new Date(d)
  // A bare date is stored as midnight UTC. Shown in local time it would slip to the day before anywhere in the Americas.
  const timeZone = at.getTime() % 864e5 === 0 ? 'UTC' : undefined
  return new Intl.DateTimeFormat(LOCALE, { day: 'numeric', ...(style === 'long' ? { month: 'long', year: 'numeric' } : { month: 'short' }), timeZone }).format(at)
}
export function entityDate(e: Entity, style: 'long' | 'short' = 'long'): string {
  if (!e.firstSeen) return 'Undated'
  if (e.meta.date_precision === 'year') return String(new Date(e.firstSeen).getUTCFullYear())
  const old = Date.now() - +new Date(e.firstSeen) > 300 * 864e5
  return date(e.firstSeen, old ? 'long' : style)
}
export function ago(d: When, now = Date.now()): string {
  if (!d) return 'never'
  const s = (+new Date(d) - now) / 1000
  const rtf = new Intl.RelativeTimeFormat('en', { numeric: 'auto' })
  for (const [unit, size] of [['day', 86400], ['hour', 3600], ['minute', 60]] as const) if (Math.abs(s) >= size) return rtf.format(Math.round(s / size), unit)
  return 'just now'
}
export const count = (n: number) => n.toLocaleString('en')
export const plural = (n: number, one: string, many = `${one}s`) => `${count(n)} ${n === 1 ? one : many}`
export const host = (url: string) => { try { return new URL(url).hostname.replace(/^www\./, '') } catch { return url } }

/** Flaws carry long formal names; readers recognise the product. */
export function shortName(e: Entity): string {
  if (e.type !== 'vulnerability') return e.name
  const p = String(e.meta.product ?? ''), v = String(e.meta.vendor ?? '')
  if (!p || p.toLowerCase().startsWith('multiple')) return e.name.replace(/ Vulnerability$/, '')
  const first = p.length > 40 ? p.split(/ and |,/)[0] : p
  return first.toLowerCase().startsWith(v.toLowerCase()) ? first : `${v} ${first}`
}
