import re

from ..base import CVE_RE, Adapter, Ent, Ev, Record, Rel, SourceInfo, get, plain_text, when
from ..places import country, find_countries, find_sectors, sector
from .common import vulnerability

KIND = {"intrusion-set": "threat_actor", "campaign": "campaign", "malware": "malware", "tool": "technology", "attack-pattern": "technique"}


def tidy(text: str | None, limit: int = 900) -> str:
    text = re.sub(r"\(Citation: [^)]*\)", "", text or "")
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    return plain_text(text.replace("<code>", "").replace("</code>", ""), limit)


class Attack(Adapter):
    replayable = False
    info = SourceInfo(
        "mitre-attack", "MITRE ATT&CK", "https://attack.mitre.org/",
        "A public knowledge base of known attack groups, their campaigns, tools and methods.",
        "Free to use with attribution. © The MITRE Corporation", 168, "US",
        "Group names are the ones researchers use. Attribution reflects published reporting, not a court finding.")
    url = "https://raw.githubusercontent.com/mitre-attack/attack-stix-data/master/enterprise-attack/enterprise-attack.json"

    def fetch(self, http):
        objects = get(http, self.url).json()["objects"]
        live = {o["id"]: o for o in objects if o["type"] in KIND and not o.get("revoked") and not o.get("x_mitre_deprecated")}
        out: dict[str, list] = {i: [] for i in live}
        for o in objects:
            if o["type"] == "relationship" and o["relationship_type"] in {"uses", "attributed-to"} and not o.get("revoked"):
                if o["source_ref"] in live and o["target_ref"] in live:
                    out[o["source_ref"]].append(o)
        self.live = live
        for id_, o in live.items():
            yield {"object": o, "relationships": out[id_]}

    def entity(self, o) -> Ent:
        ref = next(r for r in o["external_references"] if r["source_name"] == "mitre-attack")
        aliases = [*o.get("aliases", []), *o.get("x_mitre_aliases", []), ref["external_id"]]
        return Ent(KIND[o["type"]], ref["external_id"], o["name"], tidy(o.get("description")), aliases,
                   when(o.get("first_seen")) or (when(o["created"]) if o["type"] != "campaign" else None), when(o["modified"]), "verified",
                   meta={"attack_id": ref["external_id"], "attack_url": ref["url"], "stix_id": o["id"],
                         "platforms": o.get("x_mitre_platforms"), "ended": o.get("last_seen"),
                         "tactics": [p["phase_name"] for p in o.get("kill_chain_phases", [])] or None})

    def parse_one(self, item):
        o = item["object"]
        me = self.entity(o)
        ents, rels = [me], []
        for r in item["relationships"]:
            other = self.entity(self.live[r["target_ref"]])
            note = tidy(r.get("description"), 400)
            seen = when(r["created"])
            kind = "associated_with" if r["relationship_type"] == "attributed-to" else "uses"
            rels.append(Rel(me, other, kind, "reported", 0.85, note or None, seen, when(r["modified"])))
            if me.type in {"threat_actor", "campaign"}:
                rels += [Rel(me, vulnerability(c), "exploits", "reported", 0.85, note, seen) for c in {x.upper() for x in CVE_RE.findall(note)}]
        if me.type in {"threat_actor", "campaign"}:
            rels += [Rel(me, vulnerability(c), "exploits", "reported", 0.8, "Named in the ATT&CK description.", me.first_seen)
                     for c in {x.upper() for x in CVE_RE.findall(o.get("description", ""))}]
        if me.type == "campaign":
            text = me.description or ""
            rels += [Rel(me, country(iso), "targets", "inferred", 0.5, f"The ATT&CK description mentions “{word}”. KASKAD matched the "
                         "word; ATT&CK does not list it as a structured target.", me.first_seen) for iso, word in find_countries(text)[:8]]
            rels += [Rel(me, sector(n), "targets", "inferred", 0.45, f"The ATT&CK description mentions “{word}”.", me.first_seen)
                     for n, word in find_sectors(text)[:4]]
        ev = Ev(me.meta["attack_url"], f"{me.name} ({me.key})", "security_research", "verified", plain_text(me.description, 500),
                when(o["created"]))
        yield Record(me.key, item, ents, ev, rels=rels)
