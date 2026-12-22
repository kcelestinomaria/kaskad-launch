import csv
import io
import re
from urllib.parse import urlparse

from ..base import Adapter, Ent, Ev, Record, Rel, SourceInfo, get, plain_text, safe_url, slug, when
from ..places import by_name, country, sector

SPLIT = re.compile(r";\s*|\s+-\s+|^-\s*|\s*-$")
EMPTY = {"", "-", "none", "not available", "unknown", "nat"}
SECTOR = {
    "Government / ministries": "Government", "Civil service / administration": "Government", "Legislative": "Government",
    "Judiciary": "Government", "Police": "Government", "Intelligence agencies": "Government", "Political parties": "Government",
    "Election infrastructure / related systems": "Government", "Military": "Defence", "Defence industry": "Defence",
    "Telecommunications": "Telecoms", "Health": "Health", "Energy": "Energy", "Finance": "Finance", "Transportation": "Transport",
    "Critical Manufacturing": "Manufacturing", "Research": "Education", "Food": "Retail and food", "Chemicals": "Manufacturing",
    "Water": "Water", "Space": "Defence", "Digital Provider": "Technology", "Advocacy / activists (e.g. human rights organizations)": "Civil society",
    "Religious": "Civil society", "Ethnic": "Civil society", "Political opposition / dissidents / expats": "Civil society",
}
CATEGORY = {"Media": "Media", "Education": "Education", "Science": "Education"}
ORG_CATEGORIES = {"State institutions / political system", "Critical infrastructure", "Education", "Science", "Media",
                  "International / supranational organization"}
AUTHORITY = re.compile(r"police|bureau|polis|agency|department|ministry|prosecutor|europol|eurojust|politie|gendarmerie|office|\(NC", re.I)
BASIS = {"Attribution by receiver government / state entity": 0.7, "Attribution by international organization": 0.7,
         "Attribution by EU institution/agency": 0.7, "IT-security community attributes attacker": 0.65,
         "Attribution by third-party": 0.55, "Receiver attributes attacker": 0.5, "Attacker confirms": 0.6,
         "Media-based attribution": 0.4, "Contested attribution": 0.25}
KINDS = {"Hijacking with Misuse": "intrusion", "Hijacking without Misuse": "intrusion", "Disruption": "disruption",
         "Data theft": "data theft", "Data theft & Doxing": "data leak", "Ransomware": "ransomware"}
# Sites that publish stolen data or attackers' own channels are never linked.
BLOCKED = {"t.me", "telegram.me", "telegra.ph", "pastebin.com", "breached.to", "breachforums.is"}


def parts(value: str | None) -> list[str]:
    return list(dict.fromkeys(p.strip() for p in SPLIT.split(value or "") if p and p.strip().lower() not in EMPTY))


class Eurepoc(Adapter):
    info = SourceInfo(
        "eurepoc", "European Repository of Cyber Incidents", "https://eurepoc.eu/",
        "Researchers' record of politically significant cyber incidents worldwide, each with its public sources.", "CC BY 4.0", 24 * 30, None,
        "Version 1.2, ending April 2024. It favours politically relevant cases, so counts show what was recorded, not everything that happened.")
    url = "https://zenodo.org/api/records/11108195/files/EuRepoC_Global_Database_1.2.csv/content"
    doi = "https://doi.org/10.5281/zenodo.11108195"

    def fetch(self, http):
        csv.field_size_limit(10_000_000)
        return csv.DictReader(io.StringIO(get(http, self.url).content.decode("utf-8-sig")))

    def parse_one(self, r):
        started = when(r["start_date"])
        name, description = plain_text(r["name"], 300), plain_text(r["description"], 1500)
        if not r["ID"] or not name:
            raise ValueError(f"record {r['ID'] or '?'} has no name")
        kinds = list(dict.fromkeys(KINDS[k] for k in parts(r["incident_type"]) if k in KINDS))
        isos = list(dict.fromkeys(by_name()[c] for c in parts(r["receiver_country"]) if c in by_name()))
        intensity = r["weighted_cyber_intensity"] or r["unweighted_cyber_intensity"]
        inc = Ent("incident", f"eurepoc:{r['ID']}", name, description, first_seen=started, last_updated=when(r["updated_at"]), meta={
            # The dataset writes 1 January when only the year is known.
            "date_precision": None if not started else "year" if (started.month, started.day) == (1, 1) else "day",
            "kinds": kinds, "countries": isos, "intensity": float(intensity) if re.fullmatch(r"\d+(\.\d+)?", intensity or "") else None,
            "disclosure": r["source_incident_detection_disclosure"].split(";")[0] or None,
            "place_meaning": "affected_organisation", "record": r["ID"]})
        rels = [Rel(inc, country(i), "targets", "reported", 0.8, "Country of the affected organisation, as recorded by EuRepoC. "
                    "It does not mean national infrastructure was compromised.", started) for i in isos]
        subs, cats = parts(r["receiver_category_subcode"]), [c.split(" (")[0] for c in parts(r["receiver_category"])]
        sectors = dict.fromkeys([SECTOR[s] for s in subs if s in SECTOR] + [CATEGORY[c] for c in cats if c in CATEGORY])
        inc.meta["sectors"] = list(sectors)
        rels += [Rel(inc, sector(s), "targets", "reported", 0.8, "Sector of the affected organisation, as recorded by EuRepoC.", started) for s in sectors]

        # Name an organisation only when the record is unambiguous and it is not a private person.
        names = parts(r["receiver_name"].replace("–", "\u2013"))
        if len(names) == 1 and set(cats) <= ORG_CATEGORIES and cats and 2 < len(names[0]) < 90:
            org = Ent("organisation", f"org:{slug(names[0])}", names[0], meta={"role": "affected organisation"})
            rels.append(Rel(inc, org, "targets", "reported", 0.8, "Named as the affected organisation by EuRepoC.", started))
            if len(isos) == 1:
                rels.append(Rel(org, country(isos[0]), "operates_in", "reported", 0.75, None, started))

        basis = max((BASIS.get(b, 0.3) for b in parts(r["attribution_basis"])), default=0.3)
        contested = "Contested attribution" in (r["attribution_basis"] or "")
        how = "; ".join(parts(r["attribution_basis"])[:3]) or "basis not stated"
        actors = list(dict.fromkeys(a.strip() for a in (r["attributed_initiator"] or "").split(";") if a.strip().lower() not in EMPTY))
        for a in actors[:4] if len(actors) <= 8 else []:
            if AUTHORITY.search(a.split("(")[0]):
                continue
            gid = re.search(r"\bG\d{4}\b", a)
            aliases = [x.strip() for x in re.split(r"/| fka ", a.split(" (")[0]) if 2 < len(x.strip()) < 60 and x.strip() != (gid and gid[0])]
            if not aliases:
                continue
            who = Ent("threat_actor", gid[0] if gid else f"actor:{slug(aliases[0])}", aliases[0], aliases=aliases)
            rels.append(Rel(inc, who, "associated_with", "reported", 0.25 if contested else basis,
                            f"Attribution as recorded by EuRepoC. Basis: {how}. This is a published claim, not proof.", started))
        origins = [c for c in parts(r["attributed_initiator_country"]) if c in by_name()]
        if origins:
            inc.meta["suspected_origin"] = {"countries": list(dict.fromkeys(by_name()[c] for c in origins))[:6], "basis": how}

        links = []
        for u in (r["sources_url"] or "").split(";"):
            if (u := safe_url(u)) and (host := (urlparse(u).hostname or "").removeprefix("www.")) and host not in BLOCKED:
                links.append(Ev(u, f"Original report at {host}", "news_report", "reported", published_at=None, meta={"cited_by": "EuRepoC"}))
        ev = Ev(self.doi, f"EuRepoC record {r['ID']}: {name}", "security_research", "reported", plain_text(description, 400),
                when(r["added_to_DB"]), meta={"record": r["ID"]})
        yield Record(r["ID"], r, [inc], ev, links[:6], rels)
