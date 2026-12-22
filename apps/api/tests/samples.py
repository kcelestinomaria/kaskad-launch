"""Small records in the shape each source really sends. The people and events in them are made up."""

from datetime import UTC, datetime, timedelta

from app.ingestion.adapters import registry

NOW = datetime.now(UTC).replace(microsecond=0)
RECENT = (NOW - timedelta(days=2)).isoformat()


def kev(cve="CVE-2026-1001", vendor="Acme", product="Gateway", **kw):
    return {"cveID": cve, "vendorProject": vendor, "product": product, "vulnerabilityName": f"{vendor} {product} Command Injection Vulnerability",
            "dateAdded": RECENT[:10], "shortDescription": f"{vendor} {product} contains a command injection flaw.", "requiredAction": "Apply the update.",
            "dueDate": "2026-12-30", "knownRansomwareCampaignUse": "Known", "cwes": ["CWE-78"]} | kw


def nvd(cve="CVE-2026-1001", exploited=True, **kw):
    return {"id": cve, "published": "2026-12-01T10:00:00.000", "lastModified": "2026-12-02T10:00:00.000", "vulnStatus": "Analyzed",
            "descriptions": [{"lang": "en", "value": "Improper neutralisation in Gateway lets a remote attacker run commands."}],
            "metrics": {"cvssMetricV31": [{"type": "Primary", "cvssData": {"baseScore": 9.8, "version": "3.1", "vectorString": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
                                                                           "baseSeverity": "CRITICAL", "attackVector": "NETWORK", "userInteraction": "NONE", "privilegesRequired": "NONE"}}]},
            "affected": [{"affectedData": [{"vendor": "Acme", "product": "Gateway", "versions": [{"version": "1.0", "lessThan": "1.4", "status": "affected"}]}]}],
            "references": [{"url": "https://acme.example/advisory"}]} | (
        {"cisaExploitAdd": "2026-12-10", "cisaVulnerabilityName": "Acme Gateway Command Injection Vulnerability"} if exploited else {}) | kw


def log4j(vendor="Globex", product="Portal", affected=("2.1",), fixed=(), url="https://globex.example/log4j"):
    return {"vendor": vendor, "product": product, "cves": {"cve-2021-44228": {"affected_versions": list(affected), "fixed_versions": list(fixed)}},
            "vendor_links": [url], "last_updated": "2022-01-12T07:18:50+00:00"}


def eurepoc(id_="1", **kw):
    return {"ID": id_, "start_date": "2023-05-04 00:00:00", "updated_at": "2024-01-02 00:00:00", "added_to_DB": "2023-06-01 00:00:00", "name": "Hackers disrupted Norrland Hospital",
            "description": "A group encrypted systems at Norrland Hospital in May 2023.", "incident_type": "Disruption; Ransomware", "receiver_country": "Sweden",
            "receiver_name": "Norrland Hospital", "receiver_category": "Critical infrastructure", "receiver_category_subcode": "Health",
            "attributed_initiator": "Night Owl (G9001)", "attributed_initiator_country": "Not available", "attribution_basis": "Attacker confirms",
            "weighted_cyber_intensity": "3.0", "unweighted_cyber_intensity": "3", "source_incident_detection_disclosure": "Media report;x",
            "sources_url": "https://news.example/owl; https://t.me/leaks; javascript:alert(1)"} | kw


def stix_object(kind, ext, name, **kw):
    return {"type": kind, "id": f"{kind}--{ext}", "name": name, "description": f"{name} is described here. (Citation: X)", "created": "2020-01-01T00:00:00Z", "modified": "2024-01-01T00:00:00Z",
            "external_references": [{"source_name": "mitre-attack", "external_id": ext, "url": f"https://attack.mitre.org/x/{ext}"}]} | kw


OWL = stix_object("intrusion-set", "G9001", "Night Owl", aliases=["Night Owl", "STRIX"], description="[Night Owl](https://x) exploited CVE-2026-1001 against hospitals.")
TOOL = stix_object("malware", "S9001", "OwlLoader")
ATTACK = {"objects": [OWL, TOOL, stix_object("malware", "S9002", "Retired", revoked=True),
                      {"type": "relationship", "id": "relationship--1", "relationship_type": "uses", "source_ref": OWL["id"], "target_ref": TOOL["id"], "description": "Delivered by email.",
                       "created": "2021-01-01T00:00:00Z", "modified": "2022-01-01T00:00:00Z"}]}


def news(title="Swedish hospital hit by ransomware attack", link="https://outlet.example/hospital", body="The Swedish hospital closed its systems.", date=RECENT):
    return {"title": title, "link": link, "body": body, "date": date}


def everything():
    import httpx

    r = registry()
    with httpx.Client(transport=httpx.MockTransport(lambda q: httpx.Response(200, json=ATTACK))) as http:
        attack = list(r["mitre-attack"].fetch(http))
    return [
        (r["cisa-kev"], [kev(), kev("CVE-2026-1002", "Initech", "Mailer", knownRansomwareCampaignUse="Unknown")]),
        (r["nvd"], [nvd()]), (r["mitre-attack"], attack), (r["eurepoc"], [eurepoc()]),
        (r["cisa-log4j"], [log4j(), log4j("Globex", "Billing"), log4j("Umbrella", "Lab", (), ("3.0",))]),
        (r["first-epss"], [{"cve": "CVE-2026-1001", "epss": "0.42", "percentile": "0.97", "date": RECENT[:10]}]),
        (r["cert-se"], [news("CVE-2026-1001 in Acme Gateway", "https://cert.se/1", "Update CVE-2026-1001 now.")]),
        (r["ncsc-uk"], [news("Flaw in Acme Gateway", "https://ncsc.example/1", "Organisations should patch CVE-2026-1001.")]),
        (r["the-record"], [news(), news("Swedish ferry line Vastervik confirms data breach", "https://outlet.example/ferry")]),
        (r["bleepingcomputer"], [news("Vastervik data breach exposes passengers", "https://second.example/v", "Passengers of the ferry line are affected.")]),
        (r["synthetic-demo"], list(r["synthetic-demo"].fetch(None))),
    ]
