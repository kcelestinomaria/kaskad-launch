"""Hypothetical disruption: walk the recorded dependencies outward from one starting point.

The result is a list of things that rely on it, not a forecast. Every rule applied is returned as an assumption."""

from collections import Counter
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.graph.service import dependents, source_names
from app.models import Entity, Relationship
from app.services import out


def starting_points(db: Session) -> list[dict[str, Any]]:
    n = func.count().label("n")
    rows = db.execute(select(Entity, n).join(Relationship, Relationship.target_entity_id == Entity.id).where(Relationship.type == "depends_on")
                      .group_by(Entity.id).order_by(Entity.synthetic, n.desc())).all()
    return [{"entity": out.entity(e), "dependents": c} for e, c in rows]


def run(db: Session, entity_id: str, event: str = "unavailable", depth: int = 6) -> dict[str, Any] | None:
    root = db.get(Entity, entity_id)
    if not root:
        return None
    found, truncated = dependents(db, entity_id, min(max(depth, 1), 8))
    ents = {e.id: e for e in db.scalars(select(Entity).where(Entity.id.in_(found)))}
    names = source_names(db)
    edge_ids = [r for f in found.values() for r in f["edges"]]
    edges = db.scalars(select(Relationship).where(Relationship.id.in_(edge_ids))).all()
    makers = {s: t for s, t in db.execute(select(Relationship.source_entity_id, Entity.name).join(Entity, Entity.id == Relationship.target_entity_id)
                                          .where(Relationship.type == "supplied_by", Relationship.source_entity_id.in_(found)))}
    direct = {i for i, f in found.items() if f["depth"] == 1}
    items = []
    for i, f in found.items():
        e = ents[i]
        # With several dependencies the loss of one may be only partial. Say so instead of guessing a percentage.
        items.append({"id": i, "name": e.name, "type": e.type, "depth": f["depth"], "via": f["via"], "maker": makers.get(i),
                      "service": e.meta.get("service"), "synthetic": e.synthetic})
    items.sort(key=lambda x: (x["depth"], (x["maker"] or "~").lower(), x["name"].lower()))
    affected = len(items) - 1
    states = Counter(e.evidence_state for e in edges)
    known_out = db.scalar(select(func.count()).select_from(Relationship).where(Relationship.type == "depends_on", Relationship.source_entity_id == entity_id)) or 0
    assumptions = [
        "Every recorded dependency is treated as essential. In reality many have backups, workarounds or manual routines.",
        "No timing is estimated. The order shows distance in the dependency chain, not hours or days.",
    ]
    assumptions.append("The starting point is assumed to be fully out of service." if event == "unavailable" else
                       "A compromised component is assumed to put everything containing it at risk. Whether it can really be attacked depends on version and setup.")
    unknown = ["Dependencies nobody has published or contributed are missing, so the real picture is larger."]
    if root.synthetic:
        unknown.append("This is an invented region. The result says nothing about any real place.")
    else:
        unknown.append("The records do not say which organisations use each affected product.")
        unknown.append("Many products may have been fixed or replaced since the dependency was recorded.")
    if not known_out:
        unknown.append(f"KASKAD has no record of what {root.name} itself relies on.")
    makers_n = len({x["maker"] for x in items if x["maker"] and x["depth"] > 0})
    verb = "stopped working" if event == "unavailable" else "were compromised"
    if affected:
        text = f"If {root.name} {verb}, {len(direct):,} {'service that relies' if len(direct) == 1 else 'services that rely'} on it directly could be affected" + (
            f", and {affected - len(direct):,} more further down the chain." if affected > len(direct) else ".")
        if makers_n > 1 and not root.synthetic:
            text = f"If {root.name} {verb}, {affected:,} products from {makers_n:,} makers could be exposed, because they contain it."
    else:
        text = f"KASKAD has no recorded dependency on {root.name}. That means nobody has documented one here, not that none exists."
    return {"root": out.entity(root), "event": event, "summary": text, "affected": affected, "makers": makers_n, "items": items,
            "edges": [out.relationship(e, names) for e in edges], "states": dict(states), "assumptions": assumptions, "unknown": unknown,
            "truncated": truncated, "synthetic": root.synthetic}
