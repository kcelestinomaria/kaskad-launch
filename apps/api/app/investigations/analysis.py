"""The investigation engine.

It answers from stored records through a fixed set of tools and returns claims, each with the evidence behind
it. The same question over the same data gives the same answer, and `trace` lists every lookup that was made.
A language model is optional (see app/ai) and never adds facts of its own."""

import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.graph import service as graph
from app.models import Entity, Evidence, Relationship
from app.scenarios import service as scenarios
from app.schemas import Analysis, Claim, Step
from app.services import out, overview
from app.services.plain import TYPE, day, explain, join, opening
from app.services.search import STOP, named, search

E, R = Entity, Relationship
VERB = {
    ("affects", True): "affects {}", ("affects", False): "is affected by {}", ("exploits", True): "has exploited {}", ("exploits", False): "has been exploited by {}",
    ("uses", True): "uses {}", ("uses", False): "is used by {}", ("targets", True): "affected {}", ("targets", False): "was named in {}",
    ("associated_with", True): "is linked to {}", ("associated_with", False): "is linked to {}", ("depends_on", True): "relies on {}",
    ("depends_on", False): "is relied on by {}", ("supplied_by", True): "is made by {}", ("supplied_by", False): "makes {}", ("operates_in", True): "operates in {}",
    ("operates_in", False): "is the location of {}", ("related_to", True): "is related to {}", ("related_to", False): "is related to {}",
}
REGIONS = {"europe": "Europe", "european": "Europe", "africa": "Africa", "african": "Africa", "asia": "Asia", "asian": "Asia", "north america": "North America",
           "south america": "South America", "latin america": "South America", "oceania": "Oceania"}
WHAT_IF = re.compile(r"what (?:if|happens if|would happen)|goes? (?:down|offline)|(?:becomes?|is|were) (?:unavailable|compromised)|fails\b|outage of", re.I)
CONNECTED = re.compile(r"connect|link(?:ed|s)? (?:to|between|with)|related|relationship between|in common", re.I)
EXPLOITED = re.compile(r"exploit|vulnerabilit|\bflaws?\b|\bcves?\b|patch", re.I)


class Builder:
    def __init__(self, db: Session, question: str):
        self.db, self.question = db, question
        self.parts: dict[str, list] = {k: [] for k in ("summary", "known", "why", "connections", "unknown", "steps")}
        self.ents: dict[str, Entity] = {}
        self.ev: dict[str, Evidence] = {}
        self.trace: list[Step] = []
        self.title, self.link, self.confidence = question, None, ""

    def step(self, tool: str, found: int, **args):
        self.trace.append(Step(tool=tool, args=args, found=found))

    def say(self, part: str, text: str, state: str = "observed", evidence: list[Evidence] = (), entities: list[Entity] = ()):
        for v in evidence:
            self.ev.setdefault(v.id, v)
        for e in entities:
            self.ents.setdefault(e.id, e)
        self.parts[part].append(Claim(text=text, state=state, evidence=[v.id for v in evidence], entities=[e.id for e in entities]))

    def evidence_for(self, e: Entity, n: int = 4) -> list[Evidence]:
        rows = evidence_of(self.db, e.id, n)
        self.step("getEvidence", len(rows), entity=e.name)
        return rows

    def done(self) -> Analysis:
        cited = [out.evidence(v) for v in self.ev.values()]
        if not self.confidence:
            publishers = {c.sourceId for c in cited}
            official = any(c.evidenceType in {"official_advisory", "technical_record"} and c.verification == "verified" for c in cited)
            self.confidence = (
                "No source in KASKAD supports an answer yet." if not cited else
                f"High for what is recorded: {len(publishers)} separate sources, including an official one." if official and len(publishers) > 1 else
                "Good for what is recorded: it rests on an official source." if official else
                f"Moderate: it rests on {'press reports' if all(c.evidenceType == 'news_report' for c in cited) else 'published research'} that KASKAD has not verified independently.")
        return Analysis(question=self.question, title=self.title, **self.parts, confidence=self.confidence, entities=[out.entity(e) for e in self.ents.values()],
                        evidence=cited, trace=self.trace, engine="rules", link=self.link, asOf=datetime.now(UTC))


def evidence_of(db: Session, id_: str, limit: int = 40) -> list[Evidence]:
    """Documents about the entity, then documents that support one of its links."""
    own = db.scalars(select(Evidence).where(Evidence.entity_id == id_).order_by(Evidence.verification.desc(), Evidence.published_at.desc().nulls_last(), Evidence.id)
                     .limit(limit)).all()
    if len(own) >= limit:
        return list(own)
    linked = db.scalars(select(Evidence).where(Evidence.id.in_(select(R.evidence_id).where(or_(R.source_entity_id == id_, R.target_entity_id == id_))),
                                               Evidence.entity_id != id_).order_by(Evidence.published_at.desc().nulls_last(), Evidence.id).limit(limit - len(own))).all()
    return [*own, *linked]


def label(e: Entity) -> str:
    return overview.product_name(e) + f" flaw {e.key}" if e.type == "vulnerability" else e.name


def describe_links(b: Builder, e: Entity, limit: int = 6) -> int:
    g = graph.neighbours(b.db, e.id, limit=60)
    b.step("getRelationships", sum(g.totals.values()), entity=e.name)
    names = {n.id: n for n in g.nodes}
    groups: dict[tuple, list] = {}
    for r in g.edges:
        if e.id in (r.source, r.target):
            other = names[r.target if r.source == e.id else r.source]
            groups.setdefault((r.type, r.source == e.id, other.type, r.state), []).append((r, other))
    order = {"exploits": 0, "affects": 1, "related_to": 2, "associated_with": 3, "targets": 4, "depends_on": 5, "supplied_by": 6}
    for (kind, forward, otype, state), rows in sorted(groups.items(), key=lambda kv: (order.get(kv[0][0], 9), -len(kv[1])))[:limit]:
        verb = VERB.get((kind, forward), "is related to {}")
        shown = [o.name for _, o in rows[:4]]
        rest = g.totals.get(otype, len(rows)) - len(shown) if len({k for k in groups if k[2] == otype}) == 1 else len(rows) - len(shown)
        ents = b.db.scalars(select(E).where(E.id.in_([o.id for _, o in rows[:4]]))).all()
        evs = b.db.scalars(select(Evidence).where(Evidence.id.in_([r.evidenceId for r, _ in rows[:4] if r.evidenceId]))).all()
        b.say("connections", f"{label(e)} {verb.format(join(shown + ([f'{rest:,} more'] if rest > 0 else [])))}.", state, evs, ents)
    return sum(g.totals.values())


def about(b: Builder, e: Entity) -> None:
    p, evs = explain(e), b.evidence_for(e)
    state = "hypothetical" if e.synthetic else "observed" if e.verification == "verified" else "reported"
    b.title = label(e)
    b.link = f"/intelligence?focus={e.id}"
    head, rest = opening(p["summary"] or f"{e.name} appears in KASKAD as: {TYPE[e.type].lower()}.")
    b.say("summary", head, state, evs, [e])
    if rest:
        b.say("known", rest, state, evs, [e])
    if p["why"]:
        b.say("why", p["why"], state, evs[:2], [e])
    m = e.meta
    if e.type == "vulnerability":
        if m.get("kev_added"):
            b.say("known", f"CISA confirmed on {day(datetime.fromisoformat(m['kev_added']))} that attackers are using it.", "observed", [v for v in evs if v.source_id == "cisa-kev"], [e])
        if c := m.get("cvss"):
            b.say("known", f"Its technical severity is {c['score']} out of 10.", "observed", [v for v in evs if v.source_id == "nvd"], [e])
        if x := m.get("epss"):
            b.say("known", f"FIRST estimates a {x['score']:.0%} chance that it is used in attacks somewhere in the next 30 days. This is not the chance that you are attacked.",
                  "inferred", [v for v in evs if v.source_id == "first-epss"], [e])
        if m.get("ransomware"):
            b.say("known", "CISA links it to ransomware attacks.", "observed", [v for v in evs if v.source_id == "cisa-kev"], [e])
        if m.get("action"):
            b.parts["steps"].append("Check whether you run the affected product and which version. Install the maker's fix or follow its instructions.")
        b.parts["unknown"] += ["Which organisations run the affected software.", "Whether any particular organisation has been attacked through it."]
    elif e.type == "incident":
        when_ = day(e.first_seen, m.get("date_precision"))
        b.say("known", f"{'Reported' if m.get('recent') else 'Dated'} {'in' if m.get('date_precision') == 'year' else 'on'} {when_}.", "reported", evs[:1], [e])
        if o := m.get("suspected_origin"):
            from app.ingestion.places import countries
            b.say("known", f"Published reports attribute it to actors in {join([countries()[c]['name'] for c in o['countries']])}. Basis: {o['basis'].lower()}.", "reported", evs[:1], [e])
        else:
            b.parts["unknown"].append("Who was responsible. KASKAD holds no attribution for this case.")
        b.parts["unknown"].append("How the attackers got in, unless the original report says so.")
        if m.get("place_meaning") == "named_in_report" and m.get("countries"):
            b.parts["unknown"].append("Whether the country named in the report is where the harm happened. KASKAD inferred it from the text.")
    elif e.type in {"threat_actor", "campaign"}:
        b.parts["unknown"].append("Who the people behind the name are. Different researchers draw the boundaries of a group differently.")
    n = describe_links(b, e)
    if not n:
        b.parts["unknown"].append(f"How {e.name} relates to anything else. No link is recorded.")
    b.parts["steps"].append("Read the original source before relying on this.")
    b.parts["steps"].append("Open the connections and check which are inferred.")


def for_country(b: Builder, c: Entity, sector: str | None = None) -> None:
    s = overview.country_summary(b.db, c.key)
    res = overview.incidents(b.db, 6, country=c.key, sector=sector)
    b.step("searchIncidents", res["total"], country=c.name, **({"sector": sector} if sector else {}))
    b.title = f"{sector + ' in ' if sector else ''}{c.name}"
    b.link = f"/?country={c.key}" + (f"&sector={sector}" if sector else "")
    recent = [i for i in res["items"] if i.meta.get("recent")] if sector else s["recent"]
    if recent:
        b.say("summary", f"{len(recent)} recent press report{'s mention' if len(recent) > 1 else ' mentions'} {c.name}{f' and {sector.lower()}' if sector else ''}.", "inferred", [], [c])
        _incident_claims(b, recent[:5])
    else:
        b.say("summary", f"KASKAD holds no press report from the past 30 days naming {c.name}{f' and {sector.lower()}' if sector else ''}. That does not mean nothing happened.", "observed", [], [c])
    past = [i for i in res["items"] if not i.meta.get("recent")] if sector else s["past"]
    n = res["total"] - len([i for i in res["items"] if i.meta.get("recent")]) if sector else s["recorded"]
    if n:
        b.say("summary", f"The research record lists {n:,} politically significant incidents there between {s['from'].year if s['from'] else '?'} and April 2024.", "reported", [], [c])
        _incident_claims(b, past[:4])
        if s["sectors"] and not sector:
            b.say("why", f"The sectors named most often are {join([k.lower() for k, _ in s['sectors'][:3]])}.", "reported", [], [c])
    for w in s["warnings"][:2]:
        we = b.db.get(E, w.id)
        b.say("known", f"{w.meta['publisher']} warned on {day(w.firstSeen)}: {w.name}", "observed", b.evidence_for(we, 1), [we])
    b.parts["unknown"] += ["Incidents that were never made public.", "Politically significant incidents from May 2024 until KASKAD began reading press feeds. No open dataset covers them yet."]
    b.parts["steps"] += [f"Select {c.name} on the map to see its record by year and sector.", "Open an incident to read its original reports."]


def plural(word: str) -> str:
    if word in {"software", "malware", "infrastructure"}:
        return word
    return word[:-1] + "ies" if word.endswith("y") else word + "s"


def _incident_claims(b: Builder, items) -> None:
    ents = {e.id: e for e in b.db.scalars(select(E).where(E.id.in_([i.id for i in items])))}
    for i in items:
        e = ents[i.id]
        when_ = day(e.first_seen, e.meta.get("date_precision"))
        b.say("known", f"{e.name}{'' if e.name.endswith('.') else '.'}" + ("" if str(e.first_seen.year if e.first_seen else '') in e.name else f" ({when_})"), "reported",
              evidence_of(b.db, e.id, 2), [e])


def exploited(b: Builder, vendor: Entity | None = None) -> None:
    q = select(E).where(E.type == "vulnerability", E.meta["kev_added"].as_string().is_not(None))
    if vendor:
        q = q.where(func.lower(E.meta["vendor"].as_string()) == vendor.name.lower())
    total = b.db.scalar(select(func.count()).select_from(q.subquery()))
    rows = b.db.scalars(q.order_by(E.meta["kev_added"].as_string().desc(), E.key.desc()).limit(8)).all()
    b.step("searchEntities", total, type="vulnerability", exploited=True, **({"maker": vendor.name} if vendor else {}))
    who = f" in {vendor.name} products" if vendor else ""
    b.title, b.link = f"Flaws used in attacks{who}", "/exposure" + (f"?q={vendor.name}" if vendor else "")
    if not rows:
        b.say("summary", f"KASKAD has no confirmed case of attackers using a flaw{who}.", "observed", [], [vendor] if vendor else [])
        return
    month = (datetime.now(UTC) - timedelta(days=30)).date().isoformat()
    n = b.db.scalar(select(func.count()).select_from(q.where(E.meta["kev_added"].as_string() >= month).subquery()))
    b.say("summary", f"CISA has confirmed {total:,} flaws{who} as used in attacks. {n} of them were added in the past 30 days.", "observed", evidence_of(b.db, rows[0].id, 1), [vendor] if vendor else [])
    for v in rows:
        c = (v.meta.get("cvss") or {}).get("score")
        b.say("known", f"{v.name}, added {day(datetime.fromisoformat(v.meta['kev_added']))}{f', severity {c} out of 10' if c else ''}.", "observed", evidence_of(b.db, v.id, 2), [v])
    b.say("why", "A flaw on this list is not theoretical: someone has already used it against a real target. Fixing these first removes the most immediate danger.", "observed", [], [])
    b.parts["unknown"] += ["Who was attacked. The catalogue does not say.", "Flaws being used that nobody has reported yet."]
    b.parts["steps"] += ["Search the list for the products you use.", "Install the maker's fix for anything you find."]


def connection(b: Builder, a: Entity, c: Entity) -> None:
    ids = graph.path(b.db, a.id, c.id)
    b.step("traceConnection", len(ids or []), start=a.name, end=c.name, depth=4)
    b.title = f"{label(a)} and {label(c)}"
    if not ids:
        b.say("summary", f"KASKAD has no recorded chain of links between {label(a)} and {label(c)} within four steps. Shared countries and sectors were ignored, because they join almost everything.",
              "observed", [], [a, c])
        b.parts["unknown"].append("Whether a link exists that no source has published.")
        return
    ents = {e.id: e for e in b.db.scalars(select(E).where(E.id.in_(ids)))}
    g = graph.subgraph(b.db, ids)
    b.link = f"/intelligence?focus={a.id}&with={','.join(ids[1:])}"
    middle = len(ids) - 2
    b.say("summary", f"{label(a)} and {label(c)} are {'directly linked' if not middle else f'linked through {join([ents[i].name for i in ids[1:-1]])}'} in published records.", "inferred", [], [a, c])
    for x, y in zip(ids, ids[1:], strict=False):
        r = next(r for r in g.edges if {r.source, r.target} == {x, y})
        ev = b.db.get(Evidence, r.evidenceId) if r.evidenceId else None
        b.say("connections", f"{label(ents[r.source])} {VERB[(r.type, True)].format(label(ents[r.target]))}.", r.state, [ev] if ev else [], [ents[r.source], ents[r.target]])
    b.say("why", "A chain of links shows how two records meet. It is not evidence of common control, cooperation or cause.", "observed", [], [])
    b.parts["steps"].append("Check each step in the chain. The whole is no stronger than its weakest link.")


def what_if(b: Builder, root: Entity | None) -> None:
    event = "compromised" if re.search(r"compromis|hack|backdoor", b.question, re.I) else "unavailable"
    if not root:
        points = scenarios.starting_points(b.db)
        b.step("traceDependencies", len(points))
        real = [p for p in points if not p["entity"].synthetic]
        demo = next((p for p in points if p["entity"].synthetic and "cloud" in p["entity"].name.lower()), None)
        ask_cloud = re.search(r"cloud|telecom|network|power|electric", b.question, re.I)
        pick = demo if ask_cloud and demo else (real or points or [None])[0]
        if not pick:
            b.say("summary", "KASKAD has no dependency data yet.", "observed")
            return
        root = b.db.get(E, pick["entity"].id)
        if root.synthetic:
            b.say("summary", "Real cloud and telecom dependencies are rarely published, so KASKAD shows this with an invented region.", "hypothetical", [], [])
    s = scenarios.run(b.db, root.id, event)
    b.step("traceDependencies", s["affected"], entity=root.name, depth=6)
    b.title, b.link = f"What if {root.name} {'went down' if event == 'unavailable' else 'were compromised'}?", f"/scenarios?start={root.id}&event={event}"
    b.say("summary", s["summary"], "hypothetical", evidence_of(b.db, root.id, 2), [root])
    direct = sum(i["depth"] == 1 for i in s["items"])
    near = b.db.scalars(select(E).where(E.id.in_([i["id"] for i in s["items"] if i["depth"] == 1][:6]))).all()
    if near:
        b.say("connections", f"Directly exposed: {join([e.name for e in near[:5]] + ([f'{direct - 5:,} more'] if direct > 5 else []))}.", "hypothetical",
              [v for e in near[:3] for v in evidence_of(b.db, e.id, 1)], near)
    b.say("why", "This shows what relies on what. It is a thought experiment, not a forecast.", "hypothetical", [], [])
    b.parts["unknown"] += s["unknown"]
    b.parts["steps"] += ["Open the scenario to follow each path."]
    b.confidence = "This is hypothetical. Confidence applies to the recorded dependencies, not to the outcome."


def scenario_analysis(db: Session, root: Entity, event: str) -> Analysis:
    b = Builder(db, f"What if {root.name} {'went down' if event == 'unavailable' else 'were compromised'}?")
    what_if(b, root)
    return b.done()


def news(b: Builder, region: str | None, sector: str | None) -> None:
    from app.ingestion.places import countries
    isos = [i for i, r in countries().items() if r["continent"] == region] if region else None
    res = overview.incidents(b.db, 8, countries=isos, sector=sector, since=datetime.now(UTC) - timedelta(days=30))
    b.step("searchIncidents", res["total"], region=region or "world", days=30, **({"sector": sector} if sector else {}))
    place = region or "the world"
    b.title = f"{sector + ' in ' if sector else 'What is happening in '}{place}"
    b.link = "/" + (f"?sector={sector}" if sector else "")
    n = res["total"]
    topic = f" about {sector.lower()}" if sector else ""
    b.say("summary", f"KASKAD holds {n} press report{'s' if n != 1 else ''} of cyber incidents{topic} from the past 30 days{f' naming a country in {region}' if region else ''}." if n else
          f"KASKAD holds no press report{topic} from the past 30 days{f' naming a country in {region}' if region else ''}. That does not mean nothing happened.", "reported" if n else "observed")
    _incident_claims(b, res["items"])
    for v, agencies, _ in overview.warned_by_many(b.db, datetime.now(UTC) - timedelta(days=14))[:2]:
        b.say("why", f"{len(agencies)} agencies ({join(agencies[:3] + ([f'{len(agencies) - 3} more'] if len(agencies) > 3 else []))}) have warned about the same flaw in {overview.product_name(v)}.", "observed", evidence_of(b.db, v.id, 3), [v])
    if n < 3:
        past = overview.incidents(b.db, 4, countries=isos, sector=sector, until=datetime(2024, 5, 1, tzinfo=UTC))
        if past["total"]:
            b.say("known", f"The research record up to April 2024 lists {past['total']:,} incidents{topic} there. The latest follow.", "reported")
            _incident_claims(b, past["items"])
    b.parts["unknown"] += ["Incidents that were never made public.", "Events reported only by outlets KASKAD does not read."]
    b.parts["steps"] += ["Open a report to see its original source.", "Pick a country on the map to narrow this down."]


def ask(db: Session, question: str) -> Analysis:
    question = re.sub(r"\s+", " ", question).strip()[:500]
    b = Builder(db, question)
    found = named(db, question)
    b.step("searchEntities", len(found), query=question)
    from app.ingestion.places import SECTORS, WORDS, find_countries
    if not any(e.type == "country" for e in found):
        caps = " ".join(w if w in {"us", "in", "it", "is"} else w[:1].upper() + w[1:] for w in question.split())
        isos = [i for i, w in find_countries(caps) if w in question or w.lower() != w and len(w) > 3]
        found += db.scalars(select(E).where(E.type == "country", E.key.in_(isos))).all() if isos and WORDS else []
    low = question.lower()
    sector = next((s for s, p in SECTORS.items() if s != "Technology" and re.search(rf"(?<!\w)(?:{p})", low)), None)
    if re.search(r"\benergy|\bpower\b", low):
        sector = "Energy"
    region = next((r for w, r in REGIONS.items() if re.search(rf"\b{w}\b", low)), None)
    land = next((e for e in found if e.type == "country"), None)
    things = [e for e in found if e.type not in {"country", "sector"}]

    if CONNECTED.search(question) and len(things) >= 2:
        connection(b, things[0], things[1])
    elif WHAT_IF.search(question):
        what_if(b, next((e for e in things if e.type in {"software", "infrastructure", "organisation", "technology"}), None))
    elif things and things[0].type == "organisation" and EXPLOITED.search(question):
        exploited(b, things[0])
    elif things:
        about(b, things[0])
        b.ents |= {e.id: e for e in things[1:4]}
    elif land:
        for_country(b, land, sector)
    elif EXPLOITED.search(question):
        exploited(b)
    elif CONNECTED.search(question):
        links = db.scalars(select(R).where(R.source_id == "kaskad").order_by(R.confidence.desc(), R.last_seen.desc(), R.id).limit(6)).all()
        b.step("getRelationships", len(links), type="related_to", state="inferred")
        b.title = "Links between recent incidents"
        b.say("summary", f"KASKAD sees {len(links)} possible link{'s' if len(links) != 1 else ''} between recent press reports. None is confirmed." if links else
              "KASKAD found no overlap between recent press reports.", "inferred")
        for r in links:
            a, c = db.get(E, r.source_entity_id), db.get(E, r.target_entity_id)
            b.say("connections", f"“{a.name}” and “{c.name}”. {r.rationale}", "inferred", [*evidence_of(db, a.id, 1), *evidence_of(db, c.id, 1)], [a, c])
        b.parts["unknown"].append("Whether the reports describe the same event. Only the original outlets can settle that.")
        b.parts["steps"].append("Name two things to compare, for example “Is Akira connected to Cisco?”")
    elif region or sector or re.search(r"happening|news|latest|recent|today|this week|world|incident|attack", low):
        news(b, region, sector)
    else:
        hits = search(db, " ".join(w for w in re.findall(r"[\w.-]+", question) if w.lower() not in STOP) or question, limit=6)
        b.step("searchEntities", len(hits), query=question, mode="text")
        if hits:
            about(b, hits[0])
            b.ents |= {e.id: e for e in hits[1:]}
        else:
            b.title = "Nothing found"
            b.say("summary", "KASKAD has no record that matches this question.", "observed")
            b.parts["unknown"].append("Whether this exists outside the sources KASKAD reads.")
            b.parts["steps"] += ["Try a product, a country, a group or a CVE number.", "Check the spelling, or use fewer words."]
    return b.done()


def investigate(db: Session, title: str, question: str, ids: list[str], findings: list) -> Analysis:
    """Analyse the entities an analyst has pinned: each one, then every recorded link among them."""
    b = Builder(db, question or title)
    b.title = title
    ents = list(db.scalars(select(E).where(E.id.in_(ids)).order_by(E.type, E.name)))
    b.step("getEntity", len(ents), ids=len(ids))
    if not ents:
        b.say("summary", "This investigation has no entities yet, so there is nothing to analyse.", "observed")
        b.parts["steps"].append("Search for something and choose “Add to investigation”.")
        return b.done()
    synthetic = [e for e in ents if e.synthetic]
    counts: dict[str, int] = {}
    for e in ents:
        counts[TYPE[e.type].lower()] = counts.get(TYPE[e.type].lower(), 0) + 1
    b.say("summary", f"This investigation holds {len(ents)} record{'s' if len(ents) > 1 else ''}: {join([f'{n} {plural(t) if n > 1 else t}' for t, n in counts.items()])}.", "observed", [], ents[:8])
    for e in sorted(ents, key=lambda e: e.type not in {"vulnerability", "incident", "campaign", "threat_actor"})[:12]:
        p, evs = explain(e), b.evidence_for(e, 3)
        state = "hypothetical" if e.synthetic else "observed" if e.verification == "verified" else "reported"
        if p["summary"]:
            # Many descriptions already open with the name.
            text = p["summary"] if p["summary"].lower().startswith(e.name.lower()) else f"{label(e)}: {p['summary']}"
            b.say("known", text, state, evs, [e])
        if e.type == "vulnerability" and p["why"]:
            b.say("why", f"{label(e)}: {p['why']}", state, evs[:2], [e])
    g = graph.subgraph(db, [e.id for e in ents])
    b.step("getRelationships", len(g.edges), among=len(ents))
    byid = {e.id: e for e in ents}
    for r in g.edges[:30]:
        ev = db.get(Evidence, r.evidenceId) if r.evidenceId else None
        b.say("connections", f"{label(byid[r.source])} {VERB[(r.type, True)].format(label(byid[r.target]))}.", r.state, [ev] if ev else [], [byid[r.source], byid[r.target]])
    linked = {x for r in g.edges for x in (r.source, r.target)}
    lonely = [e for e in ents if e.id not in linked]
    if g.edges:
        weak = sum(r.state in {"inferred", "hypothetical"} for r in g.edges)
        b.say("summary", f"{len(g.edges)} recorded link{'s join' if len(g.edges) > 1 else ' joins'} them" + (f", of which {weak} {'are' if weak > 1 else 'is'} inferred or hypothetical." if weak else "."), "observed")
    if lonely and len(ents) > 1:
        b.parts["unknown"].append(f"How {join([label(e) for e in lonely[:4]])} {'relates' if len(lonely) == 1 else 'relate'} to the rest. No direct link is recorded.")
        if g.edges or len(lonely) > 1:
            a, c = lonely[0], next(e for e in ents if e.id != lonely[0].id)
            chain = graph.path(db, a.id, c.id)
            b.step("traceConnection", len(chain or []), start=a.name, end=c.name)
            if chain and len(chain) > 2:
                mid = db.scalars(select(E).where(E.id.in_(chain[1:-1]))).all()
                b.say("connections", f"{label(a)} reaches {label(c)} through {join([m.name for m in mid])}.", "inferred", [], [a, *mid, c])
                b.parts["steps"].append(f"Consider adding {join([m.name for m in mid])}, which connects otherwise separate items.")
    for f in findings:
        evs = db.scalars(select(Evidence).where(Evidence.id.in_(f.evidence_ids))).all()
        b.say("known", f"Analyst finding: {f.statement}", f.state, evs)
    if any(e.type == "vulnerability" for e in ents):
        b.parts["unknown"].append("Which organisations run the affected software. Public sources do not say.")
    if any(e.type == "threat_actor" for e in ents):
        b.parts["unknown"].append("Who is behind the group names. Attribution here repeats published claims.")
    if synthetic:
        b.parts["unknown"].append(f"{len(synthetic)} item{'s are' if len(synthetic) > 1 else ' is'} invented for practice and must not be read as real.")
    b.parts["steps"] += ["Open each original source and confirm the wording.", "Look for a second, independent source for anything marked reported."]
    return b.done()
