import re

import yaml

from ..base import Adapter, Ev, Record, Rel, SourceInfo, get, safe_url, when
from .common import software, vendor


class Log4j(Adapter):
    info = SourceInfo(
        "cisa-log4j", "CISA Log4j affected software list", "https://github.com/cisagov/log4j-affected-db",
        "Products whose makers confirmed that they contain the Log4j component.", "CC0 1.0", 24 * 30, "US",
        "A closed record from 2021 and 2022. It shows a real, documented web of dependency on one small component. Many products have since been fixed.")
    url = "https://raw.githubusercontent.com/cisagov/log4j-affected-db/develop/data/cisagov.yml"

    def fetch(self, http):
        rows = yaml.load(get(http, self.url).text, Loader=yaml.CSafeLoader)["software"]
        # A vendor that lists affected or fixed versions has confirmed the component is inside the product.
        return [r for r in rows if any(r["cves"]["cve-2021-44228"].get(k) for k in ("affected_versions", "fixed_versions"))]

    def parse_one(self, r):
        maker = vendor(re.sub(r"\s*\(.*?\)", "", r["vendor"]))
        product = software(maker, r["product"]) if maker else None
        if not product:
            raise ValueError(f"no usable vendor and product in {r['vendor']!r} / {r['product']!r}")
        apache = vendor("Apache")
        lib = software(apache, "Log4j2")
        seen = when(r.get("last_updated"))
        product.last_updated = seen
        link = next((u for u in map(safe_url, r.get("vendor_links") or []) if u), None)
        state = r["cves"]["cve-2021-44228"]
        listed = "affected" if state.get("affected_versions") else "fixed"
        ev = Ev(link or self.info.url, f"{product.name}: maker's Log4j statement", "official_advisory", "verified",
                f"Listed by CISA as {listed}.", seen, meta={"via": "CISA Log4j list"})
        yield Record(f"{maker.name}|{r['product']}|{link}", r, [product, maker, lib], ev, rels=[
            Rel(product, lib, "depends_on", "observed", 0.9, f"The maker confirmed the component in this product; CISA lists it as {listed}.", seen),
            Rel(product, maker, "supplied_by", "observed", 0.95, None, seen), Rel(lib, apache, "supplied_by", "observed", 0.98, None, seen)])
