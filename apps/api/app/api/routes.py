import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, aliased

from app.ai import agent
from app.core.config import settings
from app.core.db import SessionLocal, get_db
from app.core.security import operator, scheduler, workspace
from app.graph import service as graph
from app.investigations import analysis, reports
from app.models import (
    AuditLog,
    Entity,
    Evidence,
    Finding,
    IngestionRun,
    Investigation,
    InvestigationItem,
    Relationship,
    Report,
    Source,
)
from app.scenarios import service as scenarios
from app.schemas import (
    Analysis,
    EntityOut,
    FindingIn,
    GraphOut,
    InvestigationIn,
    InvestigationPatch,
    ReportIn,
    State,
)
from app.services import out, overview
from app.services.plain import TYPE, explain
from app.services.search import escape, search

api = APIRouter(prefix="/api")
log = logging.getLogger(__name__)
DB = Annotated[Session, Depends(get_db)]
WS = Annotated[str, Depends(workspace)]
E, R = Entity, Relationship
ISO = Annotated[str | None, Query(pattern="^[A-Z]{2}$")]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=100_000)]


def need(value, what: str):
    if value is None:
        raise HTTPException(404, f"{what} not found.")
    return value


# ---------------------------------------------------------------- public intelligence

@api.get("/live")
def live() -> dict[str, bool]:
    """For frequent probes. It must not touch the database, or a hosted one could never go to sleep."""
    return {"ok": True}


@api.get("/health")
def health(db: DB) -> dict[str, Any]:
    return {"ok": True, "entities": db.scalar(select(func.count()).select_from(E)), "ai": settings().ai_enabled}


@api.get("/sources")
def sources(db: DB) -> list[dict[str, Any]]:
    now = datetime.now(UTC)
    last = {r.source_id: r for r in db.scalars(select(IngestionRun).distinct(IngestionRun.source_id).order_by(IngestionRun.source_id, IngestionRun.started_at.desc()))}
    counts = {s: n for s, n in db.execute(select(Evidence.source_id, func.count()).group_by(Evidence.source_id))}
    newest = {s: d for s, d in db.execute(select(Evidence.source_id, func.max(Evidence.published_at)).group_by(Evidence.source_id))}
    links = {s: n for s, n in db.execute(select(R.source_id, func.count()).group_by(R.source_id))}
    rows = []
    for s in db.scalars(select(Source).order_by(Source.name)):
        run = last.get(s.id)
        rows.append({"id": s.id, "name": s.name, "url": s.url, "description": s.description, "licence": s.licence, "country": s.publisher_country, "coverage": s.coverage_note,
                     "freshness": "current" if s.id in {"kaskad", "synthetic-demo"} else out.freshness(s, now), "lastSuccessAt": s.last_success_at, "newestRecordAt": newest.get(s.id),
                     "documents": counts.get(s.id, 0), "links": links.get(s.id, 0),
                     "lastRun": {"status": run.status, "startedAt": run.started_at, "finishedAt": run.finished_at, "records": run.records, "unchanged": run.unchanged,
                                 "errors": run.errors[:5], "errorCount": len(run.errors)} if run else None})
    return rows


@api.get("/briefing")
def briefing(db: DB, country: ISO = None) -> dict[str, Any]:
    return overview.briefing(db, country)


@api.get("/world")
def world(db: DB, sector: str | None = None, kind: str | None = None, since: datetime | None = None, until: datetime | None = None) -> dict[str, Any]:
    return overview.world(db, sector=sector, kind=kind, since=since, until=until)


@api.get("/timeline")
def timeline(db: DB, country: ISO = None, sector: str | None = None, kind: str | None = None) -> dict[str, Any]:
    return overview.timeline(db, country, sector, kind)


@api.get("/sectors")
def sectors(db: DB) -> list[dict[str, Any]]:
    return overview.sector_pulse(db)


@api.get("/countries/{iso}")
def country(iso: str, db: DB) -> dict[str, Any]:
    from app.ingestion.places import countries
    need(countries().get(iso.upper()), "Country")
    c = db.scalar(select(E).where(E.type == "country", E.key == iso.upper()))
    return {"entity": out.entity(c) if c else None, "name": countries()[iso.upper()]["name"]} | overview.country_summary(db, iso.upper())


@api.get("/incidents")
def incidents(db: DB, country: ISO = None, sector: str | None = None, kind: str | None = None, since: datetime | None = None, until: datetime | None = None,
              limit: Limit = 40, offset: Offset = 0) -> dict[str, Any]:
    return overview.incidents(db, limit, offset, country=country, sector=sector, kind=kind, since=since, until=until)


@api.get("/entities/{id_}")
def entity(id_: str, db: DB) -> dict[str, Any]:
    e = need(db.get(E, id_), "Entity")
    evs = analysis.evidence_of(db, id_, 30)
    g = graph.neighbours(db, id_, limit=36)
    fresh = {s.id: out.freshness(s) for s in db.scalars(select(Source).where(Source.id.in_({v.source_id for v in evs})))}
    return {"entity": out.entity(e), "typeLabel": TYPE[e.type], "plain": explain(e), "evidence": [out.evidence(v) for v in evs], "freshness": fresh,
            "connections": g.totals, "neighbours": g}


@api.get("/entities/{id_}/neighbours")
def neighbours(id_: str, db: DB, types: Annotated[list[str] | None, Query()] = None, states: Annotated[list[State] | None, Query()] = None,
               minConfidence: Annotated[float, Query(ge=0, le=1)] = 0, limit: Annotated[int, Query(ge=1, le=200)] = 40, offset: Offset = 0) -> GraphOut:
    need(db.get(E, id_), "Entity")
    return graph.neighbours(db, id_, types=types, states=states, min_confidence=minConfidence, limit=limit, offset=offset)


@api.get("/graph")
def subgraph(ids: str, db: DB) -> GraphOut:
    return graph.subgraph(db, [i for i in ids.split(",") if i][:200])


@api.get("/path")
def path(a: str, b: str, db: DB) -> GraphOut:
    ids = graph.path(db, a, b)
    return graph.subgraph(db, ids) if ids else GraphOut(nodes=[], edges=[])


@api.get("/relationships/{id_}")
def relationship(id_: str, db: DB) -> dict[str, Any]:
    r = need(db.get(R, id_), "Relationship")
    ev = db.get(Evidence, r.evidence_id) if r.evidence_id else None
    return {"relationship": out.relationship(r, graph.source_names(db)), "source": out.entity(db.get(E, r.source_entity_id)), "target": out.entity(db.get(E, r.target_entity_id)),
            "evidence": out.evidence(ev) if ev else None}


@api.get("/search")
def find(db: DB, q: Annotated[str, Query(min_length=1, max_length=200)], type: Annotated[list[str] | None, Query()] = None, limit: Limit = 20) -> list[EntityOut]:
    return [out.entity(e) for e in search(db, q, type, limit)]


@api.get("/ask")
def ask(db: DB, q: Annotated[str, Query(min_length=2, max_length=500)]) -> Analysis:
    return agent.answer(db, q, analysis.ask(db, q))


@api.get("/vulnerabilities")
def vulnerabilities(db: DB, q: Annotated[str, Query(max_length=100)] = "", exploited: bool | None = None, ransomware: bool = False,
                    sort: Annotated[str, Query(pattern="^(added|severity|likelihood)$")] = "added", limit: Limit = 50, offset: Offset = 0) -> dict[str, Any]:
    f = [E.type == "vulnerability", E.description.is_not(None)]
    if q.strip():
        f += [E.search.like(f"%{escape(w)}%") for w in q.lower().split()[:6]]
    if exploited is not None:
        f.append(func.coalesce(E.meta["exploited"].as_boolean(), False) == exploited)
    if ransomware:
        f.append(E.meta["ransomware"].as_boolean())
    key = {"added": func.coalesce(E.meta["kev_added"].as_string(), func.to_char(E.first_seen, "YYYY-MM-DD")).desc().nulls_last(), "severity": E.meta[("cvss", "score")].as_float().desc().nulls_last(),
           "likelihood": E.meta[("epss", "score")].as_float().desc().nulls_last()}[sort]
    rows = db.scalars(select(E).where(*f).order_by(key, E.key.desc()).limit(limit).offset(offset)).all()
    return {"total": db.scalar(select(func.count()).select_from(E).where(*f)), "items": [out.entity(v) for v in rows]}


@api.get("/vulnerabilities/field")
def field(db: DB) -> list[list[Any]]:
    """Compact rows for the overview plot: id, name, severity, likelihood, exploited, ransomware, date, maker."""
    m = E.meta
    rows = db.execute(select(E.id, E.name, m[("cvss", "score")].as_float(), m[("epss", "score")].as_float(), func.coalesce(m["exploited"].as_boolean(), False),
                             func.coalesce(m["ransomware"].as_boolean(), False), m["kev_added"].as_string(), m["vendor"].as_string())
                      .where(E.type == "vulnerability", m["cvss"].is_not(None), m["epss"].is_not(None), m[("epss", "score")].as_float().is_not(None), m[("cvss", "score")].as_float().is_not(None)))
    return [list(r) for r in rows]


@api.get("/suppliers")
def suppliers(db: DB, q: Annotated[str, Query(max_length=100)] = "", limit: Limit = 60) -> list[dict[str, Any]]:
    product, vuln = aliased(E), aliased(R)
    flaws = func.count(func.distinct(vuln.source_entity_id)).label("flaws")
    s = (select(E, func.count(func.distinct(product.id)), flaws).join(R, R.target_entity_id == E.id).join(product, product.id == R.source_entity_id)
         .outerjoin(vuln, (vuln.target_entity_id == product.id) & (vuln.type == "affects")).where(R.type == "supplied_by").group_by(E.id))
    if q.strip():
        s = s.where(func.lower(E.name).like(f"%{escape(q.lower().strip())}%"))
    return [{"entity": out.entity(e), "products": p, "flaws": n} for e, p, n in db.execute(s.order_by(flaws.desc(), E.name).limit(limit))]


@api.get("/suppliers/{id_}/products")
def products(id_: str, db: DB) -> list[dict[str, Any]]:
    v, d, u = aliased(R), aliased(R), aliased(R)
    flaws = func.count(func.distinct(v.source_entity_id)).label("flaws")
    rows = db.execute(select(E, flaws, func.count(func.distinct(d.target_entity_id)), func.count(func.distinct(u.source_entity_id))).join(R, (R.source_entity_id == E.id) & (R.type == "supplied_by"))
                      .outerjoin(v, (v.target_entity_id == E.id) & (v.type == "affects")).outerjoin(d, (d.source_entity_id == E.id) & (d.type == "depends_on"))
                      .outerjoin(u, (u.target_entity_id == E.id) & (u.type == "depends_on"))
                      .where(R.target_entity_id == id_).group_by(E.id).order_by(flaws.desc(), E.name).limit(200))
    return [{"entity": out.entity(e), "flaws": n, "reliesOn": a, "reliedOnBy": b} for e, n, a, b in rows]


@api.get("/scenarios")
def scenario_points(db: DB) -> list[dict[str, Any]]:
    return scenarios.starting_points(db)


@api.get("/scenarios/run")
def scenario(entity: str, db: DB, event: Annotated[str, Query(pattern="^(unavailable|compromised)$")] = "unavailable", depth: Annotated[int, Query(ge=1, le=8)] = 6) -> dict[str, Any]:
    return need(scenarios.run(db, entity, event, depth), "Entity")


# ---------------------------------------------------------------- private workspace

def audit(db: Session, ws: str, action: str, subject: str = "") -> None:
    db.add(AuditLog(actor=ws[:12], action=action, subject=subject))


def mine(db: Session, ws: str, id_: str) -> Investigation:
    # Same answer whether it belongs to someone else or does not exist.
    return need(db.scalar(select(Investigation).where(Investigation.id == id_, Investigation.workspace == ws)), "Investigation")


def investigation_out(i: Investigation, full: bool = False, db: Session | None = None) -> dict[str, Any]:
    base = {"id": i.id, "title": i.title, "question": i.question, "status": i.status, "createdAt": i.created_at, "updatedAt": i.updated_at, "items": len(i.items), "findings": len(i.findings)}
    if full and db:
        ids = [x.entity_id for x in i.items]
        cited = {e for f in i.findings for e in f.evidence_ids}
        base |= {"notes": i.notes, "graph": graph.subgraph(db, ids), "order": ids,
                 "findings": [{"id": f.id, "statement": f.statement, "state": f.state, "evidenceIds": f.evidence_ids, "createdAt": f.created_at} for f in i.findings],
                 "evidence": [out.evidence(v) for v in db.scalars(select(Evidence).where(or_(Evidence.entity_id.in_(ids), Evidence.id.in_(cited))).order_by(Evidence.published_at.desc().nulls_last(), Evidence.id).limit(120))]}
    return base


@api.get("/investigations")
def list_investigations(db: DB, ws: WS) -> list[dict[str, Any]]:
    return [investigation_out(i) for i in db.scalars(select(Investigation).where(Investigation.workspace == ws).order_by(Investigation.updated_at.desc()))]


@api.post("/investigations", status_code=201)
def create_investigation(body: InvestigationIn, db: DB, ws: WS) -> dict[str, Any]:
    real = set(db.scalars(select(E.id).where(E.id.in_(body.entityIds))))
    ids = [x for x in dict.fromkeys(body.entityIds) if x in real]
    now = datetime.now(UTC)
    i = Investigation(workspace=ws, title=body.title.strip() or "Untitled", question=body.question, items=[InvestigationItem(entity_id=x, added_at=now + timedelta(microseconds=n)) for n, x in enumerate(ids)], findings=[])
    db.add(i)
    db.flush()
    audit(db, ws, "investigation.create", i.id)
    db.commit()
    return investigation_out(i, True, db)


@api.get("/investigations/{id_}")
def get_investigation(id_: str, db: DB, ws: WS) -> dict[str, Any]:
    return investigation_out(mine(db, ws, id_), True, db)


@api.patch("/investigations/{id_}")
def patch_investigation(id_: str, body: InvestigationPatch, db: DB, ws: WS) -> dict[str, Any]:
    i = mine(db, ws, id_)
    for k, v in body.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(i, k, v)
    db.commit()
    return investigation_out(i, True, db)


@api.delete("/investigations/{id_}", status_code=204)
def delete_investigation(id_: str, db: DB, ws: WS) -> Response:
    db.delete(mine(db, ws, id_))
    audit(db, ws, "investigation.delete", id_)
    db.commit()
    return Response(status_code=204)


@api.put("/investigations/{id_}/items/{entity_id}", status_code=204)
def add_item(id_: str, entity_id: str, db: DB, ws: WS) -> Response:
    i = mine(db, ws, id_)
    need(db.get(E, entity_id), "Entity")
    if entity_id not in {x.entity_id for x in i.items}:
        if len(i.items) >= 200:
            raise HTTPException(409, "An investigation holds up to 200 items.")
        i.items.append(InvestigationItem(entity_id=entity_id))
        i.updated_at = datetime.now(UTC)
        db.commit()
    return Response(status_code=204)


@api.delete("/investigations/{id_}/items/{entity_id}", status_code=204)
def remove_item(id_: str, entity_id: str, db: DB, ws: WS) -> Response:
    i = mine(db, ws, id_)
    i.items = [x for x in i.items if x.entity_id != entity_id]
    i.updated_at = datetime.now(UTC)
    db.commit()
    return Response(status_code=204)


@api.post("/investigations/{id_}/findings", status_code=201)
def add_finding(id_: str, body: FindingIn, db: DB, ws: WS) -> dict[str, Any]:
    i = mine(db, ws, id_)
    ids = list(db.scalars(select(Evidence.id).where(Evidence.id.in_(body.evidenceIds))))
    if body.state in {"observed", "reported"} and not ids:
        raise HTTPException(422, "An observed or reported finding needs at least one source. Without one, mark it as inferred.")
    i.findings.append(Finding(statement=body.statement.strip(), state=body.state, evidence_ids=ids))
    i.updated_at = datetime.now(UTC)
    db.commit()
    return investigation_out(i, True, db)


@api.delete("/investigations/{id_}/findings/{finding_id}", status_code=204)
def remove_finding(id_: str, finding_id: str, db: DB, ws: WS) -> Response:
    i = mine(db, ws, id_)
    i.findings = [f for f in i.findings if f.id != finding_id]
    db.commit()
    return Response(status_code=204)


@api.get("/investigations/{id_}/analysis")
def analyse(id_: str, db: DB, ws: WS) -> Analysis:
    i = mine(db, ws, id_)
    return analysis.investigate(db, i.title, i.question, [x.entity_id for x in i.items], i.findings)


def report_out(r: Report, full: bool = False) -> dict[str, Any]:
    base = {"id": r.id, "kind": r.kind, "title": r.title, "digest": r.digest, "createdAt": r.created_at, "investigationId": r.investigation_id}
    return base | {"body": r.body} if full else base


@api.get("/reports")
def list_reports(db: DB, ws: WS) -> list[dict[str, Any]]:
    return [report_out(r) for r in db.scalars(select(Report).where(Report.workspace == ws).order_by(Report.created_at.desc()))]


@api.post("/reports", status_code=201)
def create_report(body: ReportIn, db: DB, ws: WS) -> dict[str, Any]:
    if body.kind == "investigation":
        i = mine(db, ws, body.investigationId or "")
        a = analysis.investigate(db, i.title, i.question, [x.entity_id for x in i.items], i.findings)
    elif body.kind == "scenario":
        root = need(db.get(E, body.entityId or ""), "Entity")
        a = analysis.scenario_analysis(db, root, body.event)
    else:
        if not body.question:
            raise HTTPException(422, "A question is required.")
        a = agent.answer(db, body.question, analysis.ask(db, body.question))
    data = a.model_dump(mode="json")
    data["synthetic"] = any(e["synthetic"] for e in data["entities"])
    r = Report(workspace=ws, investigation_id=body.investigationId if body.kind == "investigation" else None, kind=body.kind, title=a.title, body=data, digest=reports.digest(data))
    db.add(r)
    db.flush()
    audit(db, ws, "report.create", r.id)
    db.commit()
    return report_out(r, True)


def my_report(db: Session, ws: str, id_: str) -> Report:
    return need(db.scalar(select(Report).where(Report.id == id_, Report.workspace == ws)), "Report")


@api.get("/reports/{id_}")
def get_report(id_: str, db: DB, ws: WS) -> dict[str, Any]:
    return report_out(my_report(db, ws, id_), True)


@api.delete("/reports/{id_}", status_code=204)
def delete_report(id_: str, db: DB, ws: WS) -> Response:
    db.delete(my_report(db, ws, id_))
    audit(db, ws, "report.delete", id_)
    db.commit()
    return Response(status_code=204)


@api.get("/reports/{id_}/export")
def export_report(id_: str, db: DB, ws: WS, format: Annotated[str, Query(pattern="^(md|json|stix)$")] = "md") -> Any:
    r = my_report(db, ws, id_)
    audit(db, ws, f"report.export.{format}", r.id)
    db.commit()
    if format == "md":
        return Response(reports.markdown(r.title, r.body, r.digest, r.created_at), media_type="text/markdown; charset=utf-8")
    if format == "json":
        return report_out(r, True)
    g = graph.subgraph(db, [e["id"] for e in r.body["entities"]]).model_dump(mode="json")
    return reports.stix(g["nodes"], g["edges"], r.created_at)


@api.get("/export/stix")
def export_graph(ids: str, db: DB) -> dict[str, Any]:
    g = graph.subgraph(db, [i for i in ids.split(",") if i][:200]).model_dump(mode="json")
    return reports.stix(g["nodes"], g["edges"])


# ---------------------------------------------------------------- operator

@api.post("/scheduled/refresh", dependencies=[Depends(scheduler)], include_in_schema=False)
def scheduled_refresh() -> dict[str, Any]:
    """Runs what is due before answering. A failure is logged, not returned: the next visit tries again, so a retry storm would only cost."""
    from app.ingestion.runner import refresh
    try:
        return {"ok": True, "sources": refresh()}
    except Exception:
        log.exception("scheduled refresh failed")
        return {"ok": False}


@api.post("/admin/ingest", status_code=202, dependencies=[Depends(operator)])
def ingest(tasks: BackgroundTasks, db: DB, source: Annotated[list[str] | None, Query()] = None) -> dict[str, str]:
    from app.ingestion.adapters import registry
    from app.ingestion.runner import run_all
    if unknown := set(source or []) - registry().keys():
        raise HTTPException(422, f"Unknown source: {', '.join(sorted(unknown))}")

    def job() -> None:
        with SessionLocal() as s:
            run_all(s, source)

    tasks.add_task(job)
    audit(db, "operator", "ingest.start", ",".join(source or ["all"]))
    db.commit()
    return {"status": "started"}

