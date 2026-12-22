"""A compressed copy of the public dataset, so a new installation is useful before its first live update."""

import gzip
import json
import logging
from datetime import datetime

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Entity, Evidence, Relationship, Source

log = logging.getLogger("kaskad.ingestion")
# News summaries belong to their outlets, so they are fetched live and never redistributed.
EXCLUDED = {"the-record", "bleepingcomputer", "cert-se-digest", "kaskad"}
TABLES = [Source.__table__, Entity.__table__, Evidence.__table__, Relationship.__table__]


def path():
    return settings().data_dir / "demo" / "snapshot.jsonl.gz"


def dump(db: Session) -> None:
    n = 0
    with gzip.open(path(), "wt", encoding="utf-8", compresslevel=9) as f:
        for t in TABLES:
            q = select(t)
            if t.name == "sources":
                q = q.where(t.c.id.not_in(EXCLUDED))
            elif t.name == "entities":
                q = q.where(t.c.key.not_like("news:%"))
            else:
                q = q.where(t.c.source_id.not_in(EXCLUDED))
            for row in db.execute(q).mappings():
                f.write(json.dumps([t.name, {k: v for k, v in row.items() if v is not None}], default=lambda d: d.isoformat(), ensure_ascii=False,
                                   separators=(",", ":")) + "\n")
                n += 1
    log.info("snapshot: %d rows, %.1f MB", n, path().stat().st_size / 1e6)


def load_if_empty(db: Session) -> None:
    if db.scalar(select(Entity.id).limit(1)):
        log.info("database already has data; snapshot skipped")
        return
    if not path().exists():
        log.warning("no snapshot at %s; run `python -m app.ingestion run`", path())
        return
    tables = {t.name: t for t in TABLES}
    batch: dict[str, list] = {t.name: [] for t in TABLES}

    def flush(name: str) -> None:
        if rows := batch[name]:
            keys = {c.name for c in tables[name].c if c.nullable}
            db.execute(insert(tables[name]), [{**dict.fromkeys(keys), **r} for r in rows])
            batch[name] = []

    current = None
    with gzip.open(path(), "rt", encoding="utf-8") as f:
        for line in f:
            name, row = json.loads(line)
            if current and name != current:
                flush(current)
            current = name
            for c in tables[name].c:
                if c.name in row and c.type.python_type is datetime:
                    row[c.name] = datetime.fromisoformat(row[c.name])
            batch[name].append(row)
            if len(batch[name]) >= 2000:
                flush(name)
    if current:
        flush(current)
    # The snapshot is a past state, so every source is due for a live update at once.
    from sqlalchemy import update
    db.execute(update(Source).values(last_success_at=None))
    db.commit()
    log.info("snapshot loaded")
