"""Accounts and the Pro waitlist.

Neon Auth proves that someone owns an email address: the browser asks it for a six-digit code and gets a short
proof back. That proof is traded here, once, for our own cookie. Without KASKAD_AUTH_URL there are no accounts, and
private work stays with the browser's key as before."""

import hashlib
import logging
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request, Response
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.security import COOKIE, KEY_RE, Limit, account_workspace, client_ip, session_of
from app.models import Investigation, LoginSession, Report, WaitlistEntry
from app.schemas import ProofIn, WaitlistIn
from app.services import waitlist

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api")
DB = Annotated[Session, Depends(get_db)]
Who = Annotated[LoginSession | None, Depends(session_of)]
LASTS = timedelta(days=60)
joining, proving = Limit(8, 3600), Limit(20, 600)

PROOF = text("""SELECT u.id::text AS id, lower(u.email) AS email FROM neon_auth.session s JOIN neon_auth."user" u ON u.id = s."userId"
                WHERE s.token = :token AND s."expiresAt" > now() AND u."emailVerified" AND NOT coalesce(u.banned, false)""")


def signed_in(who: Who) -> LoginSession:
    if who is None:
        raise HTTPException(401, "Sign in first.")
    return who


Me = Annotated[LoginSession, Depends(signed_in)]


@router.get("/account")
def account(who: Who, db: DB) -> dict[str, Any]:
    on = settings().auth_url
    joined = sorted(set(db.scalars(select(WaitlistEntry.feature).where(WaitlistEntry.email == who.email)))) if who else []
    return {"enabled": bool(on), "authUrl": on or None, "email": who.email if who else None, "waitlist": joined}


@router.post("/account/session")
def sign_in(body: ProofIn, request: Request, response: Response, tasks: BackgroundTasks, db: DB, x_workspace_key: Annotated[str, Header()] = "") -> dict[str, Any]:
    if not settings().auth_url:
        raise HTTPException(404, "Accounts are off on this server.")
    proving.check(client_ip(request))
    found = db.execute(PROOF, {"token": body.token}).first()
    if not found:
        raise HTTPException(401, "That sign-in has expired. Ask for a new code.")
    # The proof works once. From here on only our own cookie counts.
    db.execute(text("DELETE FROM neon_auth.session WHERE token = :token"), {"token": body.token})
    db.execute(delete(LoginSession).where(LoginSession.expires_at < func.now()))
    secret = secrets.token_urlsafe(32)
    db.add(LoginSession(digest=hashlib.sha256(secret.encode()).hexdigest(), user_id=found.id, email=found.email, expires_at=datetime.now(UTC) + LASTS))
    moved = 0
    if KEY_RE.match(x_workspace_key):
        # Work made in this browser before there were accounts follows its owner in.
        old = hashlib.sha256(x_workspace_key.encode()).hexdigest()
        for table in (Investigation, Report):
            values = {"workspace": account_workspace(found.id)} | ({"updated_at": Investigation.updated_at} if table is Investigation else {})
            moved += db.execute(update(table).where(table.workspace == old).values(**values)).rowcount
    # Signing in proves the address, so anything it put on the waitlist is now confirmed.
    fresh = db.execute(update(WaitlistEntry).where(WaitlistEntry.email == found.email, WaitlistEntry.confirmed_at.is_(None))
                       .values(confirmed_at=func.now(), notified_at=None)).rowcount
    db.commit()
    if fresh:
        tasks.add_task(waitlist.notify)
    response.set_cookie(COOKIE, secret, max_age=int(LASTS.total_seconds()), path="/api", secure=True, httponly=True, samesite="lax")
    return {"email": found.email, "moved": moved}


@router.delete("/account/session", status_code=204)
def sign_out(who: Who, db: DB) -> Response:
    if who:
        db.delete(who)
        db.commit()
    out = Response(status_code=204)
    out.delete_cookie(COOKIE, path="/api", secure=True, httponly=True, samesite="lax")
    return out


@router.delete("/account", status_code=204)
def delete_account(me: Me, db: DB) -> Response:
    """Removes the person and everything they made."""
    ws, user, email = account_workspace(me.user_id), me.user_id, me.email
    for i in db.scalars(select(Investigation).where(Investigation.workspace == ws)):
        db.delete(i)
    db.execute(delete(Report).where(Report.workspace == ws))
    db.execute(delete(WaitlistEntry).where(WaitlistEntry.email == email))
    db.flush()
    db.execute(delete(LoginSession).where(LoginSession.user_id == user))
    db.execute(text('DELETE FROM neon_auth."user" WHERE id::text = :id'), {"id": user})
    db.commit()
    out = Response(status_code=204)
    out.delete_cookie(COOKIE, path="/api", secure=True, httponly=True, samesite="lax")
    return out


@router.post("/waitlist", status_code=201)
def join(body: WaitlistIn, request: Request, tasks: BackgroundTasks, who: Who, db: DB) -> dict[str, bool]:
    if not settings().auth_url:
        raise HTTPException(404, "There is no waitlist on this server.")
    joining.check(client_ip(request))
    if body.website:  # A field people never see. Only a form-filling robot answers it.
        return {"confirmed": True}
    email = body.email.strip().lower()
    recent = db.scalar(select(func.count()).select_from(WaitlistEntry).where(WaitlistEntry.email == email, WaitlistEntry.created_at > func.now() - timedelta(days=1)))
    if recent >= 10:
        raise HTTPException(429, "That address has joined several times today. We have your answers.")
    sure = who is not None and who.email == email
    db.add(WaitlistEntry(email=email, feature=body.feature, confirmed_at=datetime.now(UTC) if sure else None,
                         answers=body.model_dump(exclude={"email", "feature", "website", "consent"})))
    db.commit()
    if sure:
        tasks.add_task(waitlist.notify)
    return {"confirmed": sure}


@router.delete("/waitlist", status_code=204)
def leave(me: Me, db: DB) -> Response:
    db.execute(delete(WaitlistEntry).where(WaitlistEntry.email == me.email))
    db.commit()
    return Response(status_code=204)
