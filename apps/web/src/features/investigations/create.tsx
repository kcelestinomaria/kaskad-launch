import { Entity, Graph, InvestigationRow } from '@kaskad/shared-types'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Input, Textarea } from '@/components/ui/field'
import { get, query, send } from '@/lib/api'

const Created = InvestigationRow.extend({ findings: z.any() })

export function NewInvestigation({ example }: { example?: boolean }) {
  const [open, setOpen] = useState(false), [title, setTitle] = useState(''), [question, setQuestion] = useState('')
  const nav = useNavigate(), qc = useQueryClient()
  const make = useMutation({
    mutationFn: async () => {
      if (!example) return send(Created, 'POST', '/investigations', { title, question })
      const find = async (q: string, type: string) => (await get(z.array(Entity), `/search${query({ q, type, limit: 1 })}`))[0]?.id
      const [flaw, software] = await Promise.all([find('CVE-2021-44228', 'vulnerability'), find('Apache Log4j2', 'software')])
      if (!flaw || !software) throw new Error('The Log4j records are not loaded yet. Try again after the first data import.')
      const near = async (id: string, types: string[], limit: number) => (await get(Graph, `/entities/${id}/neighbours${query({ types, limit })}`)).nodes.filter((n) => n.id !== id).map((n) => n.id)
      const [groups, products, makers] = await Promise.all([near(flaw, ['threat_actor', 'campaign'], 4), near(software, ['software'], 6), near(software, ['organisation'], 1)])
      const ids = [...new Set([software, flaw, ...makers, ...groups, ...products])]
      return send(Created, 'POST', '/investigations', { title: 'Log4j: one component, a thousand products', question: 'Why did a flaw in one small piece of software matter to so many?', entityIds: ids })
    },
    onSuccess: (i) => { void qc.invalidateQueries({ queryKey: ['investigations'] }); nav(`/investigations/${i.id}`) },
  })
  if (example) return <><Button variant="solid" disabled={make.isPending} onClick={() => make.mutate()}>{make.isPending ? 'Preparing' : 'Open the example'}</Button>{make.error && <p role="alert" className="mt-2 text-crit">{make.error.message}</p>}</>
  return (
    <><Button onClick={() => setOpen(true)}>New investigation</Button>
      <Dialog open={open} onOpenChange={setOpen} title="New investigation"><form className="space-y-4" onSubmit={(e) => { e.preventDefault(); make.mutate() }}>
        <label className="block"><span className="mb-1 block text-mute">Title</span><Input required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} /></label>
        <label className="block"><span className="mb-1 block text-mute">What do you want to find out?</span><Textarea maxLength={2000} value={question} onChange={(e) => setQuestion(e.target.value)} /></label>
        {make.error && <p role="alert" className="text-crit">{make.error.message}</p>}<Button type="submit" variant="solid" disabled={make.isPending || !title.trim()}>Create</Button></form></Dialog></>
  )
}
