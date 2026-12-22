import { useCallback, useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore } from 'react'
import { useSearchParams } from 'react-router-dom'
import { guessRegion } from '@/lib/region'

export function useSize<T extends HTMLElement>() {
  const ref = useRef<T>(null)
  const [size, set] = useState({ width: 0, height: 0 })
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    const ro = new ResizeObserver(([e]) => set({ width: Math.round(e.contentRect.width), height: Math.round(e.contentRect.height) }))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  return [ref, size] as const
}

export function useMedia(q: string) {
  return useSyncExternalStore((f) => { const m = matchMedia(q); m.addEventListener('change', f); return () => m.removeEventListener('change', f) }, () => matchMedia(q).matches)
}
export const useDesktop = () => useMedia('(width >= 64rem)')
export const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches

/** The right-hand panel lives in the address, so any view of any record can be shared or bookmarked. */
export function usePanel() {
  const [params, set] = useSearchParams()
  const open = useCallback((kind: 'entity' | 'link', id: string) => set((p) => { p.delete('entity'); p.delete('link'); p.set(kind, id); return p }), [set])
  const close = useCallback(() => set((p) => { p.delete('entity'); p.delete('link'); return p }), [set])
  return { entity: params.get('entity'), link: params.get('link'), openEntity: useCallback((id: string) => open('entity', id), [open]), openLink: useCallback((id: string) => open('link', id), [open]), close }
}

const listeners = new Set<() => void>()
const readRegion = () => localStorage.getItem('kaskad.region') ?? guessRegion() ?? ''
export function useRegion() {
  const iso = useSyncExternalStore((f) => { listeners.add(f); return () => listeners.delete(f) }, readRegion)
  const set = useCallback((v: string) => { localStorage.setItem('kaskad.region', v); listeners.forEach((f) => f()) }, [])
  return [iso || null, set] as const
}

export function useDebounced<T>(value: T, ms = 200): T {
  const [v, set] = useState(value)
  useEffect(() => { const t = setTimeout(() => set(value), ms); return () => clearTimeout(t) }, [value, ms])
  return v
}

export function useTitle(title: string) {
  useEffect(() => { document.title = title ? `${title} · KASKAD` : 'KASKAD' }, [title])
}
