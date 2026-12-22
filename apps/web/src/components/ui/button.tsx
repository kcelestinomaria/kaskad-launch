import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import type { ComponentProps } from 'react'
import { cn } from '@/lib/cn'

const styles = cva('inline-flex items-center justify-center gap-2 rounded-[3px] font-medium whitespace-nowrap transition-colors disabled:opacity-50 disabled:pointer-events-none [&_svg]:size-4', {
  variants: {
    variant: {
      solid: 'bg-ink text-ground hover:bg-white', line: 'border border-rule text-ink hover:border-mute hover:bg-raised', ghost: 'text-mute hover:text-ink hover:bg-raised',
      danger: 'border border-crit/50 text-crit hover:bg-crit/10', ink: 'border border-print/30 text-print hover:bg-print/8',
    },
    size: { md: 'h-10 px-4 text-[14px]', sm: 'h-8 px-3 text-[13px]', icon: 'size-10', iconSm: 'size-8' },
  },
  defaultVariants: { variant: 'line', size: 'md' },
})

export function Button({ className, variant, size, asChild, ...props }: ComponentProps<'button'> & VariantProps<typeof styles> & { asChild?: boolean }) {
  const Comp = asChild ? Slot : 'button'
  return <Comp className={cn(styles({ variant, size }), className)} {...(asChild ? {} : { type: 'button' as const })} {...props} />
}
