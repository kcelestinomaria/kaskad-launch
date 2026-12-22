import re

from ..base import Ent, slug

LEGAL = re.compile(r",?\s+(?:inc|corp|corporation|llc|ltd|limited|gmbh|ag|ab|co|company|s\.?a\.?|plc)\.?$", re.I)
SAME_VENDOR = {
    "apache software foundation": "Apache", "the apache software foundation": "Apache", "cisco systems": "Cisco",
    "barracuda networks": "Barracuda", "palo alto": "Palo Alto Networks", "red hat software": "Red Hat",
    "juniper": "Juniper Networks", "f5 networks": "F5", "hewlett packard enterprise": "HPE", "redhat": "Red Hat",
}


def vendor(name: str) -> Ent | None:
    name = LEGAL.sub("", re.sub(r"\s+", " ", name or "").strip())
    name = SAME_VENDOR.get(name.lower(), name)
    if not slug(name) or name.lower() in {"n/a", "unknown", "multiple", "unspecified"}:
        return None
    return Ent("organisation", f"vendor:{slug(name)}", name, verification="verified", meta={"role": "supplier"})


def software(maker: Ent, product: str) -> Ent | None:
    product = re.sub(r"\s+", " ", product or "").strip()
    if not slug(product) or product.lower() in {"n/a", "unknown", "multiple products"}:
        return None
    name = product if product.lower().startswith(maker.name.lower()) else f"{maker.name} {product}"
    return Ent("software", f"{slug(maker.name)}|{slug(name[len(maker.name):]) or slug(name)}", name,
               verification="verified", meta={"vendor": maker.name})


def vulnerability(cve: str, **kw) -> Ent:
    cve = cve.upper()
    return Ent("vulnerability", cve, kw.pop("name", cve), **kw)
