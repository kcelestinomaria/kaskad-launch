import { PRO_FEATURES, type ProFeature } from '@kaskad/shared-types'
import { useMutation, useQuery } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { Link, useParams } from 'react-router-dom'
import { z } from 'zod'
import { NotFound } from '@/app/shell'
import { UiIcon } from '@/components/glyphs'
import { SignIn } from '@/components/sign-in'
import { Button } from '@/components/ui/button'
import { Input, Select, Textarea } from '@/components/ui/field'
import { useTitle } from '@/hooks'
import { accountQuery, sendCode } from '@/lib/account'
import { send } from '@/lib/api'
import { PRO, ProTag } from './features'

const QUESTIONS = [
  { key: 'role', label: 'What describes you best?', options: [['it', 'I look after IT'], ['security', 'I work in security'], ['msp', 'I run IT for other companies'], ['journalist', 'Journalist'], ['researcher', 'Researcher or teacher'], ['student', 'Student'], ['other', 'Something else']] },
  { key: 'size', label: 'How many people work where you do?', options: [['1', 'Just me'], ['2-10', '2 to 10'], ['11-50', '11 to 50'], ['51-250', '51 to 250'], ['251+', 'More than 250']] },
  { key: 'frequency', label: 'How often would you need this?', options: [['daily', 'Every day'], ['weekly', 'Every week'], ['monthly', 'Every month'], ['rarely', 'Less often']] },
  { key: 'budget', label: 'What would you pay for it each month?', options: [['0', 'Nothing, I would only use it free'], ['1-9', 'Under $10'], ['10-29', '$10 to $29'], ['30-99', '$30 to $99'], ['100+', '$100 or more'], ['employer', 'My employer would decide']] },
] as const
type Picks = Partial<Record<(typeof QUESTIONS)[number]['key'], string>>

export default function Pro() {
  const { feature } = useParams()
  if (!feature) return <Plans />
  return feature in PRO ? <Feature key={feature} id={feature as ProFeature} /> : <NotFound />
}

const Page = ({ children }: { children: ReactNode }) => <div className="h-full overflow-y-auto px-5 pt-7 pb-24 lg:px-10"><div className="mx-auto max-w-[900px]">{children}</div></div>

function Plans() {
  useTitle('Pro')
  return (
    <Page><h1 className="text-lead font-semibold">KASKAD Pro</h1><p className="mt-1.5 mb-8 max-w-xl text-soft">None of this is built yet. Tell us what you need and the most wanted comes first. What you can use today stays free.</p>
      <ul className="divide-y divide-rule border-y border-rule">{PRO_FEATURES.map((f) => <li key={f}><Link to={`/pro/${f}`} className="group block py-4"><span className="block text-[17px] font-medium group-hover:text-accent">{PRO[f].title}</span><span className="text-mute">{PRO[f].line}</span></Link></li>)}</ul></Page>
  )
}

function Feature({ id }: { id: ProFeature }) {
  const f = PRO[id], account = useQuery(accountQuery), me = account.data?.email ?? null
  useTitle(f.title)
  const [done, setDone] = useState<{ email: string; confirmed: boolean; codeSent: boolean } | null>(null)
  const joined = account.data?.waitlist.includes(id)
  return (
    <Page>
      <Link to="/pro" className="mb-4 flex w-fit items-center gap-2 text-[14px] text-mute hover:text-ink"><UiIcon name="back" className="size-4" />All Pro features</Link>
      <div className="flex items-center gap-3"><h1 className="text-lead font-semibold">{f.title}</h1><ProTag /></div>
      <p className="mt-1.5 max-w-xl text-[17px] text-soft">{f.line}</p>
      <div className="mt-8 grid gap-10 border-t border-rule pt-8 md:grid-cols-[2fr_3fr]">
        <section><h2 className="mb-3 text-lg font-semibold">What it will do</h2><ul className="space-y-2.5 text-soft">{f.does.map((d) => <li key={d} className="flex gap-2.5"><UiIcon name="check" className="mt-1 size-4 text-mute" />{d}</li>)}</ul>
          <p className="mt-5 text-mute">It is not built yet. Your answers decide whether it will be.</p></section>
        <section aria-live="polite">
          {joined || done?.confirmed ? <Joined /> : done ? (
            <><h2 className="mb-1 text-lg font-semibold">Your answers are saved</h2>{done.codeSent ? <><p className="mb-5 text-soft">One last step: confirm your email, so we know we can reach you.</p><SignIn sentTo={done.email} onDone={() => setDone({ ...done, confirmed: true })} /></> : <p className="text-soft">We will write to {done.email} when there is something to try.</p>}</>
          ) : <Form key={me} id={id} ask={f.ask} me={me} authUrl={account.data?.authUrl ?? null} onDone={setDone} />}
        </section>
      </div>
    </Page>
  )
}

const Joined = () => (
  <><h2 className="mb-1 text-lg font-semibold">You are on the waitlist</h2><p className="text-soft">We will email you when it is ready to try, and only about KASKAD Pro. You can leave at any time from <Link className="quiet-link" to="/account">your account</Link>.</p><Button className="mt-5" asChild><Link to="/pro">See the other features</Link></Button></>
)

function Form({ id, ask, me, authUrl, onDone }: { id: ProFeature; ask: string; me: string | null; authUrl: string | null; onDone: (d: { email: string; confirmed: boolean; codeSent: boolean }) => void }) {
  const [email, setEmail] = useState(me ?? ''), [picks, setPicks] = useState<Picks>({}), [story, setStory] = useState(''), [call, setCall] = useState(false), [contact, setContact] = useState(''), [consent, setConsent] = useState(false), [website, setWebsite] = useState('')
  const join = useMutation({
    mutationFn: async () => {
      const to = email.trim().toLowerCase()
      const { confirmed } = await send(z.object({ confirmed: z.boolean() }), 'POST', '/waitlist', { email: to, feature: id, ...picks, story, call, contact, consent, website })
      // The answers are safe by now. If the code cannot be sent, that must not look like a failure to join.
      const codeSent = !confirmed && !!authUrl && await sendCode(authUrl, to).then(() => true, () => false)
      return { email: to, confirmed, codeSent }
    },
    onSuccess: onDone,
  })
  return (
    <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); join.mutate() }}>
      <div><h2 className="text-lg font-semibold">Join the waitlist</h2><p className="text-mute">Takes about a minute.</p></div>
      <label className="block"><span className="mb-1 block text-soft">Email</span><Input type="email" required maxLength={254} autoComplete="email" readOnly={!!me} value={email} onChange={(e) => setEmail(e.target.value)} className={me ? 'text-mute' : undefined} /></label>
      {QUESTIONS.map((q) => (
        <label key={q.key} className="block"><span className="mb-1 block text-soft">{q.label}</span>
          <Select required wrap="w-full" className="h-10" value={picks[q.key] ?? ''} onChange={(e) => setPicks({ ...picks, [q.key]: e.target.value })}><option value="" disabled>Choose one</option>{q.options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select></label>
      ))}
      <label className="block"><span className="mb-1 block text-soft">{ask} <span className="text-mute">(optional, but it helps us most)</span></span><Textarea maxLength={2000} value={story} onChange={(e) => setStory(e.target.value)} /></label>
      <label className="flex gap-3 text-soft"><input type="checkbox" className="mt-1 size-4 shrink-0 accent-[#72b7ff]" checked={call} onChange={(e) => setCall(e.target.checked)} />I am open to a 15-minute call about this</label>
      {call && <label className="block"><span className="mb-1 block text-soft">Another way to reach you <span className="text-mute">(optional: phone, WhatsApp or LinkedIn)</span></span><Input maxLength={200} value={contact} onChange={(e) => setContact(e.target.value)} /></label>}
      <div className="hidden" aria-hidden><label>Website<input tabIndex={-1} autoComplete="off" value={website} onChange={(e) => setWebsite(e.target.value)} /></label></div>
      <label className="flex gap-3 text-soft"><input type="checkbox" required className="mt-1 size-4 shrink-0 accent-[#72b7ff]" checked={consent} onChange={(e) => setConsent(e.target.checked)} /><span>Store my answers and contact me about KASKAD Pro. <span className="text-mute">They are used for nothing else, and you can delete them from your account page.</span></span></label>
      {join.error && <p role="alert" className="text-crit">{join.error.message}</p>}
      <Button type="submit" variant="solid" disabled={join.isPending}>{join.isPending ? 'Joining' : 'Join the waitlist'}</Button>
    </form>
  )
}
