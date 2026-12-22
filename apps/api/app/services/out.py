from datetime import UTC, datetime, timedelta

from app.models import Entity, Evidence, Relationship, Source
from app.schemas import EntityOut, EvidenceOut, RelationshipOut


def entity(e: Entity) -> EntityOut:
    return EntityOut(id=e.id, type=e.type, name=e.name, description=e.description, aliases=e.aliases, firstSeen=e.first_seen,
                     lastUpdated=e.last_updated, verification=e.verification, synthetic=e.synthetic, meta=e.meta or {})


def evidence(v: Evidence) -> EvidenceOut:
    return EvidenceOut(id=v.id, entityId=v.entity_id, sourceId=v.source_id, sourceName=(v.meta or {}).get("outlet") or v.source.name, sourceUrl=v.source_url,
                       title=v.title, excerpt=v.excerpt, language=v.language, publishedAt=v.published_at, retrievedAt=v.retrieved_at,
                       evidenceType=v.evidence_type, verification=v.verification, meta=v.meta or {})


def relationship(r: Relationship, names: dict[str, str]) -> RelationshipOut:
    return RelationshipOut(id=r.id, source=r.source_entity_id, target=r.target_entity_id, type=r.type, confidence=r.confidence, state=r.evidence_state,
                           sourceId=r.source_id, sourceName=names.get(r.source_id, r.source_id), sourceReference=r.source_reference,
                           evidenceId=r.evidence_id, rationale=r.rationale, firstSeen=r.first_seen, lastSeen=r.last_seen)


def freshness(s: Source, now: datetime | None = None) -> str:
    """current | late | stale | snapshot. 'snapshot' means no live update has succeeded on this installation."""
    if s.last_success_at is None:
        return "snapshot"
    age = (now or datetime.now(UTC)) - s.last_success_at
    limit = timedelta(hours=s.expected_interval_hours)
    return "current" if age <= limit * 1.5 else "late" if age <= limit * 4 else "stale"
