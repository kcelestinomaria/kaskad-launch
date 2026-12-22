"""CISA industrial control system advisories, read from CISA's own CSAF repository."""

import csv
import io
from concurrent.futures import ThreadPoolExecutor

from ..base import Adapter, Ent, Ev, Record, Rel, SourceInfo, get, plain_text, when
from ..places import country, sector
from .common import software, vendor, vulnerability

ROOT = "https://raw.githubusercontent.com/cisagov/CSAF/develop/csaf_files/OT/white"
SECTORS = {
    "Critical Manufacturing": "Manufacturing", "Energy": "Energy", "Water and Wastewater": "Water", "Healthcare and Public Health": "Health",
    "Transportation": "Transport", "Communications": "Telecoms", "Information Technology": "Technology", "Chemical": "Manufacturing",
    "Food and Agriculture": "Retail and food", "Financial Services": "Finance", "Government": "Government", "Defense": "Defence",
    "Education": "Education",
}


def products(branches: list, trail: tuple = ()) -> list[tuple[str, str]]:
    out = []
    for b in branches or []:
        here = (*trail, (b.get("category"), b.get("name")))
        names = dict(here)
        if b.get("category") == "product_name" and names.get("vendor"):
            out.append((names["vendor"], b["name"]))
        out += products(b.get("branches"), here)
    return out


class CisaCsaf(Adapter):
    replayable = False
    info = SourceInfo("cisa-ics", "CISA industrial advisories", "https://www.cisa.gov/news-events/cybersecurity-advisories",
                      "Warnings about equipment that runs factories, power, water, transport and hospitals.", "Public domain (US Government)", 24, "US",
                      "The 40 most recently changed advisories.")

    def fetch(self, http):
        rows = list(csv.reader(io.StringIO(get(http, f"{ROOT}/changes.csv").text)))
        names = [r[0] for r in rows[:40]]
        with ThreadPoolExecutor(6) as pool:
            return list(pool.map(lambda n: get(http, f"{ROOT}/{n}").json(), names))

    def parse_one(self, d):
        doc = d["document"]
        ident, title = doc["tracking"]["id"], plain_text(doc["title"], 200)
        notes = {n.get("title", "").lower(): n.get("text", "") for n in doc.get("notes", [])}
        published, updated = when(doc["tracking"]["initial_release_date"]), when(doc["tracking"]["current_release_date"])
        url = f"https://www.cisa.gov/news-events/ics-{'medical-' if ident.upper().startswith('ICSMA') else ''}advisories/{ident.lower()}"
        summary = plain_text(notes.get("risk evaluation") or notes.get("summary"), 700)
        stated = notes.get("critical infrastructure sectors", "")
        cves = [v["cve"] for v in d.get("vulnerabilities", []) if v.get("cve")]
        adv = Ent("advisory", url, title, summary or None, [ident], published, updated, "verified", meta={
            "publisher": self.info.name, "publisher_country": "US", "language": "en", "cves": cves[:40], "deployed": notes.get("countries/areas deployed")})
        pub = Ent("organisation", "agency:cisa", "CISA", "The United States' cyber defence agency.", verification="verified", meta={"role": "publisher"})
        rels = [Rel(adv, pub, "associated_with", "observed", 0.99, "Published by this agency.", published),
                Rel(pub, country("US"), "operates_in", "observed", 0.99, None, published)]
        rels += [Rel(adv, vulnerability(c, meta={"cve": c}), "related_to", "observed", 0.95, "The advisory names this flaw.", published) for c in cves[:40]]
        rels += [Rel(adv, sector(s), "related_to", "observed", 0.9, "Sector listed by CISA as using this equipment.", published)
                 for s in dict.fromkeys(v for k, v in SECTORS.items() if k.lower() in stated.lower())]
        for v, p in list(dict.fromkeys(products(d.get("product_tree", {}).get("branches"))))[:6]:
            if (maker := vendor(v)) and (s := software(maker, p)):
                rels += [Rel(adv, s, "affects", "observed", 0.95, "Listed as affected in the advisory.", published),
                         Rel(s, maker, "supplied_by", "observed", 0.95, None, published)]
        yield Record(ident, {"document": doc}, [adv, pub], Ev(url, title, "official_advisory", "verified", summary or None, published), rels=rels)
