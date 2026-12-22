from ..base import Adapter, Ev, Record, Rel, SourceInfo, get, plain_text, when
from .common import software, vendor, vulnerability


class Kev(Adapter):
    info = SourceInfo(
        "cisa-kev", "CISA Known Exploited Vulnerabilities", "https://www.cisa.gov/known-exploited-vulnerabilities-catalog",
        "The United States' official list of software flaws confirmed as used in real attacks.", "CC0 1.0", 24, "US",
        "Global in effect: the software listed is used worldwide. The deadlines apply to US federal agencies only.")
    url = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"

    def fetch(self, http):
        return get(http, self.url).json()["vulnerabilities"]

    def parse_one(self, v):
        cve, added = v["cveID"], when(v["dateAdded"])
        if added is None:
            raise ValueError(f"{cve}: dateAdded {v['dateAdded']!r} is not a date")
        summary = plain_text(v["shortDescription"])
        vuln = vulnerability(cve, name=v["vulnerabilityName"], description=summary, aliases=[cve], first_seen=added,
                             last_updated=added, verification="verified", meta={
            "cve": cve, "exploited": True, "kev_added": v["dateAdded"], "kev_due": v.get("dueDate"),
            "ransomware": v.get("knownRansomwareCampaignUse") == "Known", "action": plain_text(v.get("requiredAction")),
            "vendor": v["vendorProject"], "product": v["product"], "cwes": v.get("cwes") or None})
        ents, rels = [vuln], []
        if maker := vendor(v["vendorProject"]):
            vuln.meta["vendor"] = maker.name
            ents.append(maker)
            if product := software(maker, v["product"]):
                ents.append(product)
                rels = [Rel(vuln, product, "affects", "observed", 0.98, first_seen=added),
                        Rel(product, maker, "supplied_by", "observed", 0.98, first_seen=added)]
        ev = Ev(f"{self.info.url}?search_api_fulltext={cve}", f"{v['vulnerabilityName']} ({cve})", "official_advisory",
                "verified", summary, added, meta={"entry": "KEV catalogue entry"})
        yield Record(cve, v, ents, ev, rels=rels)
