import httpx
import pytest
from sqlalchemy import func, select

from app.ingestion import base, runner, snapshot, store
from app.ingestion.adapters import registry
from app.ingestion.adapters.feeds import CertSeDigest, parse_feed
from app.ingestion.base import plain_text
from app.ingestion.places import find_countries
from app.models import Entity, Evidence, IngestionRun, RawRecord, Relationship, Source
from tests import samples


def one(source, item):
    return list(registry()[source].parse_one(item))


def test_markup_never_survives_storage():
    assert base.plain_text("<p>Hi <b>there</b><script>alert(1)</script></p>") == "Hi there"
    assert "<" not in base.plain_text("&lt;img src=x onerror=alert(1)&gt;safe")


@pytest.mark.parametrize("url", ["javascript:alert(1)", "data:text/html,x", "https://a b", 'https://x"y', "", None])
def test_unsafe_links_are_refused(url):
    assert base.safe_url(url) is None


def test_unknown_dates_stay_unknown():
    assert base.when("next Tuesday") is None and base.when(None) is None
    assert base.when("Mon, 21 Dec 2026 10:00:00 +0100").isoformat() == "2026-12-21T10:00:00+01:00"


def test_kev_record_links_flaw_product_and_maker():
    r = one("cisa-kev", samples.kev())[0]
    assert [(x.type, x.state) for x in r.rels] == [("affects", "observed"), ("supplied_by", "observed")]
    assert r.ents[0].meta["exploited"] and r.ents[0].meta["ransomware"]
    with pytest.raises(ValueError):
        one("cisa-kev", samples.kev(dateAdded="soon"))


def test_nvd_dates_an_exploited_flaw_by_its_confirmation():
    r = one("nvd", samples.nvd())[0]
    assert r.ents[0].first_seen.date().isoformat() == "2026-12-10"
    assert r.ents[0].meta["cvss"]["score"] == 9.8
    fresh = one("nvd", samples.nvd("CVE-2026-5", exploited=False))[0]
    assert fresh.ents[0].name == "Flaw in Acme Gateway" and fresh.ents[0].meta.get("exploited") is None


def test_epss_outside_its_range_is_rejected():
    with pytest.raises(ValueError):
        one("first-epss", {"cve": "CVE-2026-1", "epss": "1.7", "percentile": "0.5", "date": "2026-12-01"})


def test_eurepoc_keeps_attribution_as_a_claim_and_drops_leak_sites():
    r = one("eurepoc", samples.eurepoc())[0]
    blame = next(x for x in r.rels if x.type == "associated_with")
    assert blame.state == "reported" and "not proof" in blame.rationale
    assert [e.url for e in r.more] == ["https://news.example/owl"]
    contested = one("eurepoc", samples.eurepoc(attribution_basis="Contested attribution"))[0]
    assert next(x for x in contested.rels if x.type == "associated_with").confidence < 0.3
    assert one("eurepoc", samples.eurepoc(start_date="2023-01-01 00:00:00"))[0].ents[0].meta["date_precision"] == "year"


def test_log4j_needs_a_real_product():
    with pytest.raises(ValueError):
        one("cisa-log4j", samples.log4j(product=""))


def test_attack_skips_revoked_objects(find, db):
    assert not db.scalar(select(func.count()).select_from(Entity).where(Entity.name == "Retired"))
    owl = find("threat_actor", "Night Owl")
    kinds = set(db.scalars(select(Relationship.type).where(Relationship.source_entity_id == owl.id)))
    assert {"uses", "exploits"} <= kinds and "Citation" not in owl.description


def test_industrial_advisory():
    doc = {"title": "Acme PLC", "tracking": {"id": "ICSA-26-001-01", "initial_release_date": "2026-12-01T00:00:00Z", "current_release_date": "2026-12-01T00:00:00Z"},
           "notes": [{"title": "Critical infrastructure sectors", "text": "Energy, Water and Wastewater"}, {"title": "Risk evaluation", "text": "Could stop a pump."}]}
    tree = {"branches": [{"category": "vendor", "name": "Acme", "branches": [{"category": "product_name", "name": "PLC 5"}]}]}
    r = one("cisa-ics", {"document": doc, "vulnerabilities": [{"cve": "CVE-2026-1001"}], "product_tree": tree})[0]
    assert {x.tgt.name for x in r.rels} >= {"Energy", "Water", "Acme PLC 5"} and r.ents[0].description == "Could stop a pump."


def test_country_words_that_describe_the_attacker_are_not_places_of_harm():
    assert find_countries("Russian hackers hit a Polish power plant")[0][0] == "PL"
    assert all(i != "RU" for i, _ in find_countries("Russian hackers hit a Polish power plant"))


def test_news_reads_the_place_from_the_opening_only():
    r = one("the-record", samples.news(body="The Swedish hospital closed. Similar attacks hit Brazil and Japan last year."))[0]
    assert r.ents[0].meta["countries"] == ["SE"]
    assert all(x.state == "inferred" for x in r.rels)
    assert one("the-record", samples.news("How to stop ransomware")) == []


def test_headline_from_an_address():
    h = CertSeDigest.headline
    assert h("https://techcrunch.com/2026/12/14/a-wave-of-ai-led-hacks-hit-dozens-of-u-s-sites") == "A wave of AI-led hacks hit dozens of US sites"
    assert h("https://therecord.media/rotterdam-port-cyberattack-data", "Hamnen i Rotterdam") == "Rotterdam port cyberattack"
    assert h("https://www.svt.se/nyheter/ett-helt-vanligt-reportage") is None


def test_weekly_letter_keeps_harm_and_leaves_policy_out():
    item = {"text": "Kommunen Askeby har drabbats av ett dataintrång. Fler uppgifter väntas.", "links": ["https://www.svt.se/a"], "cites": [("SVT", "3", "12")],
            "letter": "https://www.cert.se/l", "letter_date": "2026-12-04T10:00:00Z"}
    r = one("cert-se-digest", item)[0]
    assert r.ents[0].name.endswith("dataintrång.") and r.evidence.published_at.date().isoformat() == "2026-12-03"
    assert one("cert-se-digest", item | {"text": "En ny rapport om dataintrång har publicerats. Många har drabbats."}) == []


def test_feed_formats_and_hostile_xml():
    rss = b"<rss><channel><item><title>A</title><link>https://x.example/a</link><description>b</description><pubDate>Mon, 21 Dec 2026 10:00:00 GMT</pubDate></item></channel></rss>"
    atom = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>A</title><link href="https://x.example/a"/><updated>2026-12-21T10:00:00Z</updated></entry></feed>'
    assert parse_feed(rss)[0]["link"] == parse_feed(atom)[0]["link"] == "https://x.example/a"
    with pytest.raises(Exception):  # noqa: B017
        parse_feed(b'<!DOCTYPE x [<!ENTITY a "aaaa">]><rss><channel><item><title>&a;</title></item></channel></rss>')


def counts(db):
    return [db.scalar(select(func.count()).select_from(t)) for t in (Entity, Evidence, Relationship, RawRecord)]


def test_writing_twice_changes_nothing(db):
    recs = one("cisa-kev", samples.kev())
    before = counts(db)
    store.write(db, "cisa-kev", recs)
    assert counts(db) == before
    assert store.changed(db, "cisa-kev", recs) == ([], 1)
    assert store.changed(db, "cisa-kev", one("cisa-kev", samples.kev(shortDescription="New words.")))[1] == 0


def test_a_corrected_record_withdraws_its_old_links(db):
    store.write(db, "the-record", one("the-record", samples.news(title="Danish bank hit by data breach", link="https://outlet.example/c", body="Danish.")))
    inc = db.get(Entity, base.entity_id("incident", "news:https://outlet.example/c"))
    places = select(Entity.name).join(Relationship, Relationship.target_entity_id == Entity.id).where(Relationship.source_entity_id == inc.id, Entity.type == "country")
    assert list(db.scalars(places)) == ["Denmark"]
    store.write(db, "the-record", one("the-record", samples.news(title="Norwegian bank hit by data breach", link="https://outlet.example/c", body="Norwegian.")))
    assert list(db.scalars(places)) == ["Norway"]


def test_every_relationship_has_provenance(db):
    n = db.scalar(select(func.count()).select_from(Relationship).where(Relationship.evidence_state.in_(["observed", "reported"]), Relationship.evidence_id.is_(None)))
    assert n == 0


def test_a_failing_source_is_recorded_and_the_rest_goes_on(db, monkeypatch):
    good, bad = registry()["cisa-kev"], registry()["first-epss"]

    def reply(q):
        if "cisa.gov" in q.url.host:
            return httpx.Response(200, json={"vulnerabilities": [samples.kev(), samples.kev("CVE-2026-9", dateAdded="?")]})
        return httpx.Response(404)

    monkeypatch.setattr(runner, "client", lambda: httpx.Client(transport=httpx.MockTransport(reply)))
    monkeypatch.setattr(runner, "registry", lambda: {"cisa-kev": good, "first-epss": bad})
    runs = {r.source_id: r for r in runner.run_all(db)}
    assert runs["cisa-kev"].status == "partial" and "CVE-2026-9" in runs["cisa-kev"].errors[0]["error"]
    assert runs["first-epss"].status == "failed" and runs["first-epss"].errors[0]["fatal"]
    assert db.get(Source, "cisa-kev").last_success_at and not db.get(Source, "first-epss").last_success_at
    assert "cisa-kev" not in runner.due(db) and "first-epss" in runner.due(db)
    assert db.scalar(select(func.count()).select_from(IngestionRun).where(IngestionRun.status == "running")) == 0


def test_retry_honours_the_server(monkeypatch):
    waits, replies = [], [httpx.Response(429, headers={"retry-after": "7"}), httpx.Response(503), httpx.Response(200, text="ok")]
    monkeypatch.setattr(base.time, "sleep", waits.append)
    with httpx.Client(transport=httpx.MockTransport(lambda q: replies.pop(0))) as http:
        assert base.get(http, "https://x.example").text == "ok"
    assert waits == [7, 4]


def test_reparse_reads_stored_originals(db):
    assert runner.reparse(db, "cisa-kev")[1] == 0
    with pytest.raises(ValueError, match="only part"):
        runner.reparse(db, "mitre-attack")


def test_related_reports_are_only_inferred(db):
    assert runner.link_related_reports(db) == 1
    r = db.scalars(select(Relationship).where(Relationship.source_id == "kaskad")).one()
    assert r.evidence_state == "inferred" and "vastervik" in r.rationale and "did not confirm" in r.rationale


def test_snapshot_leaves_press_out(db, tmp_path, monkeypatch):
    import gzip
    import json
    monkeypatch.setattr(snapshot, "path", lambda: tmp_path / "s.gz")
    snapshot.dump(db)
    rows = [json.loads(x) for x in gzip.open(tmp_path / "s.gz", "rt", encoding="utf-8")]
    assert rows and not [r for t, r in rows if str(r.get("key", "")).startswith("news:") or r.get("source_id") == "the-record"]
    snapshot.load_if_empty(db)  # a filled database is left alone


def test_nvd_pages_and_drains_gaps(monkeypatch):
    from app.ingestion.adapters import nvd
    asked = []

    def reply(q):
        asked.append(str(q.url))
        if "cveId=" in str(q.url):
            rows, total, start = [samples.nvd("CVE-2020-1", exploited=False)], 1, 0
        else:
            start, total = int(q.url.params["startIndex"]), 2
            rows = [samples.nvd(f"CVE-2026-{start}" if "hasKev" in str(q.url) else "CVE-2026-0")]
            total = 2 if "hasKev" in str(q.url) else 1
        return httpx.Response(200, json={"vulnerabilities": [{"cve": r} for r in rows], "resultsPerPage": 1, "totalResults": total, "startIndex": start})

    monkeypatch.setattr(nvd.time, "sleep", lambda s: None)
    a = registry()["nvd"]
    a.missing_cves = ["CVE-2020-1", "CVE-2026-0"]
    with httpx.Client(transport=httpx.MockTransport(reply)) as http:
        assert [c["id"] for c in a.fetch(http)] == ["CVE-2026-0", "CVE-2026-1", "CVE-2020-1"]
    assert not [u for u in asked if "cveId=CVE-2026-0" in u]


@pytest.mark.parametrize("vector, words", [("NETWORK", "over the internet"), ("LOCAL", "")])
def test_flaws_are_explained_in_plain_words(vector, words):
    from app.services.plain import reach
    text = reach({"vector_kind": vector, "privileges": "NONE", "interaction": "NONE"}) or ""
    assert words in text and "CVSS" not in text


def test_full_stops_left_by_citations_are_joined():
    assert plain_text("Uses stolen credentials.. It moves on. .") == "Uses stolen credentials. It moves on."
    assert plain_text("Reads files via a .. (dot dot) and more...") == "Reads files via a .. (dot dot) and more..."
