import time
from datetime import UTC, datetime, timedelta

from app.core.config import settings

from ..base import Adapter, Ev, Record, Rel, SourceInfo, get, plain_text, when
from .common import software, vendor, vulnerability

API = "https://services.nvd.nist.gov/rest/json/cves/2.0"


def best_cvss(metrics: dict) -> dict | None:
    for key in ("cvssMetricV40", "cvssMetricV31", "cvssMetricV30", "cvssMetricV2"):
        rows = sorted(metrics.get(key) or [], key=lambda m: m.get("type") != "Primary")
        if rows:
            d = rows[0]["cvssData"]
            return {"score": d["baseScore"], "version": d["version"], "vector": d["vectorString"],
                    "severity": (d.get("baseSeverity") or rows[0].get("baseSeverity") or "").lower() or None,
                    "vector_kind": d.get("attackVector") or d.get("accessVector"),
                    "interaction": d.get("userInteraction"), "privileges": d.get("privilegesRequired")}
    return None


class Nvd(Adapter):
    needs_known = True
    info = SourceInfo(
        "nvd", "US National Vulnerability Database", "https://nvd.nist.gov/",
        "Technical records for publicly disclosed software flaws, kept by NIST.", "Public domain (US Government)", 24, "US",
        "KASKAD imports every flaw known to be exploited, critical flaws from the past 14 days, and any flaw a national agency mentions.")

    def _pages(self, http, params):
        key = settings().nvd_api_key
        headers, start = ({"apiKey": key} if key else {}), 0
        while True:
            page = get(http, f"{API}?{params}&resultsPerPage=2000&startIndex={start}", headers=headers).json()
            yield from (v["cve"] for v in page["vulnerabilities"])
            start += page["resultsPerPage"]
            if start >= page["totalResults"] or not page["vulnerabilities"]:
                return
            time.sleep(1 if key else 6)

    def fetch(self, http):
        seen = set()
        end = datetime.now(UTC)
        window = "&".join(f"{k}={v:%Y-%m-%dT%H:%M:%S}.000" for k, v in
                          (("pubStartDate", end - timedelta(days=14)), ("pubEndDate", end)))
        for params in ("hasKev", f"cvssV3Severity=CRITICAL&{window}"):
            for cve in self._pages(http, params):
                if cve["id"] not in seen:
                    seen.add(cve["id"])
                    yield cve
        # Without a key NVD allows five requests per 30 seconds, so the follow-up list is short and drains over runs.
        for cve_id in [c for c in self.missing_cves if c not in seen][: 100 if settings().nvd_api_key else 12]:
            time.sleep(0.7 if settings().nvd_api_key else 6.2)
            yield from self._pages(http, f"cveId={cve_id}")

    def parse_one(self, c):
        cve = c["id"]
        text = next((d["value"] for d in c["descriptions"] if d["lang"] == "en"), "")
        products = [(a.get("vendor"), a.get("product"), a) for s in c.get("affected") or [] for a in s.get("affectedData") or []]
        versions = [f"{p}: {'before ' + x['lessThan'] if x.get('lessThan') else x.get('version')}" for _, p, a in products
                    for x in a.get("versions") or [] if x.get("status") == "affected"]
        exploited = bool(c.get("cisaExploitAdd"))
        title = c.get("cisaVulnerabilityName")
        published, modified = when(c["published"]), when(c["lastModified"])
        makers = [(vendor(v), p) for v, p, _ in products if v]
        makers = [(m, p) for m, p in makers if m]
        if not title:
            m = next(iter(makers), None)
            s = software(*m) if m else None
            title = f"Flaw in {s.name}" if s else cve
        meta = {"cve": cve, "cvss": best_cvss(c.get("metrics") or {}), "published": c["published"], "exploited": exploited or None, "kev_added": c.get("cisaExploitAdd"),
                "status": c.get("vulnStatus"), "affected_versions": versions[:12] or None,
                "references": [r["url"] for r in (c.get("references") or [])[:8]] or None}
        if makers and not exploited:
            meta |= {"vendor": makers[0][0].name, "product": makers[0][1]}
        # A flaw's first date is the day exploitation was confirmed or, failing that, the day it was published.
        vuln = vulnerability(cve, name=title, description=plain_text(text, 1200), aliases=[cve],
                             first_seen=when(c["cisaExploitAdd"]) if exploited else published, last_updated=modified, verification="verified", meta=meta)
        ents, rels = [vuln], []
        if not exploited:
            for maker, product in makers[:6]:
                ents.append(maker)
                if s := software(maker, product):
                    ents.append(s)
                    rels += [Rel(vuln, s, "affects", "observed", 0.95, first_seen=published),
                             Rel(s, maker, "supplied_by", "observed", 0.95, first_seen=published)]
        ev = Ev(f"https://nvd.nist.gov/vuln/detail/{cve}", f"{cve} record", "technical_record", "verified",
                plain_text(text, 500), published)
        yield Record(cve, c, ents, ev, rels=rels)
