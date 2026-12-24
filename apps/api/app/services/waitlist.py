"""Tells the owner about new waitlist entries. The database is the record; the email is a copy.

    python -m app.services.waitlist > waitlist.csv     everything, newest first"""

import csv
import logging
import sys
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import or_, select

from app.core.config import settings
from app.core.db import SessionLocal
from app.models import WaitlistEntry

log = logging.getLogger(__name__)
FIELDS = {"role": "Role", "size": "Organisation size", "frequency": "How often they need this", "budget": "Would pay a month",
          "story": "Last time it mattered", "call": "Open to a 15-minute call", "contact": "Other contact"}
# Time to type in the code before we hear about an address nobody has confirmed.
PATIENCE = timedelta(hours=1)


def message(e: WaitlistEntry) -> dict:
    lines = [f"Email: {e.email} ({'confirmed' if e.confirmed_at else 'NOT confirmed'})", f"Wants: {e.feature}", f"Joined: {e.created_at:%d %B %Y, %H:%M} UTC", ""]
    for key, label in FIELDS.items():
        value = e.answers.get(key)
        lines.append(f"{label}: {('Yes' if value else 'No') if isinstance(value, bool) else value or '-'}")
    out = {"from": settings().mail_from, "to": [settings().waitlist_to], "subject": f"Kaskad waitlist: {e.feature}", "text": "\n".join(lines)}
    return out | ({"reply_to": e.email} if e.confirmed_at else {})


def notify() -> int:
    """Sends what has not been sent. Safe to call at any time: failures stay queued for the next scheduled visit."""
    s = settings()
    if not (s.resend_api_key and s.waitlist_to):
        return 0
    sent = 0
    with SessionLocal() as db:
        waiting = select(WaitlistEntry).where(WaitlistEntry.notified_at.is_(None), or_(
            WaitlistEntry.confirmed_at.is_not(None), WaitlistEntry.created_at < datetime.now(UTC) - PATIENCE))
        for e in db.scalars(waiting.order_by(WaitlistEntry.created_at).limit(50).with_for_update(skip_locked=True)).all():
            try:
                httpx.post("https://api.resend.com/emails", json=message(e), timeout=15, headers={
                    "Authorization": f"Bearer {s.resend_api_key}", "Idempotency-Key": f"{e.id}-{bool(e.confirmed_at)}"}).raise_for_status()
            except httpx.HTTPError as exc:
                log.warning("waitlist email not sent, will retry: %s", type(exc).__name__)
                break
            e.notified_at = datetime.now(UTC)
            sent += 1
        db.commit()
    return sent


def cell(value: object) -> str:
    """Spreadsheets run cells that start like a formula, and strangers wrote these."""
    word = "" if value is None else str(value)
    return f"'{word}" if word[:1] in ("=", "+", "-", "@", "\t", "\r") else word


def export(out) -> None:
    rows = csv.writer(out)
    rows.writerow(["joined", "email", "confirmed", "feature", *FIELDS])
    with SessionLocal() as db:
        for e in db.scalars(select(WaitlistEntry).order_by(WaitlistEntry.created_at.desc())):
            rows.writerow([cell(v) for v in (e.created_at.isoformat(timespec="minutes"), e.email, bool(e.confirmed_at), e.feature, *(e.answers.get(k) for k in FIELDS))])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", newline="")
    export(sys.stdout)
