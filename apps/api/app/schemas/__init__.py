"""API contracts. The web client validates the same shapes with Zod in packages/shared-types."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

State = Literal["observed", "reported", "inferred", "hypothetical"]


class EntityOut(BaseModel):
    id: str
    type: str
    name: str
    description: str | None
    aliases: list[str]
    firstSeen: datetime | None
    lastUpdated: datetime | None
    verification: str
    synthetic: bool
    meta: dict


class EvidenceOut(BaseModel):
    id: str
    entityId: str
    sourceId: str
    sourceName: str
    sourceUrl: str
    title: str
    excerpt: str | None
    language: str
    publishedAt: datetime | None
    retrievedAt: datetime
    evidenceType: str
    verification: str
    meta: dict


class RelationshipOut(BaseModel):
    id: str
    source: str
    target: str
    type: str
    confidence: float
    state: State
    sourceId: str
    sourceName: str
    sourceReference: str
    evidenceId: str | None
    rationale: str | None
    firstSeen: datetime | None
    lastSeen: datetime | None


class GraphOut(BaseModel):
    nodes: list[EntityOut]
    edges: list[RelationshipOut]
    totals: dict[str, int] = Field(default_factory=dict, description="Neighbours per type before limits")
    truncated: bool = False


class Claim(BaseModel):
    text: str
    state: State
    evidence: list[str] = []
    entities: list[str] = []


class Step(BaseModel):
    tool: str
    args: dict
    found: int


class Analysis(BaseModel):
    question: str
    title: str
    summary: list[Claim]
    known: list[Claim]
    why: list[Claim]
    connections: list[Claim]
    confidence: str
    unknown: list[str]
    steps: list[str]
    entities: list[EntityOut]
    evidence: list[EvidenceOut]
    trace: list[Step]
    engine: str
    link: str | None = None
    asOf: datetime


class InvestigationIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    question: str = Field(default="", max_length=2000)
    entityIds: list[str] = Field(default=[], max_length=200)


class InvestigationPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    question: str | None = Field(default=None, max_length=2000)
    notes: str | None = Field(default=None, max_length=50_000)
    status: Literal["open", "closed"] | None = None


class FindingIn(BaseModel):
    statement: str = Field(min_length=1, max_length=2000)
    state: State
    evidenceIds: list[str] = Field(default=[], max_length=50)


class ReportIn(BaseModel):
    kind: Literal["investigation", "scenario", "answer"]
    investigationId: str | None = None
    entityId: str | None = None
    event: Literal["unavailable", "compromised"] = "unavailable"
    question: str | None = Field(default=None, max_length=500)


class ProofIn(BaseModel):
    token: str = Field(min_length=16, max_length=512)


Feature = Literal["watchlist", "inventory", "team", "reports", "api"]


class WaitlistIn(BaseModel):
    """Asks what people do and have done, which predicts more than whether they like an idea."""
    email: str = Field(max_length=254, pattern=r"^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$")
    feature: Feature
    role: Literal["it", "security", "msp", "journalist", "researcher", "student", "other"]
    size: Literal["1", "2-10", "11-50", "51-250", "251+"]
    frequency: Literal["daily", "weekly", "monthly", "rarely"]
    budget: Literal["0", "1-9", "10-29", "30-99", "100+", "employer"]
    story: str = Field(default="", max_length=2000)
    call: bool = False
    contact: str = Field(default="", max_length=200)
    consent: Literal[True]
    website: str = Field(default="", max_length=200)
