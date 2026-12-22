import * as D from '@radix-ui/react-dialog'
import type { ReactNode } from 'react'
import { UiIcon } from '../glyphs'
import { Button } from './button'

export function Dialog({ open, onOpenChange, title, description, children }: { open: boolean; onOpenChange: (o: boolean) => void; title: string; description?: string; children: ReactNode }) {
  return (
    <D.Root open={open} onOpenChange={onOpenChange}>
      <D.Portal>
        <D.Overlay className="fixed inset-0 z-50 bg-black/60" />
        <D.Content className="animate-rise fixed inset-x-3 top-[12vh] z-50 mx-auto max-h-[78vh] max-w-md overflow-y-auto border border-rule bg-surface p-6 shadow-2xl shadow-black/50" {...(description ? {} : { 'aria-describedby': undefined })}>
          <div className="flex items-start justify-between gap-4">
            <D.Title className="text-xl font-semibold">{title}</D.Title>
            <D.Close asChild><Button variant="ghost" size="iconSm" aria-label="Close" className="-mt-1 -mr-2"><UiIcon name="close" /></Button></D.Close>
          </div>
          {description && <D.Description className="mt-1 text-mute">{description}</D.Description>}
          <div className="mt-5">{children}</div>
        </D.Content>
      </D.Portal>
    </D.Root>
  )
}
