"""What is happening: the briefing, the map and the timeline."""

from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import Integer, String, and_, cast, func, or_, select, text
from sqlalchemy.orm import Session, aliased

from app.models import Entity, Evidence, Relationship, Source

from . import out
from .plain import day, join

E, R = Entity, Relationship
EU = set("AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE".split())


def seg(text_: str, entity: str | None = None, state: str | None = None) -> dict:
    return {"text": text_, "entity": entity, "state": state}


def incident_filter(country: str | None = None, sector: str | None = None, kind: str | None = None, since: datetime | None = None,
                    until: datetime | None = None, countries: list[str] | None = None) -> list:
    f = [E.type == "incident"]
    if country:
        f.append(E.meta["countries"].contains([country]))
    if countries is not None:
        f.append(or_(*[E.meta["countries"].contains([c]) for c in countries]) if countries else text("false"))
    if sector:
        f.append(E.meta["sectors"].contains([sector]))
    if kind:
        f.append(E.meta["kinds"].contains([kind]))
    if since:
        f.append(E.first_seen >= since)
    if until:
        f.append(E.first_seen < until)
    return f


def world(db: Session, **filters) -> dict[str, Any]:
    """Incidents per country. Recent press reports are counted apart, because their location is inferred from text."""
    iso = func.jsonb_array_elements_text(E.meta["countries"]).label("iso")
    recent = func.coalesce(E.meta["recent"].as_boolean(), False).label("recent")
    s = select(E.id, iso, recent).where(*incident_filter(**filters)).subquery()
    rows = db.execute(select(s.c.iso, s.c.recent, func.count()).group_by(s.c.iso, s.c.recent))
    tally: dict[str, dict[str, int]] = defaultdict(lambda: {"recorded": 0, "press": 0})
    for i, r, n in rows:
        tally[i]["press" if r else "recorded"] = n
    base = select(func.count()).select_from(E).where(*incident_filter(**filters))
    total = db.scalar(base)
    nowhere = db.scalar(base.where(func.jsonb_array_length(E.meta["countries"]) == 0))
    return {"countries": [{"iso": k, **v} for k, v in sorted(tally.items())], "total": total, "withoutCountry": nowhere}


def timeline(db: Session, country: str | None = None, sector: str | None = None, kind: str | None = None) -> dict[str, Any]:
    """Monthly counts since 2010. Incidents known only to the year are kept apart instead of piling up in January."""
    month = func.to_char(E.first_seen, "YYYY-MM").label("m")
    f = [*incident_filter(country, sector, kind), E.first_seen >= datetime(2010, 1, 1, tzinfo=UTC)]
    dated = E.meta["date_precision"].as_string() == "day"
    recent = func.coalesce(E.meta["recent"].as_boolean(), False)
    months = {}
    for m, r, n in db.execute(select(month, recent, func.count()).where(*f, dated).group_by(month, recent)):
        months.setdefault(m, {"recorded": 0, "press": 0, "exploited": 0})["press" if r else "recorded"] = n
    for m, n in db.execute(select(func.substr(E.meta["kev_added"].as_string(), 1, 7).label("m"), func.count())
                           .where(E.type == "vulnerability", E.meta["kev_added"].as_string().is_not(None)).group_by("m")):
        months.setdefault(m, {"recorded": 0, "press": 0, "exploited": 0})["exploited"] = n
    years = {int(y): n for y, n in db.execute(select(func.extract("year", E.first_seen).cast(Integer).label("y"), func.count())
                                              .where(*f, E.meta["date_precision"].as_string() == "year").group_by("y"))}
    ends = db.scalar(select(func.max(E.first_seen)).where(E.key.like("eurepoc:%")))
    starts = db.scalar(select(func.min(E.first_seen)).where(E.key.like("news:%")))
    return {"months": [{"month": m, **v} for m, v in sorted(months.items())], "yearOnly": years,
            "gap": {"from": ends, "to": starts} if ends and starts and starts - ends > timedelta(days=45) else None}


def warned_by_many(db: Session, since: datetime) -> list[tuple[Entity, list[str], list[str]]]:
    """Flaws that several national agencies warned about independently: the strongest cross-source signal here."""
    adv, vul = aliased(E), aliased(E)
    rows = db.execute(select(vul, func.array_agg(func.distinct(adv.meta["publisher"].as_string())), func.array_agg(func.distinct(R.evidence_id)))
                      .join(R, R.target_entity_id == vul.id).join(adv, adv.id == R.source_entity_id)
                      .where(vul.type == "vulnerability", adv.type == "advisory", R.type == "related_to", adv.first_seen >= since)
                      .group_by(vul.id).having(func.count(func.distinct(adv.meta["publisher"].as_string())) >= 2))
    found = [(v, sorted(a), [x for x in ev if x]) for v, a, ev in rows]
    return sorted(found, key=lambda x: (-len(x[1]), -((x[0].meta.get("cvss") or {}).get("score") or 0), x[0].key))


def briefing(db: Session, country: str | None = None) -> dict[str, Any]:
    now = datetime.now(UTC)
    week, fortnight, month = now - timedelta(days=7), now - timedelta(days=14), now - timedelta(days=30)
    exploited = db.scalars(select(E).where(E.type == "vulnerability", E.meta["kev_added"].as_string() >= week.date().isoformat())
                           .order_by(E.first_seen.desc(), E.key)).all()
    lead: list[dict] = []
    if exploited:
        makers = Counter(v.meta.get("vendor") for v in exploited if v.meta.get("vendor"))
        top, n = makers.most_common(1)[0]
        lead.append(seg("Attackers are using "))
        lead.append(seg(f"{len(exploited)} newly confirmed security flaw{'s' if len(exploited) > 1 else ''}", state="observed"))
        lead.append(seg(f". {'Half' if n * 2 == len(exploited) else 'Most' if n * 2 > len(exploited) else str(n)} are in " if n > 2 else ". They affect software from "))
        lead.append(seg(f"{top} products" if n > 2 else join([m for m, _ in makers.most_common(3)])))
        lead.append(seg("."))
    else:
        latest = db.scalar(select(func.max(E.meta["kev_added"].as_string())).where(E.type == "vulnerability"))
        lead.append(seg("No newly exploited flaws were confirmed in the past seven days."))
        if latest:
            lead.append(seg(f" The latest was added on {day(datetime.fromisoformat(latest))}."))

    many = warned_by_many(db, fortnight)
    developments: list[dict] = []
    covered: set[str] = set()
    for v, agencies, evidence in many[:3]:
        covered.add(v.id)
        developments.append({"entity": out.entity(v), "headline": f"{len(agencies)} agencies warn about {product_name(v)}",
                             "note": join(agencies[:3] + ([f"{len(agencies) - 3} more"] if len(agencies) > 3 else []))
                                     + (". Attackers are using it." if v.meta.get("exploited") else "."),
                             "state": "observed", "at": v.first_seen, "sources": len(evidence), "kind": "warning"})
    press = db.scalars(select(E).where(E.type == "incident", E.key.like("news:%"), E.first_seen >= fortnight).order_by(E.first_seen.desc(), E.key).limit(40)).all()
    counts = dict(db.execute(select(Evidence.entity_id, func.count()).where(Evidence.entity_id.in_([p.id for p in press])).group_by(Evidence.entity_id)).tuples().all())
    for p in press:
        developments.append({"entity": out.entity(p), "headline": p.name, "note": p.meta.get("outlet") or "Press report", "state": "reported",
                             "at": p.first_seen, "sources": counts.get(p.id, 1), "kind": "incident"})
    by_maker: dict[str, list[Entity]] = defaultdict(list)
    for v in exploited:
        if v.id not in covered:
            by_maker[v.meta.get("vendor") or v.key].append(v)
    for maker, vs in by_maker.items():
        products = list(dict.fromkeys(product_name(v) for v in vs))
        developments.append({"entity": out.entity(vs[0]), "headline": f"{product_name(vs[0])}: flaw used in attacks" if len(vs) == 1 else f"{maker}: {len(vs)} flaws used in attacks",
                             "note": "Confirmed by CISA" if len(vs) == 1 else f"{join(products[:2] + ([f'{len(products) - 2} more'] if len(products) > 2 else []))}. Confirmed by CISA",
                             "state": "observed", "at": vs[0].first_seen, "sources": len(vs), "kind": "exploited", "maker": maker if len(vs) > 1 else None})

    near = None
    if country and (c := db.scalar(select(E).where(E.type == "country", E.key == country))):
        near = {"entity": out.entity(c)} | country_summary(db, country)
        local = [d for d in developments if country in (d["entity"].meta.get("countries") or [])]
        for d in local:
            d["near"] = True
    last = db.scalar(select(func.max(Source.last_success_at)).where(Source.id != "synthetic-demo"))
    return {"asOf": last, "live": last is not None, "lead": lead, "developments": developments, "near": near,
            "exploitedThisWeek": [v.id for v in exploited], "windowDays": {"exploited": 7, "reports": 14, "near": (now - month).days}}


def product_name(v: Entity) -> str:
    vendor, product = v.meta.get("vendor") or "", v.meta.get("product") or ""
    if not product:
        return v.name
    if product.lower().startswith("multiple"):
        return f"several {vendor} products"
    if len(product) > 60:  # some catalogue entries list several long product names
        product = product.split(" and ")[0].split(",")[0]
    return product if product.lower().startswith(vendor.lower()) else f"{vendor} {product}".strip()


def country_summary(db: Session, iso: str) -> dict[str, Any]:
    now = datetime.now(UTC)
    f = incident_filter(country=iso)
    recorded = and_(*f, E.key.like("eurepoc:%"))
    kinds, sectors = (
        [(k, n) for k, n in db.execute(select(func.jsonb_array_elements_text(E.meta[key]).label("k"), func.count()).where(recorded).group_by("k").order_by(func.count().desc()))]
        for key in ("kinds", "sectors"))
    span = db.execute(select(func.count(), func.min(E.first_seen), func.max(E.first_seen)).where(recorded)).one()
    recent = db.scalars(select(E).where(*f, E.key.like("news:%"), E.first_seen >= now - timedelta(days=30)).order_by(E.first_seen.desc()).limit(6)).all()
    past = db.scalars(select(E).where(recorded).order_by(E.first_seen.desc().nulls_last(), E.key).limit(6)).all()
    warnings = db.scalars(select(E).where(E.type == "advisory", E.meta["publisher_country"].as_string() == iso).order_by(E.first_seen.desc()).limit(4)).all()
    agency = next((w.meta["publisher"].replace("CISA industrial advisories", "CISA") for w in warnings), None)
    if not warnings and iso in EU:
        warnings = db.scalars(select(E).where(E.type == "advisory", E.meta["publisher"].as_string() == "CERT-EU").order_by(E.first_seen.desc()).limit(4)).all()
        agency = "CERT-EU" if warnings else None
    return {"recorded": span[0], "from": span[1], "to": span[2], "kinds": kinds, "sectors": sectors[:6], "recent": [out.entity(x) for x in recent],
            "past": [out.entity(x) for x in past], "warnings": [out.entity(x) for x in warnings], "agency": agency}


def sector_pulse(db: Session) -> list[dict[str, Any]]:
    k = func.jsonb_array_elements_text(E.meta["sectors"]).label("k")
    s = select(k, E.first_seen, E.key).where(E.type == "incident").subquery()
    rows = db.execute(select(s.c.k, func.count(), func.count().filter(cast(s.c.key, String).like("news:%"))).group_by(s.c.k).order_by(func.count().desc()))
    ids = {n: i for i, n in db.execute(select(E.id, E.key).where(E.type == "sector"))}
    return [{"name": n, "id": ids.get(n), "total": t, "press": p} for n, t, p in rows]


def incidents(db: Session, limit: int = 40, offset: int = 0, **filters) -> dict[str, Any]:
    f = incident_filter(**filters)
    rows = db.scalars(select(E).where(*f).order_by(E.first_seen.desc().nulls_last(), E.id).limit(min(limit, 100)).offset(offset)).all()
    return {"total": db.scalar(select(func.count()).select_from(E).where(*f)), "items": [out.entity(r) for r in rows]}
