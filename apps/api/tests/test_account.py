import io
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.core.config import settings
from app.core.db import SessionLocal
from app.models import Investigation, LoginSession, WaitlistEntry
from app.services import waitlist

KEY = {"X-Workspace-Key": "k" * 43}
ANSWERS = {"feature": "watchlist", "role": "it", "size": "11-50", "frequency": "weekly", "budget": "10-29", "consent": True}


@pytest.fixture(autouse=True)
def accounts(database, monkeypatch):
    """Accounts on, with a stand-in for the tables Neon keeps, and nothing left over between tests."""
    from app.api import account
    monkeypatch.setattr(settings(), "auth_url", "https://auth.example/db/auth")
    for limit in (account.joining, account.proving):
        limit.hits.clear()
    with SessionLocal() as db:
        db.execute(text("CREATE SCHEMA IF NOT EXISTS neon_auth"))
        db.execute(text('CREATE TABLE IF NOT EXISTS neon_auth."user" (id uuid PRIMARY KEY, email text, "emailVerified" boolean, banned boolean)'))
        db.execute(text('CREATE TABLE IF NOT EXISTS neon_auth.session (token text, "expiresAt" timestamptz, "userId" uuid REFERENCES neon_auth."user" ON DELETE CASCADE)'))
        for table in ("waitlist", "sessions", 'neon_auth."user" CASCADE'):
            db.execute(text(f"TRUNCATE {table}"))
        db.commit()


def proof(email: str, verified=True, banned=False, minutes=5, user=None) -> str:
    token, user = uuid.uuid4().hex, user or uuid.uuid4()
    with SessionLocal() as db:
        db.execute(text('INSERT INTO neon_auth."user" VALUES (:u, :e, :v, :b) ON CONFLICT DO NOTHING'), {"u": user, "e": email, "v": verified, "b": banned})
        db.execute(text("INSERT INTO neon_auth.session VALUES (:t, :x, :u)"), {"t": token, "x": datetime.now(UTC) + timedelta(minutes=minutes), "u": user})
        db.commit()
    return token


@pytest.fixture
def browser(api):
    """A browser of its own. The cookie is Secure, so the address is https."""
    return lambda: TestClient(api.app, base_url="https://testserver")


def sign_in(c, email="ada@example.com", **kw):
    r = c.post("/api/account/session", json={"token": proof(email, **kw)})
    assert r.status_code == 200, r.text
    return c


def test_private_work_needs_an_account_and_stays_with_it(browser):
    ada, bob, nobody = sign_in(browser()), sign_in(browser(), "bob@example.com"), browser()
    made = ada.post("/api/investigations", json={"title": "Mine"}).json()["id"]
    assert ada.get(f"/api/investigations/{made}").status_code == 200
    assert bob.get(f"/api/investigations/{made}").status_code == 404
    assert nobody.get("/api/investigations", headers=KEY).status_code == 401  # a browser key no longer opens anything
    assert nobody.get("/api/briefing").status_code == 200  # public pages stay open
    assert ada.delete(f"/api/investigations/{made}").status_code == 204


def test_the_cookie_is_locked_down_and_stored_as_a_digest(browser):
    c = browser()
    r = c.post("/api/account/session", json={"token": proof("ada@example.com")})
    cookie = r.headers["set-cookie"].lower()
    assert all(x in cookie for x in ("httponly", "secure", "samesite=lax", "path=/api"))
    with SessionLocal() as db:
        assert db.scalar(select(LoginSession.digest)) != c.cookies["kaskad_session"]


@pytest.mark.parametrize("bad", [{"verified": False}, {"banned": True}, {"minutes": -1}])
def test_a_weak_proof_is_refused(browser, bad):
    assert browser().post("/api/account/session", json={"token": proof("eve@example.com", **bad)}).status_code == 401


def test_a_proof_works_once(browser):
    token = proof("ada@example.com")
    assert browser().post("/api/account/session", json={"token": token}).status_code == 200
    assert browser().post("/api/account/session", json={"token": token}).status_code == 401


def test_work_from_before_accounts_follows_its_owner(browser, monkeypatch):
    c = browser()
    monkeypatch.setattr(settings(), "auth_url", "")
    made = c.post("/api/investigations", headers=KEY, json={"title": "Early"}).json()["id"]
    monkeypatch.setattr(settings(), "auth_url", "https://auth.example")
    assert c.post("/api/account/session", json={"token": proof("ada@example.com")}, headers=KEY).json()["moved"] >= 1
    assert c.get(f"/api/investigations/{made}").status_code == 200
    assert sign_in(browser(), "bob@example.com").get(f"/api/investigations/{made}").status_code == 404
    c.delete(f"/api/investigations/{made}")


def test_signing_out_and_expiry(browser):
    c = sign_in(browser())
    assert c.get("/api/account").json()["email"] == "ada@example.com"
    kept = c.cookies["kaskad_session"]
    assert c.delete("/api/account/session").status_code == 204
    assert browser().get("/api/investigations", headers={"Cookie": f"kaskad_session={kept}"}).status_code == 401
    c = sign_in(browser())
    with SessionLocal() as db:
        db.execute(text("UPDATE sessions SET expires_at = now() - interval '1 minute'"))
        db.commit()
    assert c.get("/api/investigations").status_code == 401


def test_deleting_an_account_removes_everything(browser):
    c = sign_in(browser())
    made = c.post("/api/investigations", json={"title": "Mine"}).json()["id"]
    c.post("/api/waitlist", json={**ANSWERS, "email": "ada@example.com"})
    assert c.delete("/api/account").status_code == 204
    assert c.get("/api/account").json()["email"] is None
    with SessionLocal() as db:
        assert db.get(Investigation, made) is None
        assert not db.scalars(select(WaitlistEntry)).all()
        assert db.scalar(text('SELECT count(*) FROM neon_auth."user"')) == 0


def test_the_waitlist_is_confirmed_by_signing_in(browser):
    c = browser()
    assert c.post("/api/waitlist", json={**ANSWERS, "email": " Ada@Example.com "}).json() == {"confirmed": False}
    assert c.get("/api/account").json()["waitlist"] == []
    sign_in(c)
    assert c.get("/api/account").json()["waitlist"] == ["watchlist"]
    assert c.post("/api/waitlist", json={**ANSWERS, "email": "ada@example.com", "feature": "api"}).json() == {"confirmed": True}
    # Someone else's address is not confirmed just because we know who is asking.
    assert c.post("/api/waitlist", json={**ANSWERS, "email": "bob@example.com"}).json() == {"confirmed": False}
    assert c.delete("/api/waitlist").status_code == 204
    with SessionLocal() as db:
        assert [e.email for e in db.scalars(select(WaitlistEntry))] == ["bob@example.com"]


def test_the_waitlist_turns_away_nonsense(browser):
    c = browser()
    for bad in ({"email": "no"}, {"consent": False}, {"feature": "magic"}, {"budget": "lots"}, {"story": "x" * 2001}):
        assert c.post("/api/waitlist", json={**ANSWERS, "email": "a@example.com", **bad}).status_code == 422
    assert c.post("/api/waitlist", json={**ANSWERS, "email": "bot@example.com", "website": "spam"}).status_code == 201
    with SessionLocal() as db:
        assert not db.scalars(select(WaitlistEntry)).all()
    codes = [c.post("/api/waitlist", json={**ANSWERS, "email": f"p{i}@example.com"}).status_code for i in range(9)]
    assert codes[-1] == 429 and codes[0] == 201


def test_the_owner_hears_about_each_entry_once_even_after_a_failure(browser, monkeypatch):
    sent, broken = [], [True]

    def post(url, json, headers, timeout):
        if not broken[0]:
            sent.append(json)
        return httpx.Response(500 if broken[0] else 200, request=httpx.Request("POST", url))

    monkeypatch.setattr(waitlist.httpx, "post", post)
    c = sign_in(browser())
    c.post("/api/waitlist", json={**ANSWERS, "email": "ada@example.com", "story": "Citrix, last week", "call": True})
    assert waitlist.notify() == 0  # not set up: stored, not sent
    monkeypatch.setattr(settings(), "resend_api_key", "key")
    monkeypatch.setattr(settings(), "waitlist_to", "owner@example.com")
    assert waitlist.notify() == 0
    broken[0] = False
    assert waitlist.notify() == 1 and waitlist.notify() == 0
    assert sent[0]["to"] == ["owner@example.com"] and sent[0]["reply_to"] == "ada@example.com"
    assert "Citrix, last week" in sent[0]["text"] and "15-minute call: Yes" in sent[0]["text"]
    # An address nobody confirms is reported after an hour, marked as such.
    c.post("/api/waitlist", json={**ANSWERS, "email": "typo@example.com"})
    assert waitlist.notify() == 0
    with SessionLocal() as db:
        db.execute(text("UPDATE waitlist SET created_at = now() - interval '2 hours' WHERE email = 'typo@example.com'"))
        db.commit()
    assert waitlist.notify() == 1
    assert "NOT confirmed" in sent[1]["text"] and "reply_to" not in sent[1]


def test_the_export_is_safe_to_open_in_a_spreadsheet(browser):
    browser().post("/api/waitlist", json={**ANSWERS, "email": "a@example.com", "story": "=HYPERLINK(1)"})
    out = io.StringIO()
    waitlist.export(out)
    assert "'=HYPERLINK(1)" in out.getvalue() and "a@example.com" in out.getvalue()
