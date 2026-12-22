"""Bounded traversal over the relational graph. Every query has a hard ceiling; hubs are paged, not dumped."""

from collections import defaultdict

from sqlalchemy import case, func, literal, or_, select, union_all
from sqlalchemy.orm import Session

from app.models import Entity, Relationship, Source
from app.schemas import GraphOut
from app.services import out

MAX_NODES = 200
R, E = Relationship, Entity


def source_names(db: Session) -> dict[str, str]:
    return {i: n for i, n in db.execute(select(Source.id, Source.name))}


def _filters(states=None, min_confidence=0.0):
    f = [R.confidence >= min_confidence]
    if states:
        f.append(R.evidence_state.in_(states))
    return f


def neighbours(db: Session, id_: str, *, types=None, states=None, min_confidence: float = 0.0, limit: int = 40, offset: int = 0) -> GraphOut:
    """One hop. Without a type filter, each type gets a fair share so a hub's largest group cannot crowd out the rest."""
    limit = max(1, min(limit, MAX_NODES))
    sides = [select(b.label("other"), R.confidence.label("conf"), R.last_seen.label("seen")).where(a == id_, *_filters(states, min_confidence))
             for a, b in ((R.source_entity_id, R.target_entity_id), (R.target_entity_id, R.source_entity_id))]
    hits = union_all(*sides).subquery()
    best = select(hits.c.other, func.max(hits.c.conf).label("conf"), func.max(hits.c.seen).label("seen")).group_by(hits.c.other).subquery()
    q = select(best.c.other, best.c.conf, best.c.seen, E.type, E.last_updated).join(E, E.id == best.c.other)
    totals = {t: n for t, n in db.execute(select(q.subquery().c.type, func.count()).group_by("type"))}
    if types:
        q = q.where(E.type.in_(types))
    s = q.subquery()
    rank = func.row_number().over(partition_by=s.c.type, order_by=(s.c.conf.desc(), s.c.seen.desc().nulls_last(), s.c.other)).label("rank")
    ranked = select(s.c.other, rank).subquery()
    ids = list(db.scalars(select(ranked.c.other).order_by(ranked.c.rank, ranked.c.other).offset(offset).limit(limit)))
    shown = sum(n for t, n in totals.items() if not types or t in types)
    graph = subgraph(db, [id_, *ids], states=states, min_confidence=min_confidence, focus=id_)
    return GraphOut(nodes=graph.nodes, edges=graph.edges, totals=totals, truncated=shown > offset + len(ids))


def subgraph(db: Session, ids: list[str], *, states=None, min_confidence=0.0, focus: str | None = None, edge_limit: int = 1500) -> GraphOut:
    nodes = db.scalars(select(E).where(E.id.in_(ids))).all()
    first = case((or_(R.source_entity_id == focus, R.target_entity_id == focus), 0), else_=1) if focus else literal(0)
    edges = db.scalars(select(R).where(R.source_entity_id.in_(ids), R.target_entity_id.in_(ids), *_filters(states, min_confidence))
                       .order_by(first, R.confidence.desc(), R.id).limit(edge_limit)).all()
    names = source_names(db)
    return GraphOut(nodes=[out.entity(n) for n in nodes], edges=[out.relationship(e, names) for e in edges])


# Hubs such as countries and sectors join almost everything. A path through "Finance" is true but tells you nothing.
HUBS = ("country", "sector", "technique")


def path(db: Session, a: str, b: str, max_depth: int = 4, budget: int = 20_000) -> list[str] | None:
    """Shortest chain of recorded links, searched from both ends."""
    if a == b:
        return [a]
    seen = [{a: None}, {b: None}]
    frontier = [{a}, {b}]
    skip = select(E.id).where(E.type.in_(HUBS), E.id.not_in([a, b]))
    for _ in range(max_depth):
        side = 0 if len(frontier[0]) <= len(frontier[1]) else 1
        if not frontier[side]:
            return None
        nxt = set()
        for x, y in ((R.source_entity_id, R.target_entity_id), (R.target_entity_id, R.source_entity_id)):
            rows = db.execute(select(x, y).where(x.in_(frontier[side]), y.not_in(skip), R.evidence_state != "hypothetical")
                              .order_by(R.confidence.desc(), R.id).limit(budget))
            for near, far in rows:
                if far not in seen[side]:
                    seen[side][far] = near
                    nxt.add(far)
        if meet := sorted(nxt & seen[1 - side].keys()):
            left, right, m = [], [], meet[0]
            n = m
            while n is not None:
                left.append(n)
                n = seen[0][n]
            n = seen[1][m]
            while n is not None:
                right.append(n)
                n = seen[1][n]
            return left[::-1] + right
        frontier[side] = nxt
    return None


def dependents(db: Session, root: str, depth: int = 6, limit: int = 3000) -> tuple[dict[str, dict], bool]:
    """Everything that relies on `root`, breadth first, keeping one shortest path per entity."""
    found: dict[str, dict] = {root: {"depth": 0, "via": [], "edges": []}}
    frontier, truncated = [root], False
    for d in range(1, depth + 1):
        if not frontier:
            break
        rows = db.execute(select(R.id, R.source_entity_id, R.target_entity_id).where(R.type == "depends_on", R.target_entity_id.in_(frontier))
                          .order_by(R.confidence.desc(), R.id)).all()
        links = defaultdict(list)
        for rid, src, tgt in rows:
            links[src].append((rid, tgt))
        frontier = []
        for src, ls in links.items():
            if src in found:
                continue
            if len(found) > limit:
                truncated = True
                break
            found[src] = {"depth": d, "via": [t for _, t in ls], "edges": [r for r, _ in ls]}
            frontier.append(src)
    return found, truncated
