import countries from '@/data/countries.json'
import zones from '@/data/timezones.json'

export interface Place { iso: string; name: string; lat: number; lon: number }
export const PLACES = [...(countries as Place[])].sort((a, b) => a.name.localeCompare(b.name))
const THE = new Set(['US', 'GB', 'NL', 'AE', 'PH', 'DO', 'CF', 'MV', 'BS', 'MH', 'SB', 'CZ', 'GM'])
/** "Sweden", but "the United States". */
export const inPlace = (p: Place) => (THE.has(p.iso) && !p.name.startsWith('The ') && p.name !== 'Czechia' ? `the ${p.name}` : p.name)
export const place = (iso: string | null | undefined) => PLACES.find((c) => c.iso === iso) ?? null

/** Guess the reader's country from the device clock. Nothing is looked up online. */
export function guessRegion(tz = Intl.DateTimeFormat().resolvedOptions().timeZone): string | null {
  const legacy: Record<string, string> = { 'Asia/Calcutta': 'IN', 'Asia/Saigon': 'VN', 'Europe/Kiev': 'UA', 'Asia/Katmandu': 'NP', 'Asia/Rangoon': 'MM' }
  return (zones as Record<string, string>)[tz] ?? legacy[tz] ?? null
}
