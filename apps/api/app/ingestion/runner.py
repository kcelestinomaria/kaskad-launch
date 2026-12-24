"""Runs adapters, records what happened, and derives cross-source links."""

from __future__ import annotations

import logging
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select, text, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import SessionLocal
from app.models import AuditLog, Entity, Evidence, IngestionRun, RawRecord, Relationship, Source
from app.services import waitlist

from . import store
from .adapters import registry
from .base import Adapter, Ent, Record, Rel, SourceInfo, client
from .places import find_countries

log = logging.getLogger("kaskad.ingestion")
LOCK = 0x6B61736B


def collect(adapter: Adapter) -> tuple[list[Record], list[dict], bool]:
    """Network and parsing only, so it can run beside other sources. Never raises."""
    records, errors = [], []
    try:
        with client() as http:
            for item in adapter.fetch(http):
                try:
                    records.extend(adapter.parse_one(item))
                except Exception as exc:  # one bad record must not lose the rest, but it must be visible
                    errors.append({"error": f"{type(exc).__name__}: {exc}"[:400]})
        return records, errors, True
    except Exception as exc:
        log.warning("%s could not be read: %s", adapter.info.id, exc)
        return records, [*errors, {"error": f"{type(exc).__name__}: {exc}"[:400], "fatal": True}], False


def save(db: Session, run_id: int, source_id: str, records: list[Record], errors: list[dict], complete: bool, force: bool = False) -> IngestionRun:
    status, written, unchanged = "failed", 0, 0
    if complete:
        try:
            fresh, unchanged = (records, 0) if force else store.changed(db, source_id, records)
            store.write(db, source_id, fresh)
            now = datetime.now(UTC)
            db.execute(update(Source).where(Source.id == source_id).values(last_success_at=now))
            db.execute(update(Evidence).where(Evidence.source_id == source_id).values(retrieved_at=now))
            status, written = "partial" if errors else "ok", len(fresh)
        except Exception as exc:
            db.rollback()
            errors.append({"error": f"{type(exc).__name__}: {exc}"[:400], "fatal": True})
            log.exception("%s could not be stored", source_id)
    run = db.get(IngestionRun, run_id)
    run.status, run.records, run.unchanged = status, written, unchanged
    run.errors, run.finished_at = errors[:200], datetime.now(UTC)
    db.commit()
    log.info("%s: %s, %d written, %d unchanged, %d errors", source_id, status, written, unchanged, len(errors))
    return run


def run_sources(db: Session, ids: list[str], force: bool = False) -> list[IngestionRun]:
    """Read sources side by side; write them one at a time."""
    adapters = [registry()[i] for i in ids]
    if any(a.needs_known for a in adapters):
        known = select(Entity.key).where(Entity.type == "vulnerability")
        have = list(db.scalars(known.order_by(Entity.key)))
        gaps = list(db.scalars(known.where(Entity.description.is_(None)).order_by(Entity.key.desc())))
        for a in adapters:
            a.known_cves, a.missing_cves = have, gaps
    started = {}
    for a in adapters:
        store.upsert_source(db, a.info)
        run = IngestionRun(source_id=a.info.id, errors=[])
        db.add(run)
        db.execute(update(Source).where(Source.id == a.info.id).values(last_attempt_at=datetime.now(UTC)))
        db.flush()
        started[a.info.id] = run.id
    db.commit()
    with ThreadPoolExecutor(6) as pool:
        jobs = {pool.submit(collect, a): a.info.id for a in adapters}
        return [save(db, started[jobs[job]], jobs[job], *job.result(), force) for job in as_completed(jobs)]


STOP = set("The And For With From After Over New Data Breach Cyber Attack Hackers Hacker Security Million Users Says US UK EU Massive Major "
           "Company Attacks Ransomware Customers Information Personal European American Russian Chinese Government Group Giant Firm Microsoft Google Apple Largest State Bank Energy Health".lower().split())


def link_related_reports(db: Session) -> int:
    """Two outlets naming the same organisation within ten days are probably covering one event.

    The result is stored as `inferred`, never merged: a reader can see both reports and judge."""
    rows = db.execute(select(Entity).where(Entity.type == "incident", Entity.key.like("news:%"),
                                           Entity.first_seen > datetime.now(UTC) - timedelta(days=90))).scalars().all()
    # Entries quoted from the Swedish letter are sentences, not headlines, so shared words mean little.
    rows = [e for e in rows if e.meta.get("language") == "en"]

    def names(e: Entity) -> set[str]:
        # Headlines taken from an address have no capitals, so compare them as lower-case words of useful length.
        return {w for w in re.findall(r"[\w&'-]{4,}", e.name.lower()) if w not in STOP}

    freq: dict[str, int] = {}
    bags = {e.id: names(e) for e in rows}
    for bag in bags.values():
        for w in bag:
            freq[w] = freq.get(w, 0) + 1
    caps = {w.lower() for e in rows for w in re.findall(r"\b[A-Z][\w&'-]{3,}", e.name) if w.lower() not in STOP and not find_countries(w)}
    rels = []
    for i, a in enumerate(rows):
        for b in rows[i + 1 :]:
            if abs(a.first_seen - b.first_seen) > timedelta(days=10):
                continue
            shared = {w for w in bags[a.id] & bags[b.id] if w in caps and freq[w] <= 4}
            if shared:
                ea, eb = (Ent("incident", x.key, x.name) for x in (a, b))
                rels.append(Rel(ea, eb, "related_to", "inferred", 0.6 if len(shared) > 1 else 0.45,
                                f"Both headlines name “{', '.join(sorted(shared))}” within ten days. KASKAD did not confirm that they describe one event.",
                                max(a.first_seen, b.first_seen), reference="KASKAD headline comparison"))
    db.execute(delete(Relationship).where(Relationship.source_id == "kaskad"))
    if rels:
        store.write(db, "kaskad", [Record("links", {}, [rels[0].src], rels=rels)])
    db.commit()
    return len(rels)


def reparse(db: Session, source_id: str) -> tuple[int, int]:
    """Read the stored originals again with today's adapter. Needs no network and leaves the retrieval dates alone."""
    adapter, records, bad = registry()[source_id], [], 0
    if not adapter.replayable:
        raise ValueError(f"{source_id} keeps only part of each original. Use `run --force {source_id}`.")
    for payload in db.scalars(select(RawRecord.payload).where(RawRecord.source_id == source_id)):
        try:
            records.extend(adapter.parse_one(payload))
        except Exception:
            log.exception("a stored %s record could not be read", source_id)
            bad += 1
    store.write(db, source_id, records)
    link_related_reports(db)
    return len(records), bad


def run_all(db: Session, only: list[str] | None = None, force: bool = False) -> list[IngestionRun]:
    # A database lock keeps two workers from ingesting at once.
    if not db.scalar(text(f"SELECT pg_try_advisory_lock({LOCK})")):
        log.warning("another ingestion is running")
        return []
    try:
        # Whoever held the lock before us is gone; a run still marked as running was cut short.
        db.execute(update(IngestionRun).where(IngestionRun.status == "running").values(
            status="failed", finished_at=datetime.now(UTC), errors=[{"error": "Interrupted before it finished.", "fatal": True}]))
        db.commit()
        ids = only or list(registry())
        late = {i for i in ids if registry()[i].needs_known}
        # The CVE-driven sources run second, once the catalogues have said which flaws matter.
        runs = run_sources(db, [i for i in ids if i not in late], force) + run_sources(db, [i for i in ids if i in late], force)
        store.upsert_source(db, SourceInfo("kaskad", "KASKAD analysis", "https://example.org/", "Links KASKAD worked out itself.", "Apache-2.0", 24,
                                           None, "Always marked as inferred."))
        link_related_reports(db)
        db.execute(text("ANALYZE"))
        db.commit()
        return runs
    finally:
        db.execute(text(f"SELECT pg_advisory_unlock({LOCK})"))
        db.commit()


def due(db: Session) -> list[str]:
    now, out = datetime.now(UTC), []
    seen = {s.id: s for s in db.scalars(select(Source))}
    for id_, a in registry().items():
        s = seen.get(id_)
        if not s or not s.last_success_at or now - s.last_success_at > timedelta(hours=a.info.interval_hours * 0.9):
            out.append(id_)
    return out


def refresh() -> int:
    """One scheduled visit: drop old audit entries, resend waitlist emails that failed, then run what is due."""
    try:
        waitlist.notify()
    except Exception:
        log.exception("waitlist emails failed")
    with SessionLocal() as db:
        db.execute(delete(AuditLog).where(AuditLog.at < datetime.now(UTC) - timedelta(days=settings().retention_days_audit)))
        db.commit()
        ids = due(db)
        return len(run_all(db, ids)) if ids else 0
