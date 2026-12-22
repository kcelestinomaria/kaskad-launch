import type { Entity, Relationship } from '@kaskad/shared-types'
import cytoscape, { type Core, type StylesheetStyle } from 'cytoscape'
import { useEffect, useRef } from 'react'
import { GLYPH } from '@/components/glyphs'
import { calm } from '@/hooks'
import { shortName } from '@/lib/words'
import type { Point } from './layout'

const icon = (e: Entity, color: string) => `data:image/svg+xml;utf8,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="1.6" stroke-linejoin="round"><path d="${GLYPH[e.type]}"/></svg>`)}`
const clip = (s: string, n = 46) => (s.length > n ? `${s.slice(0, n - 1).trimEnd()}…` : s)

const sheet: StylesheetStyle[] = [
  { selector: 'node', style: { width: 38, height: 38, 'background-color': '#111923', 'border-width': 1.2, 'border-color': '#4A5D73', 'background-image': 'data(icon)', 'background-width': '58%', 'background-height': '58%', label: 'data(label)', color: '#C5D0DC', 'font-family': 'Schibsted Grotesk Variable', 'font-size': 11.5, 'text-valign': 'bottom', 'text-margin-y': 6, 'text-wrap': 'wrap', 'text-max-width': '104px', 'text-background-color': '#0B1017', 'text-background-opacity': 0.85, 'text-background-padding': '2px', 'min-zoomed-font-size': 7, 'overlay-opacity': 0 } },
  { selector: 'node[?hot]', style: { 'border-color': '#E36F6F', 'border-width': 1.8 } },
  { selector: 'node[?synthetic]', style: { 'border-style': 'double', 'border-width': 4, 'border-color': '#E5B454' } },
  { selector: 'node.focus', style: { width: 64, height: 64, 'border-color': '#F1F5F9', 'border-width': 2, color: '#F1F5F9', 'font-size': 14, 'font-weight': 600, 'text-max-width': '170px', 'z-index': 10 } },
  { selector: 'node.sel', style: { 'border-color': '#72B7FF', 'border-width': 3 } },
  { selector: 'edge', style: { width: 1.3, 'line-color': '#5C7088', 'curve-style': 'bezier', 'control-point-step-size': 26, 'target-arrow-shape': 'triangle', 'target-arrow-color': '#5C7088', 'arrow-scale': 0.7, 'overlay-opacity': 0, 'overlay-padding': 7 } },
  { selector: 'edge[state="reported"]', style: { 'line-style': 'dashed', 'line-dash-pattern': [7, 4] } },
  { selector: 'edge[state="inferred"]', style: { 'line-style': 'dashed', 'line-dash-pattern': [0.1, 5], 'line-cap': 'round', width: 2.4 } },
  // Two thin rails: a dark core between light edges.
  { selector: 'edge[state="hypothetical"]', style: { width: 2, 'line-color': '#0B1017', 'line-outline-width': 1, 'line-outline-color': '#8798AB', 'target-arrow-color': '#8798AB' } },
  { selector: 'edge.sel, edge.lit', style: { 'line-color': '#72B7FF', 'target-arrow-color': '#72B7FF', 'z-index': 9 } },
  { selector: 'edge.lit', style: { 'line-color': '#C5D0DC', 'target-arrow-color': '#C5D0DC' } },
  { selector: '.dim', style: { opacity: 0.13 } },
  { selector: 'node.found', style: { 'border-color': '#72B7FF', 'border-width': 3.5 } },
]

export interface CanvasProps {
  nodes: Entity[]; edges: Relationship[]; at: Map<string, Point>; focus?: string; selected?: string | null; dim?: Set<string>; found?: Set<string>
  onNode: (id: string) => void; onEdge: (id: string) => void; onOpen?: (id: string) => void; onReady?: (cy: Core) => void
}

export function GraphCanvas({ nodes, edges, at, focus, selected, dim, found, onNode, onEdge, onOpen, onReady }: CanvasProps) {
  const box = useRef<HTMLDivElement>(null), cy = useRef<Core | null>(null)
  const fit = useRef<(() => void) | null>(null)
  const cb = useRef({ onNode, onEdge, onOpen }); cb.current = { onNode, onEdge, onOpen }
  useEffect(() => {
    const c = cytoscape({ container: box.current!, style: sheet, minZoom: 0.12, maxZoom: 2.6, boxSelectionEnabled: false, autounselectify: true, pixelRatio: Math.min(2, devicePixelRatio) })
    c.on('tap', 'node', (e) => cb.current.onNode(e.target.id()))
    c.on('dbltap', 'node', (e) => cb.current.onOpen?.(e.target.id()))
    c.on('tap', 'edge', (e) => cb.current.onEdge(e.target.id()))
    c.on('mouseover', 'node', (e) => { e.target.connectedEdges().addClass('lit'); box.current!.style.cursor = 'pointer' })
    c.on('mouseout', 'node', (e) => { e.target.connectedEdges().removeClass('lit'); box.current!.style.cursor = '' })
    c.on('mouseover', 'edge', () => { box.current!.style.cursor = 'pointer' })
    c.on('mouseout', 'edge', () => { box.current!.style.cursor = '' })
    cy.current = c; if (import.meta.env.DEV) Object.assign(window, { cy: c }); onReady?.(c)
    // Moving the view by hand keeps it where it was put. Otherwise the graph is centred again when a side panel closes.
    c.on('dragpan scrollzoom pinchzoom', () => { fit.current = null })
    let wide = box.current!.clientWidth
    const ro = new ResizeObserver(() => { const w = box.current?.clientWidth ?? wide; c.resize(); if (w > wide) fit.current?.(); wide = w })
    ro.observe(box.current!)
    return () => { ro.disconnect(); c.destroy(); cy.current = null }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const c = cy.current
    if (!c) return
    const keepN = new Set(nodes.map((n) => n.id)), keepE = new Set(edges.map((e) => e.id))
    const fresh = nodes.filter((n) => !c.getElementById(n.id).length)
    c.batch(() => {
      c.elements().forEach((x) => { if (!(x.isNode() ? keepN : keepE).has(x.id())) x.remove() })
      for (const n of fresh) {
        const hot = !!n.meta.exploited
        c.add({ group: 'nodes', data: { id: n.id, label: clip(shortName(n)) + (n.type === 'vulnerability' && n.meta.cve && n.meta.cve !== shortName(n) ? `\n${n.meta.cve}` : ''), icon: icon(n, hot ? '#E36F6F' : '#C5D0DC'), hot, synthetic: n.synthetic }, position: { ...(at.get(n.id) ?? { x: 0, y: 0 }) } })
      }
      for (const e of edges) if (!c.getElementById(e.id).length) c.add({ group: 'edges', data: { id: e.id, source: e.source, target: e.target, state: e.state } })
      c.nodes().removeClass('focus'); if (focus) c.getElementById(focus).addClass('focus')
    })
    const still = calm() || nodes.length > 150
    c.nodes().forEach((n) => { const p = at.get(n.id()); if (p && (Math.abs(n.position('x') - p.x) > 1 || Math.abs(n.position('y') - p.y) > 1)) { if (still) n.position({ ...p }); else n.animate({ position: { ...p } }, { duration: 420, easing: 'ease-out-cubic' }) } })
    if (!still) fresh.forEach((n) => { const el = c.getElementById(n.id); el.style('opacity', 0); el.animate({ style: { opacity: 1 } }, { duration: 320, complete: () => el.removeStyle('opacity') }) })
    if (fresh.length) {
      const xs = [...at.values()], pad = 70
      const bb = { x1: Math.min(...xs.map((p) => p.x)) - pad, x2: Math.max(...xs.map((p) => p.x)) + pad, y1: Math.min(...xs.map((p) => p.y)) - pad, y2: Math.max(...xs.map((p) => p.y)) + pad }
      fit.current = () => {
        const zoom = Math.max(0.16, Math.min(1.25, Math.min(c.width() / (bb.x2 - bb.x1), c.height() / (bb.y2 - bb.y1))))
        const view = { zoom, pan: { x: c.width() / 2 - ((bb.x1 + bb.x2) / 2) * zoom, y: c.height() / 2 - ((bb.y1 + bb.y2) / 2) * zoom } }
        if (still) c.viewport(view); else c.stop().animate(view, { duration: 450, easing: 'ease-out-cubic' })
      }
      fit.current()
    }
  }, [nodes, edges, at, focus])

  useEffect(() => {
    cy.current?.batch(() => {
      const c = cy.current!
      c.elements().removeClass('sel dim found')
      if (selected) c.getElementById(selected).addClass('sel')
      if (dim?.size) { c.nodes().forEach((n) => { if (dim.has(n.id())) n.addClass('dim') }); c.edges().forEach((e) => { if (dim.has(e.source().id()) || dim.has(e.target().id())) e.addClass('dim') }) }
      found?.forEach((id) => c.getElementById(id).addClass('found'))
    })
  }, [selected, dim, found, nodes, edges])
  // Cytoscape sets its container to position: relative, so the frame around it does the filling.
  return <div className="absolute inset-0" role="img" aria-label={`Graph of ${nodes.length} records and ${edges.length} connections. The list view holds the same content.`}><div ref={box} className="h-full w-full" /></div>
}
