import { InvestigationRow } from '@kaskad/shared-types'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { z } from 'zod'
import { get, request, send } from '@/lib/api'
import { plural } from '@/lib/words'
import { UiIcon } from './glyphs'
import { useSignedIn } from './sign-in'
import { Button } from './ui/button'
import { Dialog } from './ui/dialog'
import { Input } from './ui/field'

export const investigationsQuery = { queryKey: ['investigations'], queryFn: () => get(z.array(InvestigationRow), '/investigations') }

/** Puts one or more records into an investigation, new or existing. */
export function AddToInvestigation({ ids, suggestion, label = 'Add to investigation', variant = 'line', question = '' }: { ids: string[]; suggestion: string; label?: string; variant?: 'line' | 'solid'; question?: string }) {
  const [open, setOpen] = useState(false)
  const [title, setTitle] = useState('')
  const [done, setDone] = useState<InvestigationRow | null>(null)
  const qc = useQueryClient()
  const nav = useNavigate()
  const [guard, signIn] = useSignedIn()
  const list = useQuery({ ...investigationsQuery, enabled: open })
  const add = useMutation({
    mutationFn: async (to: InvestigationRow | null) => {
      if (!to) return send(InvestigationRow.extend({ findings: z.any() }), 'POST', '/investigations', { title: title.trim() || suggestion, question, entityIds: ids })
      for (const id of ids) await request(`/investigations/${to.id}/items/${id}`, { method: 'PUT' })
      return to
    },
    onSuccess: (r, to) => { void qc.invalidateQueries({ queryKey: ['investigations'] }); if (to) setDone(r as InvestigationRow); else { setOpen(false); nav(`/investigations/${r.id}`) } },
  })
  return (
    <>
      <Button variant={variant} onClick={() => guard(() => { setTitle(suggestion.slice(0, 120)); setDone(null); setOpen(true) })} disabled={!ids.length}><UiIcon name="case" />{label}</Button>{signIn}
      <Dialog open={open} onOpenChange={setOpen} title={done ? 'Added' : label} description={done ? undefined : 'Investigations are private to you.'}>
        {done ? (
          <div className="space-y-5"><p className="text-soft">Now in “{done.title}”.</p><div className="flex gap-3"><Button variant="solid" asChild><Link to={`/investigations/${done.id}`}>Open investigation</Link></Button><Button onClick={() => setOpen(false)}>Keep looking</Button></div></div>
        ) : (
          <div className="space-y-6">
            {!!list.data?.length && (
              <div><p className="mb-1 text-[14px] text-mute">Add to one you have</p>
                <ul className="max-h-52 divide-y divide-rule overflow-y-auto border-y border-rule">{list.data.map((i) => (
                  <li key={i.id}><button type="button" disabled={add.isPending} onClick={() => add.mutate(i)} className="flex w-full items-baseline justify-between gap-3 py-2.5 text-left hover:text-accent"><span className="truncate">{i.title}</span><span className="shrink-0 text-[13px] text-mute">{plural(i.items, 'item')}</span></button></li>))}</ul></div>
            )}
            <form onSubmit={(e) => { e.preventDefault(); add.mutate(null) }}>
              <label className="mb-1 block text-[14px] text-mute" htmlFor="new-inv">Start a new one</label>
              <div className="flex gap-2"><Input id="new-inv" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} /><Button type="submit" variant="solid" disabled={add.isPending}>Start</Button></div>
            </form>
            {add.error && <p role="alert" className="text-crit">{add.error.message}</p>}
          </div>
        )}
      </Dialog>
    </>
  )
}
