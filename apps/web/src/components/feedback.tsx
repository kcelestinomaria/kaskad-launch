import type { ReactNode } from 'react'
import { cn } from '@/lib/cn'
import { Button } from './ui/button'

export function Etching({ lines = 4, className }: { lines?: number; className?: string }) {
  return <div className={cn('space-y-3', className)} role="status" aria-label="Loading">{Array.from({ length: lines }, (_, i) => <div key={i} className="etching h-5" style={{ width: `${94 - ((i * 23) % 41)}%` }} />)}</div>
}
export function Problem({ error, retry, className }: { error: unknown; retry?: () => void; className?: string }) {
  return (
    <div role="alert" className={cn('max-w-md space-y-3', className)}>
      <p className="font-medium">This could not be loaded</p>
      <p className="text-mute">{error instanceof Error && error.name !== 'ZodError' ? error.message : 'The server sent something KASKAD could not read. The two may be running different versions.'}</p>
      {retry && <Button size="sm" onClick={retry}>Try again</Button>}
    </div>
  )
}
export const Empty = ({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) => (
  <div className="max-w-md py-10"><p className="text-lg font-medium">{title}</p>{children && <p className="mt-1 text-mute">{children}</p>}{action && <div className="mt-5">{action}</div>}</div>
)
