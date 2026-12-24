/** The API contract, checked at runtime. Mirrors apps/api/app/schemas. */
import { z } from 'zod'

export const State = z.enum(['observed', 'reported', 'inferred', 'hypothetical'])
export type State = z.infer<typeof State>

export const EntityType = z.enum([
  'vulnerability', 'software', 'ip_address', 'domain', 'certificate', 'malware', 'threat_actor', 'campaign', 'organisation',
  'incident', 'technology', 'country', 'sector', 'infrastructure', 'advisory', 'technique',
])
export type EntityType = z.infer<typeof EntityType>

const date = z.string().nullable()

export const Entity = z.object({
  id: z.string(), type: EntityType, name: z.string(), description: z.string().nullable(), aliases: z.array(z.string()),
  firstSeen: date, lastUpdated: date, verification: z.enum(['verified', 'reported', 'unverified']), synthetic: z.boolean(),
  meta: z.record(z.string(), z.any()),
})
export type Entity = z.infer<typeof Entity>

export const Evidence = z.object({
  id: z.string(), entityId: z.string(), sourceId: z.string(), sourceName: z.string(), sourceUrl: z.string(), title: z.string(),
  excerpt: z.string().nullable(), language: z.string(), publishedAt: date, retrievedAt: z.string(),
  evidenceType: z.enum(['official_advisory', 'government_report', 'security_research', 'news_report', 'technical_record']),
  verification: z.enum(['verified', 'reported', 'unverified']), meta: z.record(z.string(), z.any()),
})
export type Evidence = z.infer<typeof Evidence>

export const Relationship = z.object({
  id: z.string(), source: z.string(), target: z.string(), type: z.string(), confidence: z.number(), state: State, sourceId: z.string(),
  sourceName: z.string(), sourceReference: z.string(), evidenceId: z.string().nullable(), rationale: z.string().nullable(), firstSeen: date, lastSeen: date,
})
export type Relationship = z.infer<typeof Relationship>

export const Graph = z.object({ nodes: z.array(Entity), edges: z.array(Relationship), totals: z.record(z.string(), z.number()), truncated: z.boolean() })
export type Graph = z.infer<typeof Graph>

export const EntityDetail = z.object({
  entity: Entity, typeLabel: z.string(), plain: z.object({ summary: z.string().nullable(), why: z.string().nullable() }),
  evidence: z.array(Evidence), freshness: z.record(z.string(), z.string()), connections: z.record(z.string(), z.number()), neighbours: Graph,
})
export type EntityDetail = z.infer<typeof EntityDetail>

export const LinkDetail = z.object({ relationship: Relationship, source: Entity, target: Entity, evidence: Evidence.nullable() })

export const Claim = z.object({ text: z.string(), state: State, evidence: z.array(z.string()), entities: z.array(z.string()) })
export type Claim = z.infer<typeof Claim>

export const Analysis = z.object({
  question: z.string(), title: z.string(), summary: z.array(Claim), known: z.array(Claim), why: z.array(Claim), connections: z.array(Claim),
  confidence: z.string(), unknown: z.array(z.string()), steps: z.array(z.string()), entities: z.array(Entity), evidence: z.array(Evidence),
  trace: z.array(z.object({ tool: z.string(), args: z.record(z.string(), z.any()), found: z.number() })), engine: z.string(), link: z.string().nullable(), asOf: z.string(),
  synthetic: z.boolean().optional(),
})
export type Analysis = z.infer<typeof Analysis>

const CountrySummary = z.object({
  recorded: z.number(), from: date, to: date, kinds: z.array(z.tuple([z.string(), z.number()])), sectors: z.array(z.tuple([z.string(), z.number()])),
  recent: z.array(Entity), past: z.array(Entity), warnings: z.array(Entity), agency: z.string().nullable(),
})
export const Country = CountrySummary.extend({ entity: Entity.nullable(), name: z.string() })
export type Country = z.infer<typeof Country>

export const Development = z.object({
  entity: Entity, headline: z.string(), note: z.string(), state: State, at: date, sources: z.number(), kind: z.enum(['warning', 'incident', 'exploited']),
  near: z.boolean().optional(), maker: z.string().nullish(),
})
export type Development = z.infer<typeof Development>

export const Briefing = z.object({
  asOf: date, live: z.boolean(), lead: z.array(z.object({ text: z.string(), entity: z.string().nullable(), state: State.nullable() })),
  developments: z.array(Development), near: CountrySummary.extend({ entity: Entity }).nullable(), exploitedThisWeek: z.array(z.string()),
})
export type Briefing = z.infer<typeof Briefing>

export const World = z.object({ countries: z.array(z.object({ iso: z.string(), recorded: z.number(), press: z.number() })), total: z.number(), withoutCountry: z.number() })
export type World = z.infer<typeof World>

export const Timeline = z.object({
  months: z.array(z.object({ month: z.string(), recorded: z.number(), press: z.number(), exploited: z.number() })), yearOnly: z.record(z.string(), z.number()),
  gap: z.object({ from: z.string(), to: z.string() }).nullable(),
})
export type Timeline = z.infer<typeof Timeline>

export const Scenario = z.object({
  root: Entity, event: z.enum(['unavailable', 'compromised']), summary: z.string(), affected: z.number(), makers: z.number(),
  items: z.array(z.object({ id: z.string(), name: z.string(), type: EntityType, depth: z.number(), via: z.array(z.string()), maker: z.string().nullable(), service: z.string().nullable(), synthetic: z.boolean() })),
  edges: z.array(Relationship), assumptions: z.array(z.string()), unknown: z.array(z.string()), truncated: z.boolean(), synthetic: z.boolean(),
})
export type Scenario = z.infer<typeof Scenario>

export const InvestigationRow = z.object({ id: z.string(), title: z.string(), question: z.string(), status: z.enum(['open', 'closed']), createdAt: z.string(), updatedAt: z.string(), items: z.number(), findings: z.number() })
export type InvestigationRow = z.infer<typeof InvestigationRow>
export const Investigation = InvestigationRow.extend({
  notes: z.string(), graph: Graph, order: z.array(z.string()), evidence: z.array(Evidence),
  findings: z.union([z.number(), z.array(z.object({ id: z.string(), statement: z.string(), state: State, evidenceIds: z.array(z.string()), createdAt: z.string() }))]),
})
export type Investigation = z.infer<typeof Investigation>

export const ReportRow = z.object({ id: z.string(), kind: z.enum(['investigation', 'scenario', 'answer']), title: z.string(), digest: z.string(), createdAt: z.string(), investigationId: z.string().nullable() })
export const Report = ReportRow.extend({ body: Analysis })
export type Report = z.infer<typeof Report>

export const SourceRow = z.object({
  id: z.string(), name: z.string(), url: z.string(), description: z.string(), licence: z.string(), country: z.string().nullable(), coverage: z.string(),
  freshness: z.enum(['current', 'late', 'stale', 'snapshot']), lastSuccessAt: date, newestRecordAt: date, documents: z.number(), links: z.number(),
  lastRun: z.object({ status: z.string(), startedAt: z.string(), finishedAt: date, records: z.number(), unchanged: z.number(), errors: z.array(z.object({ error: z.string() }).loose()), errorCount: z.number() }).nullable(),
})
export type SourceRow = z.infer<typeof SourceRow>

export const PRO_FEATURES = ['watchlist', 'inventory', 'team', 'reports', 'api'] as const
export type ProFeature = (typeof PRO_FEATURES)[number]
export const Account = z.object({ enabled: z.boolean(), authUrl: z.string().nullable(), email: z.string().nullable(), waitlist: z.array(z.enum(PRO_FEATURES)) })
export type Account = z.infer<typeof Account>
