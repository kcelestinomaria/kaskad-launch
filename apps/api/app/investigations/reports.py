"""Reports: frozen, hashed copies of an analysis, with Markdown, JSON and STIX 2.1 exports."""

import hashlib
import json
import uuid
from datetime import UTC, datetime
from typing import Any

from app.ingestion.base import NS

STATE = {"observed": "Observed", "reported": "Reported", "inferred": "Inferred", "hypothetical": "Hypothetical"}
SECTIONS = [("summary", "Summary"), ("known", "What is known"), ("why", "Why it matters"), ("connections", "Connections")]


def digest(body: dict[str, Any]) -> str:
    """Hash of the content without its timestamp: the same question over the same data gives the same digest."""
    stable = {k: v for k, v in body.items() if k != "asOf"}
    stable["evidence"] = [{k: v for k, v in e.items() if k != "retrievedAt"} for e in body.get("evidence", [])]
    return hashlib.sha256(json.dumps(stable, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def _md(text: str) -> str:
    for ch in "\\`*_[]<>|":
        text = text.replace(ch, "\\" + ch)
    return text


def markdown(title: str, body: dict[str, Any], digest_: str, created: datetime) -> str:
    refs = {e["id"]: i for i, e in enumerate(body["evidence"], 1)}
    lines = [f"# {_md(title)}", "", f"Question: {_md(body['question'])}", "", f"Data as of {body['asOf']}. Report made {created.isoformat()}.", ""]
    if body.get("synthetic"):
        lines += ["**This report uses invented organisations.**", ""]
    for key, name in SECTIONS:
        if body[key]:
            lines += [f"## {name}", ""]
            lines += [f"- {_md(c['text'])} ({STATE[c['state']]}{''.join(f' [{refs[i]}]' for i in c['evidence'] if i in refs)})" for c in body[key]]
            lines.append("")
    lines += ["## Confidence", "", _md(body["confidence"]), ""]
    for key, name in (("unknown", "What remains unknown"), ("steps", "Suggested next steps")):
        if body[key]:
            lines += [f"## {name}", "", *[f"- {_md(x)}" for x in body[key]], ""]
    if body["evidence"]:
        lines += ["## Sources", ""]
        lines += [f"{i}. {_md(e['title'])}. {_md(e['sourceName'])}, {str(e['publishedAt'] or 'undated')[:10]}. <{e['sourceUrl']}>" for i, e in enumerate(body["evidence"], 1)]
        lines.append("")
    return "\n".join([*lines, f"SHA-256 of the content: `{digest_}`", ""])


STIX_TYPE = {"vulnerability": "vulnerability", "software": "software", "malware": "malware", "threat_actor": "intrusion-set", "campaign": "campaign", "technique": "attack-pattern",
             "technology": "tool", "organisation": "identity", "sector": "identity", "infrastructure": "infrastructure", "country": "location", "advisory": "report", "incident": "incident"}


def stix(nodes: list[dict], edges: list[dict], when: datetime | None = None) -> dict[str, Any]:
    now = (when or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    ids, objects = {}, []
    for n in nodes:
        t = STIX_TYPE.get(n["type"])
        if not t:
            continue
        sid = ids[n["id"]] = f"{t}--{uuid.uuid5(NS, n['id'])}"
        o: dict[str, Any] = {"type": t, "spec_version": "2.1", "id": sid}
        if t == "software":  # an observable: it has no created/modified
            objects.append(o | {"name": n["name"]})
            continue
        o |= {"created": now, "modified": now, "name": n["name"]}
        if n.get("description"):
            o["description"] = n["description"]
        if n["synthetic"]:
            o["labels"] = ["synthetic"]
        if n["type"] == "vulnerability" and n["meta"].get("cve"):
            o["external_references"] = [{"source_name": "cve", "external_id": n["meta"]["cve"]}]
        if t == "identity":
            o["identity_class"] = "class" if n["type"] == "sector" else "organization"
        if t == "location":
            o["country"] = n["meta"]["iso"]
        if t == "malware":
            o["is_family"] = True
        if t == "report":
            o |= {"published": n["firstSeen"] or now, "object_refs": [sid]}
        objects.append(o)
    for e in edges:
        if e["source"] in ids and e["target"] in ids:
            objects.append({"type": "relationship", "spec_version": "2.1", "id": f"relationship--{uuid.uuid5(NS, e['id'])}", "created": now, "modified": now,
                            "relationship_type": e["type"].replace("_", "-"), "source_ref": ids[e["source"]], "target_ref": ids[e["target"]],
                            "confidence": round(e["confidence"] * 100), "labels": [f"evidence-{e['state']}"],
                            "external_references": [{"source_name": e["sourceName"], **({"url": e["sourceReference"]} if e["sourceReference"].startswith("http") else {"description": e["sourceReference"] or "KASKAD"})}]})
    return {"type": "bundle", "id": f"bundle--{uuid.uuid5(NS, json.dumps(sorted(ids)))}", "objects": objects}
