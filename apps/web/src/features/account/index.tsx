import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Etching, Problem } from '@/components/feedback'
import { SignIn } from '@/components/sign-in'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { PRO } from '@/features/pro/features'
import { useTitle } from '@/hooks'
import { accountQuery } from '@/lib/account'
import { request } from '@/lib/api'

export default function AccountPage() {
  useTitle('Account')
  const qc = useQueryClient(), q = useQuery(accountQuery), [removing, setRemoving] = useState(false)
  const gone = async () => { setRemoving(false); qc.removeQueries({ queryKey: ['investigations'] }); qc.removeQueries({ queryKey: ['reports'] }); await qc.invalidateQueries({ queryKey: ['account'] }) }
  const out = useMutation({ mutationFn: () => request('/account/session', { method: 'DELETE' }), onSuccess: gone })
  const leave = useMutation({ mutationFn: () => request('/waitlist', { method: 'DELETE' }), onSuccess: gone })
  const remove = useMutation({ mutationFn: () => request('/account', { method: 'DELETE' }), onSuccess: gone })
  const failed = out.error ?? leave.error
  return (
    <div className="h-full overflow-y-auto px-5 pt-7 pb-24 lg:px-10"><div className="mx-auto max-w-[900px]">
      <h1 className="text-lead font-semibold">Account</h1>
      {q.isPending ? <Etching className="mt-8" /> : q.error ? <Problem className="mt-8" error={q.error} retry={() => void q.refetch()} /> : !q.data.enabled ? <p className="mt-2 max-w-xl text-soft">This copy of KASKAD has no accounts. Your private work belongs to this browser.</p> : !q.data.email ? (
        <><p className="mt-1.5 mb-8 max-w-xl text-soft">Sign in to keep investigations and reports. Everything else is open to everyone.</p><SignIn /></>
      ) : (
        <><p className="mt-1.5 text-soft">Signed in as <span className="text-ink">{q.data.email}</span></p>
          <div className="mt-5"><Button disabled={out.isPending} onClick={() => out.mutate()}>Sign out</Button></div>
          <section className="mt-10 border-t border-rule pt-6"><h2 className="text-lg font-semibold">Pro waitlist</h2>
            {q.data.waitlist.length ? <><p className="mt-1 text-soft">You are on the list for {new Intl.ListFormat('en').format(q.data.waitlist.map((f) => PRO[f].title.toLowerCase()))}.</p><Button className="mt-4" disabled={leave.isPending} onClick={() => leave.mutate()}>Leave the waitlist</Button></> : <p className="mt-1 text-soft">You have not joined. <Link className="quiet-link" to="/pro">See what is planned</Link></p>}</section>
          {failed && <p role="alert" className="mt-4 text-crit">{failed.message}</p>}
          <section className="mt-10 border-t border-rule pt-6"><h2 className="text-lg font-semibold">Delete account</h2><p className="mt-1 max-w-xl text-soft">Removes your email, investigations, reports and waitlist answers. It cannot be undone.</p><Button variant="danger" className="mt-4" onClick={() => setRemoving(true)}>Delete account</Button></section>
          <Dialog open={removing} onOpenChange={setRemoving} title="Delete your account?" description="Your investigations and reports go with it. This cannot be undone."><div className="flex gap-3"><Button variant="danger" disabled={remove.isPending} onClick={() => remove.mutate()}>Delete account</Button><Button onClick={() => setRemoving(false)}>Keep it</Button></div>{remove.error && <p role="alert" className="mt-3 text-crit">{remove.error.message}</p>}</Dialog></>
      )}
    </div></div>
  )
}
