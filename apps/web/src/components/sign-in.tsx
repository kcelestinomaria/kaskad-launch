import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { accountQuery, enterCode, sendCode } from '@/lib/account'
import { Etching, Problem } from './feedback'
import { Button } from './ui/button'
import { Dialog } from './ui/dialog'
import { Input } from './ui/field'

/** An email address, then the six digits sent to it. Given an address, it starts at the digits. */
export function SignIn({ sentTo, onDone }: { sentTo?: string; onDone?: () => void }) {
  const qc = useQueryClient(), account = useQuery(accountQuery), url = account.data?.authUrl ?? ''
  const [email, setEmail] = useState(sentTo ?? ''), [code, setCode] = useState(''), [asked, setAsked] = useState(!!sentTo)
  const ask = useMutation({ mutationFn: () => sendCode(url, email.trim().toLowerCase()), onSuccess: () => { setAsked(true); setCode('') } })
  const enter = useMutation({
    mutationFn: (digits: string) => enterCode(url, email.trim().toLowerCase(), digits),
    onSuccess: async () => { qc.removeQueries({ queryKey: ['investigations'] }); qc.removeQueries({ queryKey: ['reports'] }); await qc.invalidateQueries({ queryKey: ['account'] }); onDone?.() },
  })
  const type = (v: string) => { const digits = v.replace(/\D/g, '').slice(0, 6); setCode(digits); if (digits.length === 6 && !enter.isPending) enter.mutate(digits) }
  const failed = enter.error ?? ask.error
  if (!asked) return (
    <form className="max-w-sm space-y-3" onSubmit={(e) => { e.preventDefault(); ask.mutate() }}>
      <label className="block"><span className="mb-1 block text-mute">Email</span><Input type="email" required maxLength={254} autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} /></label>
      {failed && <p role="alert" className="text-crit">{failed.message}</p>}
      <Button type="submit" variant="solid" disabled={ask.isPending || !url}>{ask.isPending ? 'Sending' : 'Email me a code'}</Button>
      <p className="text-[14px] text-mute">There is no password. If you are new, the code creates your account.</p>
    </form>
  )
  return (
    <form className="max-w-sm space-y-3" onSubmit={(e) => { e.preventDefault(); if (code.length === 6) enter.mutate(code) }}>
      <label className="block"><span className="mb-1 block text-mute">Enter the 6-digit code sent to <span className="text-ink">{email}</span></span>
        <Input autoFocus inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" value={code} onChange={(e) => type(e.target.value)} className="w-40 text-lg tracking-[0.3em]" /></label>
      {failed && <p role="alert" className="text-crit">{failed.message}</p>}
      <div className="flex flex-wrap gap-2"><Button type="submit" variant="solid" disabled={enter.isPending || code.length !== 6}>{enter.isPending ? 'Checking' : 'Continue'}</Button>
        <Button variant="ghost" disabled={ask.isPending || !url} onClick={() => { enter.reset(); ask.mutate() }}>{ask.isPending ? 'Sending' : 'Send a new code'}</Button>
        {!sentTo && <Button variant="ghost" onClick={() => { setAsked(false); enter.reset(); ask.reset() }}>Change email</Button>}</div>
      <p className="text-[14px] text-mute">It can take a minute and lasts 5 minutes. Check your spam folder if it does not arrive.</p>
    </form>
  )
}

/** Shows a private page to its owner and a sign-in to everyone else. A server without accounts shows it to all, as before. */
export function Private({ title, why, children }: { title: string; why: string; children: ReactNode }) {
  const q = useQuery(accountQuery)
  if (q.isPending) return <Etching className="max-w-lg p-10" />
  if (q.error) return <div className="p-10"><Problem error={q.error} retry={() => void q.refetch()} /></div>
  if (!q.data.enabled || q.data.email) return children
  return (
    <div className="h-full overflow-y-auto px-5 pt-7 pb-24 lg:px-10"><div className="mx-auto max-w-[900px]">
      <h1 className="text-lead font-semibold">{title}</h1><p className="mt-1.5 mb-8 max-w-xl text-soft">{why}</p>
      <section className="border-t border-rule pt-8"><h2 className="mb-1 text-lg font-semibold">Sign in with your email</h2><p className="mb-5 text-mute">It is free, and your work opens on any device you sign in on.</p><SignIn /></section>
    </div></div>
  )
}

/** For a button that saves something: runs it, or asks the visitor to sign in first and then runs it. */
export function useSignedIn(): [(then: () => void) => void, ReactNode] {
  const q = useQuery(accountQuery), [then, setThen] = useState<(() => void) | null>(null)
  const guard = (f: () => void) => (q.data?.enabled && !q.data.email ? setThen(() => f) : f())
  return [guard, <Dialog key="sign-in" open={!!then} onOpenChange={(o) => { if (!o) setThen(null) }} title="Sign in to save this" description="Saved work is private to your account."><SignIn onDone={() => { then?.(); setThen(null) }} /></Dialog>]
}
