import re

from sqlalchemy import Text, case, func, or_, select
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Session

from app.models import Entity

E = Entity
# When names tie, show what most readers are looking for first.
ORDER = {"country": 0, "incident": 1, "software": 1, "vulnerability": 1, "threat_actor": 1, "organisation": 2, "malware": 2, "campaign": 2, "advisory": 3}


def escape(q: str) -> str:
    return re.sub(r"([\\%_])", r"\\\1", q)


def search(db: Session, q: str, types: list[str] | None = None, limit: int = 20, offset: int = 0) -> list[Entity]:
    q = re.sub(r"\s+", " ", q).strip().lower()[:200]
    if not q:
        return []
    words = [w for w in re.findall(r"[\w.-]+", q) if len(w) > 1][:8] or [q]
    match = [E.search.like(f"%{escape(w)}%") for w in words]
    name = func.lower(E.name)
    score = (case((name == q, 100), (name.like(f"{escape(q)}%"), 40), (name.like(f"%{escape(q)}%"), 20), else_=0)
             + case((func.lower(func.array_to_string(E.aliases, "|")).like(f"%{escape(q)}%"), 30), else_=0)
             + case((E.description.is_not(None), 4), else_=0) - case(ORDER, value=E.type, else_=4))
    stmt = select(E).where(*match)
    if types:
        stmt = stmt.where(E.type.in_(types))
    return list(db.scalars(stmt.order_by(score.desc(), E.first_seen.desc().nulls_last(), E.id).limit(min(limit, 100)).offset(offset)))


STOP = set("""a an and any are as at be been being by can cyber did do does europe for from had happen happened happening happens has have how i if in into
is it its latest main major me more most my near new news of on or our out over recent show systems tell that the their them there these they this threat threats to
today up us was we week were what when where which who why will with world year you your affected incidents incident attack attacks attacked vulnerability
vulnerabilities flaw flaws software security connected linked related exploited actively being experiencing disruptions cloud provider unavailable energy
page net path at spy ping route reg""".split())


def named(db: Session, question: str, limit: int = 6) -> list[Entity]:
    """Entities whose full name or alias appears in the question, longest match first."""
    words = re.findall(r"[\w.&'-]+", question.strip("?!. "))
    grams = {" ".join(words[i : i + n]).lower().strip(".") for n in range(1, 7) for i in range(len(words) - n + 1)}
    grams = {g for g in grams if g not in STOP and len(g) > 2}
    if not grams:
        return []
    by_name = select(E).where(func.lower(E.name).in_(grams))
    by_alias = select(E).where(E.type.in_(["vulnerability", "threat_actor", "malware", "campaign", "technology"]),
                               func.kaskad_lower(E.aliases, type_=ARRAY(Text)).overlap(list(grams)))
    rows = {e.id: e for q in (by_name, by_alias) for e in db.scalars(q.limit(40))}
    # A maker's flagship product is often written without the maker: "Log4j", "FortiManager".
    if not rows:
        for g in sorted((g for g in grams if " " not in g and len(g) > 4), key=len, reverse=True)[:4]:
            hits = db.scalars(select(E).where(E.type == "software", or_(func.lower(E.name).like(f"% {escape(g)}%"))).order_by(func.length(E.name)).limit(3)).all()
            rows |= {e.id: e for e in hits}
    text = question.lower()

    def rank(e: Entity):
        used = max((len(n) for n in [e.name, *e.aliases] if n.lower() in text), default=0)
        return (-used, e.type not in {"country", "threat_actor", "software", "vulnerability", "organisation"}, e.description is None, e.id)

    return sorted(rows.values(), key=rank)[:limit]
