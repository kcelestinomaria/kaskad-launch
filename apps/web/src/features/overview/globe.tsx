import type { World } from '@kaskad/shared-types'
import * as maplibregl from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'
import { useEffect, useRef, useState } from 'react'
import { calm } from '@/hooks'
import { place } from '@/lib/region'
import { count } from '@/lib/words'

maplibregl.setWorkerUrl(workerUrl)

type Expr = maplibregl.ExpressionSpecification
const heat: Expr = ['coalesce', ['feature-state', 'heat'], 0]
const on = (k: string): Expr => ['boolean', ['feature-state', k], false]
const weight = (k: number): Expr => ['*', k, ['+', 0.62, ['*', 1.9, heat], ['case', on('sel'), 0.5, on('hov'), 0.3, 0]]]
const ink: Expr = ['case', on('sel'), '#72B7FF', on('hov'), '#F1F5F9', ['interpolate', ['linear'], heat, 0, '#33455A', 0.08, '#5B7089', 0.3, '#97A7B9', 0.6, '#CFD8E2', 1, '#F1F5F9']]

const hatch = (level: number): maplibregl.LineLayerSpecification => ({
  id: `hatch-${level}`, type: 'line', source: 'hatch', filter: ['==', ['get', 'level'], level], minzoom: [0, 2.9, 4.4][level],
  paint: { 'line-color': ink, 'line-width': ['interpolate', ['linear'], ['zoom'], 0.5, weight(0.62), 3, weight(1), 6, weight(1.7)], 'line-opacity': level ? ['interpolate', ['linear'], ['zoom'], [0, 2.9, 4.4][level], 0, [0, 3.5, 5][level], 1] : 1 },
})

const style: maplibregl.StyleSpecification = {
  version: 8, projection: { type: 'globe' },
  sources: {
    countries: { type: 'geojson', data: `${location.origin}/geo/countries.json`, promoteId: 'iso' }, hatch: { type: 'geojson', data: `${location.origin}/geo/hatch.json`, promoteId: 'iso' }, water: { type: 'geojson', data: `${location.origin}/geo/water.json` },
  },
  layers: [
    { id: 'sea', type: 'background', paint: { 'background-color': '#0E1620' } },
    { id: 'water', type: 'line', source: 'water', paint: { 'line-color': '#3A5068', 'line-width': 0.8, 'line-opacity': ['match', ['get', 'k'], 0, 0.75, 1, 0.5, 2, 0.32, 3, 0.2, 0.11] } },
    { id: 'land', type: 'fill', source: 'countries', paint: { 'fill-color': '#0B1017', 'fill-antialias': true } },
    hatch(0), hatch(1), hatch(2),
    // Countries are parted by a gap in the ink rather than by a drawn border.
    { id: 'gap', type: 'line', source: 'countries', paint: { 'line-color': '#0B1017', 'line-width': ['interpolate', ['linear'], ['zoom'], 1, 1.1, 5, 3] } },
  ],
}

export interface GlobeProps { world?: World; selected: string | null; home: string | null; flat: boolean; onSelect: (iso: string | null) => void }

/** The engraved world. A country's strokes grow heavier with the number of incidents on record; nothing is placed more exactly than its source allows. */
export function Globe({ world, selected, home, flat, onSelect }: GlobeProps) {
  const box = useRef<HTMLDivElement>(null)
  const map = useRef<maplibregl.Map | null>(null)
  const pick = useRef(onSelect); pick.current = onSelect
  const [ready, setReady] = useState(false)
  const [drawn, setDrawn] = useState(false)
  const [failed, setFailed] = useState(false)
  const [tip, setTip] = useState<{ iso: string; x: number; y: number } | null>(null)
  const start = useRef(place(selected ?? home))
  const chosen = useRef(selected); chosen.current = selected

  useEffect(() => {
    let m: maplibregl.Map
    const b = box.current!
    const zoom = () => Math.log2(Math.min(b.clientWidth, b.clientHeight * 1.08) / 330) + 0.78
    const c = start.current
    try {
      m = new maplibregl.Map({ container: box.current!, style, center: [(c?.lon ?? 10) - (calm() ? 0 : 55), Math.max(-30, Math.min(42, c?.lat ?? 25))], zoom: zoom(), minZoom: 0.4, maxZoom: 7, attributionControl: false, dragRotate: false, pitchWithRotate: false, renderWorldCopies: false,
        // On a phone one finger scrolls the page and two move the globe.
        cooperativeGestures: matchMedia('(pointer: coarse)').matches })
    } catch { setFailed(true); return }
    map.current = m
    m.on('error', (e) => console.error('map', e.error?.message))
    if (import.meta.env.DEV) Object.assign(window, { map: m })
    m.touchZoomRotate.disableRotation()
    m.getCanvas().setAttribute('aria-label', 'World map of recorded incidents. A list of countries follows the map.')
    // The panel settles as data arrives, so keep the world fitted until someone moves it.
    let touched = !!selected
    for (const e of ['wheel', 'mousedown', 'touchstart'] as const) m.on(e, () => { touched = true })
    const home: [number, number] = [c?.lon ?? 10, Math.max(-30, Math.min(42, c?.lat ?? 25))]
    // Setting the view cancels a turn in progress, so a resize during the opening waits until it has arrived.
    let opening = !calm()
    const fit = () => { if (map.current === m && !touched && !chosen.current) m.jumpTo({ center: home, zoom: zoom() }) }
    m.on('resize', () => { if (!opening) fit() })
    let hov: string | null = null
    const hover = (iso: string | null) => {
      if (hov === iso) return
      for (const s of ['hatch']) { if (hov) m.setFeatureState({ source: s, id: hov }, { hov: false }); if (iso) m.setFeatureState({ source: s, id: iso }, { hov: true }) }
      hov = iso; m.getCanvas().style.cursor = iso ? 'pointer' : ''
    }
    m.once('idle', () => setDrawn(true))
    m.on('load', () => {
      setReady(true)
      if (!opening) return
      m.once('moveend', () => { opening = false; requestAnimationFrame(fit) })
      m.easeTo({ center: home, duration: 1900, easing: (t) => 1 - (1 - t) ** 4 })
    })
    m.on('mousemove', 'land', (e) => { const iso = e.features?.[0]?.properties.iso as string; hover(iso); setTip({ iso, x: e.point.x, y: e.point.y }) })
    m.on('mouseleave', 'land', () => { hover(null); setTip(null) })
    m.on('click', (e) => { const f = m.queryRenderedFeatures(e.point, { layers: ['land'] })[0]; pick.current(f ? (f.properties.iso as string) : null) })
    return () => { map.current = null; setReady(false); m.remove() }
  }, [])

  useEffect(() => { if (ready) map.current!.setProjection({ type: flat ? 'mercator' : 'globe' }) }, [flat, ready])

  const max = Math.max(1, ...(world?.countries.map((c) => c.recorded + c.press) ?? []))
  useEffect(() => {
    const m = map.current
    if (!ready || !m || !world) return
    m.removeFeatureState({ source: 'hatch' })
    // A square root keeps the smaller countries visible beside the largest one.
    for (const c of world.countries) m.setFeatureState({ source: 'hatch', id: c.iso }, { heat: Math.sqrt((c.recorded + c.press) / max) })
    if (selected) m.setFeatureState({ source: 'hatch', id: selected }, { sel: true })
  }, [world, ready, selected, max])

  const first = useRef(true)
  useEffect(() => {
    if (!ready) return
    if (first.current) { first.current = false; if (!selected) return }
    const p = place(selected)
    if (p) map.current!.flyTo({ center: [p.lon, p.lat], zoom: Math.max(map.current!.getZoom(), 2.7), duration: calm() ? 0 : 1300 })
  }, [selected, ready])

  // Numbers on the most affected countries, so weight is never the only reading.
  useEffect(() => {
    const m = map.current
    if (!ready || !m || !world) return
    const marks = [...world.countries].sort((a, b) => b.recorded + b.press - a.recorded - a.press).slice(0, 16).flatMap((c) => {
      const p = place(c.iso)
      if (!p) return []
      const el = document.createElement('div')
      el.className = 'pointer-events-none font-sans font-semibold text-ink text-[13px] leading-none px-1 py-0.5 bg-ground/85'
      el.textContent = count(c.recorded + c.press)
      return [new maplibregl.Marker({ element: el, opacityWhenCovered: '0' }).setLngLat([p.lon, p.lat]).addTo(m)]
    })
    const crowd = () => {
      const taken: { x: number; y: number }[] = []
      for (const k of marks) { const q = m.project(k.getLngLat()); const clash = taken.some((t) => Math.abs(t.x - q.x) < 34 && Math.abs(t.y - q.y) < 18); k.getElement().style.visibility = clash ? 'hidden' : ''; if (!clash) taken.push(q) }
    }
    crowd(); m.on('move', crowd)
    return () => { m.off('move', crowd); marks.forEach((k) => k.remove()) }
  }, [world, ready])

  const hit = tip && world?.countries.find((c) => c.iso === tip.iso)
  if (failed) return <div className="grid h-full place-items-center p-8 text-center text-mute">This browser cannot draw the globe. The country list below holds the same figures.</div>
  return (
    <div className="absolute inset-0">
      <div ref={box} className="h-full w-full" />
      {!drawn && <p className="pointer-events-none absolute bottom-5 left-5 bg-ground px-2 text-[13.5px] text-mute lg:left-6" role="status">Drawing the world</p>}
      {tip && (
        <div className="pointer-events-none absolute z-10 border border-rule bg-surface px-3 py-2 text-[13px] shadow-lg shadow-black/40" style={{ left: Math.min(tip.x + 14, (box.current?.clientWidth ?? 400) - 210), top: Math.max(tip.y - 14, 8) }}>
          <p className="text-[15px] font-semibold">{place(tip.iso)?.name ?? tip.iso}</p>
          {hit ? <>{hit.recorded > 0 && <p className="text-soft">{count(hit.recorded)} on record</p>}{hit.press > 0 && <p className="text-soft">{count(hit.press)} in recent press</p>}</> : <p className="text-mute">Nothing on record</p>}
        </div>
      )}
      <div className="absolute right-4 bottom-4 hidden flex-col border border-rule bg-ground lg:flex">
        <button type="button" aria-label="Zoom in" onClick={() => map.current?.zoomIn()} className="grid size-9 place-items-center text-lg text-mute hover:bg-raised hover:text-ink">+</button>
        <button type="button" aria-label="Zoom out" onClick={() => map.current?.zoomOut()} className="grid size-9 place-items-center border-t border-rule text-lg text-mute hover:bg-raised hover:text-ink">−</button>
      </div>
    </div>
  )
}
