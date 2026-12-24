"""Access control.

Two separate worlds: public intelligence (readable by anyone who can reach the server) and private
workspaces (investigations). Where accounts are on, a workspace belongs to an account. Otherwise it is addressed by a
random 256-bit key that lives in the user's browser. Either way only SHA-256 digests of cookies and keys reach the
database, so a database leak does not grant access.
"""

import hashlib
import hmac
import re
import time
from collections import defaultdict, deque

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.models import LoginSession

from .config import settings
from .db import get_db

KEY_RE = re.compile(r"^[A-Za-z0-9_-]{43,86}$")


COOKIE = "kaskad_session"


def client_ip(request: Request) -> str:
    if settings().trust_proxy and (fwd := request.headers.get("x-real-ip")):
        return fwd
    return request.client.host if request.client else "unknown"


class Limit:
    """A tighter limit for one kind of request, counted in memory like the general one."""

    def __init__(self, times: int, seconds: int):
        self.times, self.seconds, self.hits = times, seconds, defaultdict(deque)

    def check(self, who: str) -> None:
        now, window = time.monotonic(), self.hits[who]
        while window and now - window[0] > self.seconds:
            window.popleft()
        if len(window) >= self.times:
            raise HTTPException(429, "Too many tries. Wait a while and try again.")
        window.append(now)
        if len(self.hits) > 10_000:
            self.hits = defaultdict(deque, {k: v for k, v in self.hits.items() if v and now - v[-1] < self.seconds})


def session_of(request: Request, db: Session = Depends(get_db)) -> LoginSession | None:
    cookie = request.cookies.get(COOKIE)
    if not cookie or not settings().auth_url:
        return None
    return db.scalar(select(LoginSession).where(
        LoginSession.digest == hashlib.sha256(cookie.encode()).hexdigest(), LoginSession.expires_at > func.now()))


def account_workspace(user_id: str) -> str:
    return hashlib.sha256(f"account:{user_id}".encode()).hexdigest()


def workspace(x_workspace_key: str = Header(default=""), who: LoginSession | None = Depends(session_of)) -> str:
    """Whose private work this is: the account's where accounts are on, otherwise the browser's."""
    if settings().auth_url:
        if who is None:
            raise HTTPException(401, "Sign in to open your private work.")
        return account_workspace(who.user_id)
    if not KEY_RE.match(x_workspace_key):
        raise HTTPException(401, "This request needs a valid workspace key.")
    return hashlib.sha256(x_workspace_key.encode()).hexdigest()


def operator(authorization: str = Header(default="")) -> None:
    token = settings().admin_token
    if not token:
        raise HTTPException(403, "Operator endpoints are off. Set KASKAD_ADMIN_TOKEN to enable them.")
    if not hmac.compare_digest(authorization.encode(), f"Bearer {token}".encode()):
        raise HTTPException(401, "Operator token missing or wrong.")


def scheduler(x_neon_trigger_invocation_id: str = Header(default="")) -> None:
    """Neon's scheduler sends no secret. Its header is the proof, because Neon strips it from everyone else's requests."""
    if not settings().neon_triggers:
        raise HTTPException(403, "Scheduled updates are off.")
    if not x_neon_trigger_invocation_id:
        raise HTTPException(401, "Only the scheduler may call this.")


# These check their caller themselves or give nothing away.
OPEN = {"/api/live", "/api/scheduled/refresh"}


class Guard(BaseHTTPMiddleware):
    """Per-client sliding-window rate limit plus conservative response headers."""

    def __init__(self, app):
        super().__init__(app)
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        secret = settings().proxy_secret
        if secret and request.url.path not in OPEN:
            if not hmac.compare_digest(request.headers.get("x-proxy-secret", "").encode(), secret.encode()):
                return JSONResponse({"detail": "Use the public address of this site."}, 403)
        now, window = time.monotonic(), self.hits[client_ip(request)]
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= settings().rate_limit_per_minute:
            return JSONResponse(
                {"detail": "Too many requests. Wait a minute and try again."}, 429, {"Retry-After": "60"}
            )
        window.append(now)
        if len(self.hits) > 10_000:
            self.hits = defaultdict(deque, {k: v for k, v in self.hits.items() if v and now - v[-1] < 60})
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        return response
