import { Entity } from '@kaskad/shared-types'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { get, query, request, workspaceKey } from '@/lib/api'
import { enterCode, sendCode } from '@/lib/account'
import { PLACES, guessRegion, place } from '@/lib/region'
import { ago, confidenceWord, date, entityDate, evidenceState, plural, shortName } from '@/lib/words'

const entity = (o: object) => ({ id: '1', type: 'incident', name: 'X', description: null, aliases: [], firstSeen: null, lastUpdated: null, verification: 'reported', synthetic: false, meta: {}, ...o }) as Entity
afterEach(() => vi.unstubAllGlobals())

describe('region', () => {
  it.each([['America/New_York', 'US'], ['America/Los_Angeles', 'US'], ['Europe/Stockholm', 'SE'], ['Asia/Calcutta', 'IN'], ['Africa/Lagos', 'NG'], ['Australia/Sydney', 'AU'], ['America/Sao_Paulo', 'BR'], ['Asia/Tokyo', 'JP']])('reads %s as %s', (tz, iso) => { expect(guessRegion(tz)).toBe(iso); expect(place(iso)).toBeTruthy() })
  it('admits when it cannot tell', () => expect(guessRegion('Etc/UTC')).toBeNull())
  it('covers the world', () => expect(PLACES.length).toBeGreaterThan(190))
})

describe('dates', () => {
  // The suite runs with TZ=America/Los_Angeles (see vite.config.ts).
  it('does not move a bare date to the day before in the Americas', () => expect(date('2026-12-18T00:00:00Z')).toContain('18'))
  it('shows a real moment in local time', () => expect(date('2026-12-18T03:00:00Z')).toContain('17'))
  it('shows only the year when only the year is known', () => expect(entityDate(entity({ firstSeen: '2019-01-01T00:00:00Z', meta: { date_precision: 'year' } }))).toBe('2019'))
  it('never invents a date', () => expect(date(null)).toBe('Undated'))
  it('speaks in plain intervals', () => { const now = Date.parse('2026-12-22T12:00:00Z'); expect(ago('2026-12-22T11:59:50Z', now)).toBe('just now'); expect(ago('2026-12-21T11:00:00Z', now)).toBe('yesterday') })
})

describe('words', () => {
  it('names a flaw by its product', () => {
    expect(shortName(entity({ type: 'vulnerability', name: 'Cisco ASA Bug Vulnerability', meta: { vendor: 'Cisco', product: 'ASA' } }))).toBe('Cisco ASA')
    expect(shortName(entity({ type: 'vulnerability', name: 'Many Things Vulnerability', meta: { vendor: 'X', product: 'Multiple Products' } }))).toBe('Many Things')
  })
  it('calls an estimate an inference', () => expect(evidenceState({ sourceId: 'first-epss', verification: 'verified' } as never)).toBe('inferred'))
  it('counts properly', () => { expect(plural(1, 'link')).toBe('1 link'); expect(plural(1200, 'link')).toBe('1,200 links') })
  it('describes confidence', () => expect([0.95, 0.8, 0.6, 0.45, 0.1].map(confidenceWord)).toEqual(['Very high', 'High', 'Moderate', 'Low', 'Very low']))
})

describe('api', () => {
  it('builds queries without empty values', () => expect(query({ a: '', b: null, c: false, d: ['x', 'y'], e: 0 })).toBe('?d=x&d=y&e=0'))
  it('makes one strong key and sends it only to private routes', async () => {
    const f = vi.fn(async (_: string, _i: RequestInit) => new Response('[]')); vi.stubGlobal('fetch', f)
    await request('/world'); await request('/reports')
    expect(f.mock.calls[0][1].headers).not.toHaveProperty('X-Workspace-Key')
    expect((f.mock.calls[1][1].headers as Record<string, string>)['X-Workspace-Key']).toBe(workspaceKey())
    expect(workspaceKey()).toMatch(/^[\w-]{43}$/)
  })
  it('refuses data that breaks the contract', async () => { vi.stubGlobal('fetch', async () => new Response('{"id":1}')); await expect(get(Entity, '/x')).rejects.toThrow() })
  it('explains a server that is down', async () => { vi.stubGlobal('fetch', async () => { throw new TypeError('x') }); await expect(request('/x')).rejects.toThrow('did not answer') })
})

describe('signing in', () => {
  const reply = (body: object, status = 200) => new Response(JSON.stringify(body), { status })
  it('trades the code for a session and brings earlier work along', async () => {
    const f = vi.fn(async (url: string, _i: RequestInit) => url.startsWith('https://auth') ? reply({ token: 'proof', user: {} }) : reply({ email: 'a@example.com', moved: 2 })); vi.stubGlobal('fetch', f)
    const key = workspaceKey()
    expect(await enterCode('https://auth.example', 'a@example.com', '123456')).toEqual({ email: 'a@example.com', moved: 2 })
    expect(f.mock.calls[0][0]).toBe('https://auth.example/sign-in/email-otp'); expect(f.mock.calls[0][1].credentials).toBe('omit')
    expect(f.mock.calls[1][0]).toBe('/api/account/session'); expect((f.mock.calls[1][1].headers as Record<string, string>)['X-Workspace-Key']).toBe(key)
  })
  it('says what went wrong in plain words', async () => {
    vi.stubGlobal('fetch', async () => reply({ code: 'INVALID_OTP' }, 400)); await expect(enterCode('https://a', 'a@b.c', '000000')).rejects.toThrow('not right')
    vi.stubGlobal('fetch', async () => reply({}, 429)); await expect(sendCode('https://a', 'a@b.c')).rejects.toThrow('Wait a minute')
  })
})
