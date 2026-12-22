# Architecture

One web app, one API and one worker over PostgreSQL. The API and the worker are the same Python package started two ways.

```
browser ── nginx (web) ── /api ── FastAPI (api) ── PostgreSQL
                                                     │
              public sources ── worker (arq) ────────┘
                                   │
                                 Redis (schedule only)
```

| Folder | Holds |
| --- | --- |
| `apps/web` | React, TypeScript, Vite, Tailwind |
| `apps/api/app/ingestion` | One adapter per source, the writer, the runner, the snapshot |
| `apps/api/app/graph` | Bounded traversal and path finding in SQL |
| `apps/api/app/scenarios` | Walks recorded dependencies outward |
| `apps/api/app/investigations` | The rules engine behind questions, analyses and reports |
| `apps/api/app/ai` | Optional language model |
| `packages/shared-types` | The API contract in Zod, checked in the browser on every response |
| `data/geo` | Country names, positions and time zones |
| `data/demo` | The stored dataset and the invented practice region |

## Answers

`investigations/analysis.py` recognises a question by fixed rules, looks records up and writes each sentence with its certainty and sources. The same question over the same data gives the same answer.

If a model is configured, it may call six read-only lookups and return sentences. Each sentence must cite a document that one of those lookups returned. KASKAD removes the others, counts them, and lowers any sentence stated more firmly than its source allows. If anything fails, the rules engine's answer is shown.

## The drawings

- **Globe.** `scripts/build_geo.py` turns Natural Earth outlines into hatching once, ahead of time. The browser draws those strokes with MapLibre; their weight is the number of incidents. There is no tile server, so nobody else learns what you look at.
- **Graph.** Cytoscape draws; `intelligence/layout.ts` decides positions. Every type has its own arc, so the same query always gives the same picture.
- **Scenario.** `scenarios/fall.ts` places one thread per recorded dependency, drawn on a canvas.
