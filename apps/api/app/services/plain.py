"""Ordinary-language explanations, assembled from structured fields. No model is involved, so every phrase
can be traced to the field that produced it."""

import re

from app.models import Entity

# What the most common weakness classes let an attacker do.
CWE = {
    "CWE-78": "run their own commands on the system", "CWE-77": "run their own commands on the system", "CWE-94": "run their own code on the system",
    "CWE-22": "reach files they should not be able to open", "CWE-23": "reach files they should not be able to open",
    "CWE-79": "run code in the browser of someone visiting the site", "CWE-89": "read or change the database behind the software",
    "CWE-119": "corrupt the program's memory and take control of it", "CWE-120": "corrupt the program's memory and take control of it",
    "CWE-121": "corrupt the program's memory and take control of it", "CWE-122": "corrupt the program's memory and take control of it",
    "CWE-125": "read parts of memory that should be private", "CWE-787": "corrupt the program's memory and take control of it",
    "CWE-416": "make the program misuse memory and take control of it", "CWE-843": "confuse the program into running their code",
    "CWE-190": "trigger a calculation error that breaks the program's safety checks", "CWE-287": "get in without proper proof of who they are",
    "CWE-288": "get in by going around the sign-in", "CWE-306": "use sensitive functions without signing in", "CWE-862": "do things they have no permission for",
    "CWE-863": "do things they have no permission for", "CWE-269": "gain more control than their account should have",
    "CWE-264": "gain more control than their account should have", "CWE-284": "do things they have no permission for",
    "CWE-434": "upload a harmful file and run it", "CWE-502": "run their own code by sending the software crafted data",
    "CWE-20": "send input the software fails to check", "CWE-200": "read information that should be private",
    "CWE-798": "sign in with a password built into the product", "CWE-918": "use the server to reach systems behind it",
    "CWE-611": "read files by sending a crafted document", "CWE-352": "trick a signed-in user's browser into making changes",
    "CWE-362": "exploit a timing error to gain control", "CWE-59": "redirect the software to files of their choosing",
    "CWE-400": "overload the system until it stops responding", "CWE-1321": "alter how the application behaves",
}
KIND = {
    "intrusion": "Attackers got into systems", "disruption": "Services were disrupted", "data theft": "Data was stolen",
    "data leak": "Stolen data was published", "ransomware": "Systems were locked and a ransom was demanded",
}
TYPE = {
    "vulnerability": "Security flaw", "software": "Software", "ip_address": "Internet address", "domain": "Web domain", "certificate": "Certificate",
    "malware": "Malicious software", "threat_actor": "Attack group", "campaign": "Attack campaign", "organisation": "Organisation",
    "incident": "Incident", "technology": "Tool", "country": "Country", "sector": "Sector", "infrastructure": "Infrastructure",
    "advisory": "Official warning", "technique": "Attack method",
}


def day(d, precision: str | None = "day") -> str:
    if d is None:
        return "an unknown date"
    return str(d.year) if precision == "year" else f"{d.day} {d:%B %Y}"


def join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}" if items else ""


def reach(cvss: dict | None) -> str | None:
    if not cvss:
        return None
    remote = {"NETWORK": "over the internet or a network", "ADJACENT_NETWORK": "from a nearby network", "ADJACENT": "from a nearby network",
              "LOCAL": "once they have a foothold on the device", "PHYSICAL": "only with the device in their hands"}.get(cvss.get("vector_kind") or "")
    if not remote:
        return None
    extra = []
    if cvss.get("privileges") == "NONE":
        extra.append("without an account")
    if cvss.get("interaction") == "NONE":
        extra.append("without anyone clicking anything")
    elif cvss.get("interaction") in {"REQUIRED", "ACTIVE", "PASSIVE"}:
        extra.append("if someone opens or clicks something")
    return f"It can be used {remote}{', ' + join(extra) if extra else ''}."


def opening(text: str, limit: int = 300) -> tuple[str, str]:
    """The first whole sentences that fit, then the remainder."""
    if len(text) <= limit:
        return text, ""
    parts = re.split(r"(?<=[a-z0-9)”\"][.!?])\s+(?=[A-Z])", text)
    n = 1
    while n < len(parts) and len(" ".join(parts[: n + 1])) <= limit:
        n += 1
    return " ".join(parts[:n]), " ".join(parts[n:])


def explain(e: Entity) -> dict[str, str | None]:
    """{summary, why}: what this is, and why a person outside the field might care."""
    m = e.meta or {}
    if e.synthetic:
        return {"summary": f"{e.description} It does not exist.", "why": "Use it to try out a scenario without implying anything about a real organisation."}
    if e.type == "vulnerability":
        what = next((CWE[c] for c in m.get("cwes") or [] if c in CWE), None)
        product = " ".join(dict.fromkeys(f"{m.get('vendor', '')} {m.get('product', '')}".split())) or "a software product"
        s = [f"A security flaw in {product}" + (f" that can let an attacker {what}." if what else ".")]
        if r := reach(m.get("cvss")):
            s.append(r)
        if m.get("exploited"):
            why = "Attackers are already using it. CISA, the US cyber defence agency, has confirmed that."
            if m.get("ransomware"):
                why += " It has been used in ransomware attacks, where files are locked until a ransom is paid."
            why += " Anyone running this software should install the maker's fix."
        elif (m.get("cvss") or {}).get("score", 0) >= 9:
            why = "It is rated critical. KASKAD has no confirmation that attackers are using it."
        else:
            why = "KASKAD has no confirmation that attackers are using it."
        return {"summary": " ".join(s), "why": why}
    if e.type == "incident":
        what = join([KIND[k][0].lower() + KIND[k][1:] for k in m.get("kinds") or [] if k in KIND])
        if m.get("place_meaning") == "named_in_report":
            return {"summary": e.description, "why": f"Reported in the press. KASKAD reads it as a case where {what}." if what else "Reported in the press."}
        return {"summary": e.description, "why": f"{what[0].upper() + what[1:]}. The case is in a research record of politically significant incidents." if what else None}
    if e.type == "advisory":
        n = len(m.get("cves") or [])
        return {"summary": e.description, "why": f"A national agency or public authority published this warning. It names {n} security flaw{'s' if n != 1 else ''}." if n else
                "A national agency or public authority published this warning."}
    if e.type == "threat_actor" and not e.description:
        return {"summary": "A name used in public reporting for whoever carried out one or more recorded incidents.",
                "why": "Attribution is a published claim. The people behind a name are often never confirmed."}
    if e.type in {"threat_actor", "campaign", "malware", "technology", "technique"}:
        why = {"threat_actor": "Knowing how a group usually works helps defenders recognise it.", "campaign": "A set of attacks that researchers believe belong together.",
               "malware": "Software written to do harm or give attackers control.", "technology": "Ordinary software that attackers also use. Its presence alone is not a sign of an attack.",
               "technique": "A method seen in real attacks. Defenders use this list to check what they can detect."}[e.type]
        return {"summary": e.description, "why": why}
    fallback = {"software": "A software product named in official security records.", "country": None, "sector": None,
                "organisation": {"supplier": "A maker of software or equipment named in official security records.",
                                 "affected organisation": "Named in public reporting as affected by a cyber incident."}.get(m.get("role"))}
    return {"summary": e.description or fallback.get(e.type), "why": None}
