"""Contract between source adapters and the writer.

An adapter turns one upstream source into `Record`s. It never touches the database. A malformed record
raises inside `parse_one`; the runner logs it against the source and carries on with the rest.
"""

from __future__ import annotations

import html
import re
import time
import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import httpx

from app.core.config import settings

NS = uuid.UUID("6f1b1c0e-7d0c-4b0a-9a53-2f6b61736b61")
CVE_RE = re.compile(r"CVE-\d{4}-\d{4,7}", re.I)


def uid(*parts: str) -> str:
    return str(uuid.uuid5(NS, "\x1f".join(parts)))


def entity_id(type_: str, key: str) -> str:
    return uid("entity", type_, key.lower())


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def when(value: str | None) -> datetime | None:
    """Parse the date formats the sources use. Unknown stays None; it is never guessed."""
    if not value or value in {"NaT", "Not available"}:
        return None
    value = value.strip()
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        try:
            dt = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def plain_text(markup: str | None, limit: int = 600) -> str:
    """Upstream HTML becomes inert text here, before storage. Nothing downstream renders source markup."""
    text = re.sub(r"<(script|style)\b.*?</\1>", " ", markup or "", flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(text)))).strip()
    # Removing a citation can leave two full stops behind. Paths such as "/.." keep theirs.
    text = re.sub(r"(?<=[\w)\]])\.\s?\.(?=\s|$)", ".", text)
    return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0] + "…"


def safe_url(url: str | None) -> str | None:
    url = (url or "").strip()
    return url if re.match(r"^https?://[^\s<>\"']+$", url) else None


@dataclass(slots=True)
class Ent:
    type: str
    key: str
    name: str
    description: str | None = None
    aliases: Iterable[str] = ()
    first_seen: datetime | None = None
    last_updated: datetime | None = None
    verification: str = "reported"
    synthetic: bool = False
    meta: dict = field(default_factory=dict)

    @property
    def id(self) -> str:
        return entity_id(self.type, self.key)


@dataclass(slots=True)
class Ev:
    url: str
    title: str
    evidence_type: str
    verification: str = "reported"
    excerpt: str | None = None
    published_at: datetime | None = None
    language: str = "en"
    meta: dict = field(default_factory=dict)


@dataclass(slots=True)
class Rel:
    src: Ent
    tgt: Ent
    type: str
    state: str
    confidence: float
    rationale: str | None = None
    first_seen: datetime | None = None
    last_seen: datetime | None = None
    reference: str | None = None


@dataclass(slots=True)
class Record:
    """Everything learned from one upstream record. `ents[0]` is the subject the evidence attaches to."""

    external_id: str
    raw: dict
    ents: list[Ent]
    evidence: Ev | None = None
    more: list[Ev] = field(default_factory=list)
    rels: list[Rel] = field(default_factory=list)


@dataclass(slots=True)
class SourceInfo:
    id: str
    name: str
    url: str
    description: str
    licence: str
    interval_hours: int
    country: str | None = None
    coverage: str = ""


class Adapter:
    info: SourceInfo
    # CVE identifiers already in the database, supplied by the runner for sources that are queried by CVE.
    needs_known = False
    # Whether the stored original is enough to parse the record again without the network.
    replayable = True
    known_cves: list[str] = []
    missing_cves: list[str] = []

    def fetch(self, http: httpx.Client) -> Iterable[object]:
        raise NotImplementedError

    def parse_one(self, item: object) -> Iterable[Record]:
        raise NotImplementedError


def client() -> httpx.Client:
    return httpx.Client(
        headers={"User-Agent": settings().user_agent, "Accept": "application/json, application/xml;q=0.9, */*;q=0.5"}, follow_redirects=True,
        timeout=httpx.Timeout(45, connect=10),
    )


def get(http: httpx.Client, url: str, *, attempts: int = 4, **kw) -> httpx.Response:
    """GET with backoff on outages and rate limits, honouring Retry-After."""
    for attempt in range(attempts):
        try:
            r = http.get(url, **kw)
            if r.status_code not in {403, 429, 500, 502, 503, 504} or attempt == attempts - 1:
                r.raise_for_status()
                return r
            pause = r.headers.get("retry-after", "")
            wait = min(int(pause), 60) if pause.isdigit() else 2 ** (attempt + 1)
        except httpx.TransportError:
            if attempt == attempts - 1:
                raise
            wait = 2 ** (attempt + 1)
        time.sleep(wait)
    raise RuntimeError("unreachable")
