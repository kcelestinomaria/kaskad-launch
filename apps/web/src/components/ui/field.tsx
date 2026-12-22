import type { ComponentProps } from 'react'
import { cn } from '@/lib/cn'
import { UiIcon } from '../glyphs'

const base = 'w-full rounded-[3px] border border-rule bg-ground px-3 text-ink placeholder:text-mute focus:border-accent focus:outline-none'
export const Input = ({ className, ...p }: ComponentProps<'input'>) => <input className={cn(base, 'h-10', className)} {...p} />
export const Textarea = ({ className, ...p }: ComponentProps<'textarea'>) => <textarea className={cn(base, 'min-h-24 py-2 leading-relaxed', className)} {...p} />
export const Select = ({ className, wrap, ...p }: ComponentProps<'select'> & { wrap?: string }) => (
  <span className={cn('relative inline-flex items-center', wrap)}>
    <select className={cn('h-9 w-full appearance-none rounded-[3px] border border-rule bg-ground pr-8 pl-3 text-[14px] text-ink hover:border-mute focus:border-accent focus:outline-none', className)} {...p} />
    <UiIcon name="down" className="pointer-events-none absolute right-2 size-4 text-mute" />
  </span>
)

/** Mutually exclusive choice drawn as words on a ruled line. */
export function Choice<T extends string>({ value, onChange, options, label, className }: { value: T; onChange: (v: T) => void; options: { value: T; label: string }[]; label: string; className?: string }) {
  return (
    <div role="radiogroup" aria-label={label} className={cn('flex gap-5 border-b border-rule', className)}>
      {options.map((o) => (
        <button key={o.value} type="button" role="radio" aria-checked={o.value === value} onClick={() => onChange(o.value)}
          className={cn('-mb-px min-h-9 border-b-2 pb-1 text-[14px] transition-colors', o.value === value ? 'border-ink text-ink' : 'border-transparent text-mute hover:text-ink')}>{o.label}</button>
      ))}
    </div>
  )
}
