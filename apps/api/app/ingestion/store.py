"""Bulk, idempotent writes. Running the same source twice changes nothing but the retrieval time."""

import hashlib
import json
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime

from sqlalchemy import and_, case, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Entity, Evidence, RawRecord, Relationship, Source

from .base import Ent, Record, SourceInfo, uid

RANK = {"unverified": 0, "reported": 1, "verified": 2}


def digest(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def chunks(rows: Sequence, n: int = 1000) -> Iterable[Sequence]:
    for i in range(0, len(rows), n):
        yield rows[i : i + n]


def upsert_source(db: Session, info: SourceInfo) -> None:
    row = dict(id=info.id, name=info.name, url=info.url, description=info.description, licence=info.licence,
               publisher_country=info.country, expected_interval_hours=info.interval_hours, coverage_note=info.coverage)
    db.execute(insert(Source).values(row).on_conflict_do_update(index_elements=["id"], set_={k: v for k, v in row.items() if k != "id"}))


def _merge(a: Ent, b: Ent) -> Ent:
    a.description = a.description or b.description
    a.aliases = [*a.aliases, *b.aliases]
    a.meta = {**a.meta, **{k: v for k, v in b.meta.items() if v is not None}}
    a.first_seen = min(filter(None, (a.first_seen, b.first_seen)), default=None)
    a.last_updated = max(filter(None, (a.last_updated, b.last_updated)), default=None)
    if RANK[b.verification] > RANK[a.verification]:
        a.verification = b.verification
    return a


def changed(db: Session, source_id: str, records: Sequence[Record]) -> tuple[list[Record], int]:
    """Incremental updates: keep only the records whose upstream payload differs from what is stored."""
    known: dict[str, str] = {}
    for part in chunks(records):
        q = select(RawRecord.external_id, RawRecord.digest).where(
            RawRecord.source_id == source_id, RawRecord.external_id.in_([r.external_id for r in part]))
        known.update({k: v for k, v in db.execute(q)})
    fresh = [r for r in records if known.get(r.external_id) != digest(r.raw)]
    return fresh, len(records) - len(fresh)


def write(db: Session, source_id: str, records: Sequence[Record]) -> None:
    now = datetime.now(UTC)
    raws = {r.external_id: dict(source_id=source_id, external_id=r.external_id, digest=digest(r.raw), payload=r.raw,
                                retrieved_at=now) for r in records}
    ents: dict[str, Ent] = {}
    evs: dict[str, dict] = {}
    rels: dict[str, dict] = {}
    spoken_for: set[str] = set()
    for r in records:
        for e in [*r.ents, *(x for rel in r.rels for x in (rel.src, rel.tgt))]:
            if e.id not in ents:
                ents[e.id] = e
            elif ents[e.id] is not e:
                ents[e.id] = _merge(ents[e.id], e)
        ev_id = None
        for v in [*([r.evidence] if r.evidence else []), *r.more]:
            subject = r.ents[0].id
            this = uid("evidence", source_id, v.url, subject)
            if v is r.evidence:
                ev_id = this
            evs[this] = dict(id=this, entity_id=subject, source_id=source_id, source_url=v.url, title=v.title,
                             excerpt=v.excerpt, language=v.language, published_at=v.published_at, retrieved_at=now,
                             evidence_type=v.evidence_type, verification=v.verification, metadata=v.meta)
        if ev_id:
            spoken_for.add(ev_id)
        for x in r.rels:
            if x.src.id == x.tgt.id:
                continue
            rid = uid("rel", x.src.id, x.tgt.id, x.type, source_id)
            row = dict(id=rid, source_entity_id=x.src.id, target_entity_id=x.tgt.id, type=x.type,
                       confidence=x.confidence, evidence_state=x.state, source_id=source_id,
                       source_reference=x.reference or (r.evidence.url if r.evidence else ""), evidence_id=ev_id,
                       rationale=x.rationale, first_seen=x.first_seen, last_seen=x.last_seen or x.first_seen)
            if rid not in rels or rels[rid]["confidence"] < x.confidence:
                rels[rid] = row

    rows = []
    for id_, e in ents.items():
        aliases = sorted({a for a in e.aliases if a and a != e.name})
        rows.append(dict(id=id_, type=e.type, key=e.key, name=e.name, description=e.description, aliases=aliases,
                         first_seen=e.first_seen, last_updated=e.last_updated, verification=e.verification,
                         synthetic=e.synthetic, metadata={k: v for k, v in e.meta.items() if v is not None},
                         search=" ".join([e.name, *aliases, (e.description or "")[:1500]]).lower()))
    t = Entity.__table__
    s = insert(t)
    x = s.excluded
    # A headline rebuilt from a web address gives way to the outlet's own.
    weaker = and_(x.metadata.has_key("headline_from_address"), ~t.c.metadata.has_key("headline_from_address"), t.c.description.is_not(None))
    # Bare mentions carry no description, so they must not overwrite a fuller record's name or text.
    bare = x.description.is_(None)
    s = s.on_conflict_do_update(index_elements=[t.c.id], set_={
        "name": case((or_(bare, weaker), t.c.name), else_=x.name),
        "description": func.coalesce(x.description, t.c.description),
        "aliases": func.kaskad_union(t.c.aliases, x.aliases),
        "first_seen": func.least(t.c.first_seen, x.first_seen),
        "last_updated": func.greatest(t.c.last_updated, x.last_updated),
        "verification": case((or_(x.verification == "verified", t.c.verification == "verified"), "verified"),
                             (or_(x.verification == "reported", t.c.verification == "reported"), "reported"), else_="unverified"),
        "metadata": t.c.metadata.op("||")(x.metadata),
        "search": case((bare, t.c.search), else_=x.search),
    })
    if rows:
        db.execute(s, rows)
    # A corrected record replaces what it said before, so links it no longer supports are withdrawn.
    for part in chunks(sorted(spoken_for)):
        old = db.scalars(select(Relationship.id).where(Relationship.source_id == source_id, Relationship.evidence_id.in_(part)))
        for gone in chunks([i for i in old if i not in rels]):
            db.execute(delete(Relationship).where(Relationship.id.in_(gone)))
    for table, data, keep in ((Evidence.__table__, evs, {"id"}), (Relationship.__table__, rels, {"id", "created_at"}),
                              (RawRecord.__table__, raws, {"source_id", "external_id"})):
        if data:
            values = list(data.values())
            s = insert(table)
            db.execute(s.on_conflict_do_update(index_elements=list(table.primary_key.columns),
                                               set_={c: s.excluded[c] for c in values[0] if c not in keep}), values)
