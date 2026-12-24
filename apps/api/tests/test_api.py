import re
import secrets

import pytest

A, B = ({"X-Workspace-Key": secrets.token_urlsafe(32)} for _ in range(2))


def eid(api, q, type_):
    return api.get("/api/search", params={"q": q, "type": type_, "limit": 1}).json()[0]["id"]


@pytest.mark.parametrize("path", ["/health", "/sources", "/briefing", "/briefing?country=US", "/world", "/world?sector=Health&kind=ransomware", "/timeline?country=SE", "/sectors", "/countries/SE",
                                  "/countries/US", "/incidents", "/vulnerabilities?q=acme&exploited=true&ransomware=true", "/vulnerabilities?sort=likelihood", "/vulnerabilities/field", "/suppliers?q=glob",
                                  "/scenarios", "/ask?q=ransomware in hospitals"])
def test_public_pages_answer(api, path):
    r = api.get("/api" + path)
    assert r.status_code == 200 and r.json()
    assert r.headers["x-content-type-options"] == "nosniff"


def test_briefing_joins_warnings_about_one_flaw(api):
    b = api.get("/api/briefing").json()
    warn = [d for d in b["developments"] if d["kind"] == "warning"]
    assert warn and warn[0]["sources"] == 2


def test_world_counts_match_the_country_page(api):
    w = {c["iso"]: c for c in api.get("/api/world").json()["countries"]}
    c = api.get("/api/countries/SE").json()
    assert w["SE"]["recorded"] == c["recorded"] == 1 and w["SE"]["press"] == len(c["recent"]) == 2


def test_entity_and_link_pages(api):
    id_ = eid(api, "CVE-2026-1001", "vulnerability")
    d = api.get(f"/api/entities/{id_}").json()
    assert d["entity"]["meta"]["epss"]["score"] == 0.42 and len(d["evidence"]) >= 4 and "actively" not in d["plain"]["summary"]
    e = api.get(f"/api/entities/{id_}/neighbours", params={"states": "observed", "limit": 5}).json()["edges"][0]
    link = api.get(f"/api/relationships/{e['id']}").json()
    assert link["relationship"]["state"] == "observed" and link["evidence"]["sourceUrl"].startswith("https://")


def test_path_and_graph(api):
    a, b = eid(api, "Night Owl", "threat_actor"), eid(api, "Acme", "organisation")
    p = api.get("/api/path", params={"a": a, "b": b}).json()
    assert p and api.get("/api/graph", params={"ids": f"{a},{b}"}).json()["nodes"]


@pytest.mark.parametrize("path, code", [("/entities/none", 404), ("/relationships/none", 404), ("/countries/ZZ", 404), ("/scenarios/run?entity=none", 404), ("/scenarios/run?entity=x&event=nuke", 422),
                                        ("/vulnerabilities?sort=drop", 422), ("/investigations", 401), ("/reports", 401)])
def test_bad_requests_are_refused(api, path, code):
    assert api.get("/api" + path).status_code == code


def test_search_treats_wildcards_as_text(api):
    assert api.get("/api/search", params={"q": "%%%"}).json() == []
    assert api.get("/api/vulnerabilities", params={"q": "'; drop table entities; --"}).json()["total"] == 0


def test_investigation_from_start_to_report(api):
    flaw, group = eid(api, "CVE-2026-1001", "vulnerability"), eid(api, "Night Owl", "threat_actor")
    i = api.post("/api/investigations", headers=A, json={"title": "Gateway", "question": "Who?", "entityIds": [group, flaw, "ghost"]}).json()
    at = f"/api/investigations/{i['id']}"
    assert i["order"] == [group, flaw] and i["graph"]["edges"]
    lib = eid(api, "Log4j2", "software")
    assert api.put(f"{at}/items/{lib}", headers=A).status_code == 204 and api.put(f"{at}/items/{lib}", headers=A).status_code == 204
    assert api.delete(f"{at}/items/{lib}", headers=A).status_code == 204
    assert api.patch(at, headers=A, json={"notes": "secret lead"}).json()["notes"] == "secret lead"
    # An observed finding needs a source; an inferred one may stand alone.
    assert api.post(f"{at}/findings", headers=A, json={"statement": "Seen", "state": "observed", "evidenceIds": []}).status_code == 422
    f = api.post(f"{at}/findings", headers=A, json={"statement": "Seen", "state": "observed", "evidenceIds": [i["evidence"][0]["id"]]}).json()["findings"][0]
    api.post(f"{at}/findings", headers=A, json={"statement": "Perhaps linked", "state": "inferred", "evidenceIds": []})
    text = str(api.get(f"{at}/analysis", headers=A).json())
    assert "Seen" in text and "Perhaps linked" in text and "secret lead" not in text
    r = api.post("/api/reports", headers=A, json={"kind": "investigation", "investigationId": i["id"]}).json()
    again = api.post("/api/reports", headers=A, json={"kind": "investigation", "investigationId": i["id"]}).json()
    assert r["digest"] == again["digest"] and len(r["digest"]) == 64
    md = api.get(f"/api/reports/{r['id']}/export?format=md", headers=A).text
    assert "## Sources" in md and "(Observed [" in md and "secret lead" not in md
    assert api.get(f"/api/reports/{r['id']}/export?format=json", headers=A).json()["digest"] == r["digest"]
    stix = api.get(f"/api/reports/{r['id']}/export?format=stix", headers=A).json()
    check_stix(stix)
    assert api.delete(f"{at}/findings/{f['id']}", headers=A).status_code == 204
    assert api.delete(at, headers=A).status_code == 204
    assert api.get(f"/api/reports/{r['id']}", headers=A).status_code == 200, "a report outlives its investigation"
    assert api.delete(f"/api/reports/{r['id']}", headers=A).status_code == 204


def check_stix(bundle):
    ids = {o["id"] for o in bundle["objects"]}
    assert bundle["type"] == "bundle" and len(ids) == len(bundle["objects"]) > 2
    for o in bundle["objects"]:
        assert re.fullmatch(rf"{o['type']}--[0-9a-f-]{{36}}", o["id"]) and o["spec_version"] == "2.1"
        if o["type"] == "relationship":
            assert o["source_ref"] in ids and o["target_ref"] in ids and 0 <= o["confidence"] <= 100


def test_another_workspace_sees_nothing(api):
    i = api.post("/api/investigations", headers=A, json={"title": "Private", "entityIds": []}).json()
    at = f"/api/investigations/{i['id']}"
    r = api.post("/api/reports", headers=A, json={"kind": "answer", "question": "CVE-2026-1001"}).json()
    assert api.get("/api/investigations", headers=B).json() == [] and api.get("/api/reports", headers=B).json() == []
    for method, path in (("GET", at), ("PATCH", at), ("DELETE", at), ("GET", at + "/analysis"), ("GET", f"/api/reports/{r['id']}"), ("GET", f"/api/reports/{r['id']}/export"), ("DELETE", f"/api/reports/{r['id']}")):
        assert api.request(method, path, headers=B, json={} if method == "PATCH" else None).status_code == 404
    assert api.post("/api/reports", headers=B, json={"kind": "investigation", "investigationId": i["id"]}).status_code == 404


def test_the_key_itself_is_never_stored(api, db):
    from sqlalchemy import select

    from app.models import AuditLog, Investigation
    api.post("/api/investigations", headers=A, json={"title": "x"})
    key = A["X-Workspace-Key"]
    assert key not in db.scalars(select(Investigation.workspace)).all()
    assert not [a for a in db.scalars(select(AuditLog)) if key in f"{a.actor}{a.subject}"]


def test_scenario_report_is_marked_as_invented(api):
    p = next(x for x in api.get("/api/scenarios").json() if x["entity"]["synthetic"])
    r = api.post("/api/reports", headers=A, json={"kind": "scenario", "entityId": p["entity"]["id"], "event": "unavailable"}).json()
    assert r["body"]["synthetic"] is True and all(c["state"] == "hypothetical" for c in r["body"]["summary"])
    assert "invented organisations" in api.get(f"/api/reports/{r['id']}/export", headers=A).text


def test_markdown_cannot_be_broken_by_a_title(api):
    r = api.post("/api/investigations", headers=A, json={"title": "[x](javascript:alert(1)) <img>", "entityIds": []}).json()
    rep = api.post("/api/reports", headers=A, json={"kind": "investigation", "investigationId": r["id"]}).json()
    md = api.get(f"/api/reports/{rep['id']}/export", headers=A).text
    assert "](javascript" not in md.replace("\\]", "") and "<img" not in md.replace("\\<", "")


def test_operator_endpoint(api, monkeypatch):
    from app.core.config import settings
    from app.ingestion import runner
    ran = []
    monkeypatch.setattr(runner, "run_all", lambda db, only: ran.append(only))
    ok = {"Authorization": "Bearer operator-secret"}
    assert api.post("/api/admin/ingest").status_code == 401 and api.post("/api/admin/ingest", headers={"Authorization": "Bearer no"}).status_code == 401
    assert api.post("/api/admin/ingest?source=nope", headers=ok).status_code == 422
    assert api.post("/api/admin/ingest?source=cisa-kev", headers=ok).status_code == 202 and ran == [["cisa-kev"]]
    monkeypatch.setattr(settings(), "admin_token", "")
    assert api.post("/api/admin/ingest", headers=ok).status_code == 403


def test_rate_limit(api, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings(), "trust_proxy", True)
    monkeypatch.setattr(settings(), "rate_limit_per_minute", 3)
    codes = [api.get("/api/health", headers={"X-Real-IP": "203.0.113.9"}).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    assert api.get("/api/health", headers={"X-Real-IP": "203.0.113.10"}).status_code == 200


def test_stix_export_of_a_graph(api):
    ids = ",".join(eid(api, q, t) for q, t in (("Night Owl", "threat_actor"), ("CVE-2026-1001", "vulnerability"), ("Sweden", "country"), ("Acme Gateway", "software")))
    check_stix(api.get("/api/export/stix", params={"ids": ids}).json())


def test_the_probe_leaves_the_database_alone(api):
    from sqlalchemy import event

    from app.core.db import engine

    used = []

    def note(*_):
        used.append(1)

    event.listen(engine, "checkout", note)
    try:
        assert api.get("/api/live").json() == {"ok": True}
        assert not used
        api.get("/api/health")
        assert used
    finally:
        event.remove(engine, "checkout", note)


def test_only_the_proxy_gets_in_when_a_secret_is_set(api, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings(), "proxy_secret", "between-us")
    assert api.get("/api/health").status_code == 403
    assert api.get("/api/health", headers={"X-Proxy-Secret": "guess"}).status_code == 403
    assert api.get("/api/health", headers={"X-Proxy-Secret": "between-us"}).status_code == 200
    assert api.get("/api/live").status_code == 200


def test_only_the_scheduler_starts_an_update(api, monkeypatch):
    from app.core.config import settings
    from app.ingestion import runner
    monkeypatch.setattr(runner, "refresh", lambda: 3)
    monkeypatch.setattr(settings(), "proxy_secret", "between-us")
    path, tick = "/api/scheduled/refresh", {"X-Neon-Trigger-Invocation-Id": "abc"}
    assert api.post(path, headers=tick).status_code == 403  # off unless the host is known to strip the header
    monkeypatch.setattr(settings(), "neon_triggers", True)
    assert api.post(path).status_code == 401
    assert api.post(path, headers=tick).json() == {"ok": True, "sources": 3}

    def broken():
        raise RuntimeError("no network")

    monkeypatch.setattr(runner, "refresh", broken)
    assert api.post(path, headers=tick).json() == {"ok": False}


def test_a_scheduled_visit_drops_old_audit_entries(api, monkeypatch):
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import func, select

    from app.core.db import SessionLocal
    from app.ingestion import runner
    from app.models import AuditLog
    monkeypatch.setattr(runner, "due", lambda db: [])
    with SessionLocal() as db:
        db.add(AuditLog(actor="old", action="test", at=datetime.now(UTC) - timedelta(days=400)))
        db.commit()
        assert runner.refresh() == 0
        assert not db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.actor == "old"))
