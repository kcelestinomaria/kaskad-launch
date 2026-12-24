from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    ARRAY,
    BigInteger,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

ENTITY_TYPES = (
    "vulnerability", "software", "ip_address", "domain", "certificate", "malware", "threat_actor", "campaign",
    "organisation", "incident", "technology", "country", "sector", "infrastructure", "advisory", "technique",
)
RELATIONSHIP_TYPES = (
    "affects", "exploits", "uses", "communicates_with", "resolves_to", "associated_with", "targets",
    "depends_on", "observed_in", "supplied_by", "operates_in", "related_to",
)
EVIDENCE_STATES = ("observed", "reported", "inferred", "hypothetical")
EVIDENCE_TYPES = ("official_advisory", "government_report", "security_research", "news_report", "technical_record")
VERIFICATION = ("verified", "reported", "unverified")

TS = DateTime(timezone=True)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def new_id() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class Source(Base):
    __tablename__ = "sources"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    publisher_country: Mapped[str | None] = mapped_column(String(2))
    description: Mapped[str] = mapped_column(Text, default="")
    licence: Mapped[str] = mapped_column(Text, default="")
    expected_interval_hours: Mapped[int] = mapped_column(Integer, default=24)
    last_success_at: Mapped[datetime | None] = mapped_column(TS)
    last_attempt_at: Mapped[datetime | None] = mapped_column(TS)
    coverage_note: Mapped[str] = mapped_column(Text, default="")


class Entity(Base):
    __tablename__ = "entities"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    type: Mapped[str] = mapped_column(String(24))
    key: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    aliases: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    first_seen: Mapped[datetime | None] = mapped_column(TS)
    last_updated: Mapped[datetime | None] = mapped_column(TS)
    verification: Mapped[str] = mapped_column(String(12), default="reported")
    synthetic: Mapped[bool] = mapped_column(server_default=text("false"))
    meta: Mapped[dict] = mapped_column("metadata", JSONB, server_default="{}")
    # Maintained by the ingestion writer: name, aliases and description flattened for search.
    search: Mapped[str] = mapped_column(Text, server_default="")
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())

    __table_args__ = (
        UniqueConstraint("type", "key"),
        CheckConstraint(_in("type", ENTITY_TYPES), name="entity_type"),
        CheckConstraint(_in("verification", VERIFICATION), name="entity_verification"),
        Index("ix_entities_type_seen", "type", "first_seen"),
        Index("ix_entities_search_trgm", "search", postgresql_using="gin", postgresql_ops={"search": "gin_trgm_ops"}),
        Index("ix_entities_fts", text("to_tsvector('simple', search)"), postgresql_using="gin"),
        Index("ix_entities_meta", "metadata", postgresql_using="gin"),
    )


class Evidence(Base):
    """One source document supporting one entity. Many relationships may cite the same document."""

    __tablename__ = "evidence"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    entity_id: Mapped[str] = mapped_column(ForeignKey("entities.id", ondelete="CASCADE"), index=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id"), index=True)
    source_url: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    excerpt: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(5), server_default="en")
    published_at: Mapped[datetime | None] = mapped_column(TS)
    retrieved_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    evidence_type: Mapped[str] = mapped_column(String(24))
    verification: Mapped[str] = mapped_column(String(12))
    meta: Mapped[dict] = mapped_column("metadata", JSONB, server_default="{}")
    source: Mapped[Source] = relationship(lazy="joined")

    __table_args__ = (
        CheckConstraint(_in("evidence_type", EVIDENCE_TYPES), name="evidence_type"),
        CheckConstraint(_in("verification", VERIFICATION), name="evidence_verification"),
        Index("ix_evidence_published", "published_at"),
    )


class Relationship(Base):
    __tablename__ = "relationships"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    source_entity_id: Mapped[str] = mapped_column(ForeignKey("entities.id", ondelete="CASCADE"))
    target_entity_id: Mapped[str] = mapped_column(ForeignKey("entities.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(24))
    confidence: Mapped[float] = mapped_column(Float)
    evidence_state: Mapped[str] = mapped_column(String(12))
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id"), index=True)
    source_reference: Mapped[str] = mapped_column(Text)
    evidence_id: Mapped[str | None] = mapped_column(ForeignKey("evidence.id", ondelete="SET NULL"), index=True)
    rationale: Mapped[str | None] = mapped_column(Text)
    first_seen: Mapped[datetime | None] = mapped_column(TS)
    last_seen: Mapped[datetime | None] = mapped_column(TS)
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())

    __table_args__ = (
        CheckConstraint(_in("type", RELATIONSHIP_TYPES), name="relationship_type"),
        CheckConstraint(_in("evidence_state", EVIDENCE_STATES), name="relationship_state"),
        CheckConstraint("confidence BETWEEN 0 AND 1", name="relationship_confidence"),
        # A relationship that claims to be a finding must say where it came from.
        CheckConstraint("evidence_state IN ('inferred','hypothetical') OR evidence_id IS NOT NULL OR source_reference <> ''",
                        name="relationship_provenance"),
        Index("ix_rel_source", "source_entity_id", "type"),
        Index("ix_rel_target", "target_entity_id", "type"),
    )


class RawRecord(Base):
    """The untouched upstream record, so any normalised value can be checked against its origin."""

    __tablename__ = "raw_records"
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id"), primary_key=True)
    external_id: Mapped[str] = mapped_column(Text, primary_key=True)
    digest: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict] = mapped_column(JSONB)
    retrieved_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())


class IngestionRun(Base):
    __tablename__ = "ingestion_runs"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id"), index=True)
    started_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(TS)
    status: Mapped[str] = mapped_column(String(12), default="running")  # running | ok | partial | failed
    records: Mapped[int] = mapped_column(Integer, default=0)
    unchanged: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[list] = mapped_column(JSONB, server_default="[]")


class Investigation(Base):
    __tablename__ = "investigations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace: Mapped[str] = mapped_column(String(64), index=True)
    title: Mapped[str] = mapped_column(Text)
    question: Mapped[str] = mapped_column(Text, default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(12), default="open")
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(TS, server_default=func.now(), onupdate=func.now())
    items: Mapped[list[InvestigationItem]] = relationship(cascade="all, delete-orphan", order_by="InvestigationItem.added_at")
    findings: Mapped[list[Finding]] = relationship(cascade="all, delete-orphan", order_by="Finding.created_at")


class InvestigationItem(Base):
    __tablename__ = "investigation_items"
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id", ondelete="CASCADE"), primary_key=True)
    entity_id: Mapped[str] = mapped_column(ForeignKey("entities.id", ondelete="CASCADE"), primary_key=True)
    added_at: Mapped[datetime] = mapped_column(TS, server_default=func.clock_timestamp())


class Finding(Base):
    __tablename__ = "findings"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id", ondelete="CASCADE"), index=True)
    statement: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(String(12))
    evidence_ids: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.clock_timestamp())


class Report(Base):
    __tablename__ = "reports"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace: Mapped[str] = mapped_column(String(64), index=True)
    investigation_id: Mapped[str | None] = mapped_column(ForeignKey("investigations.id", ondelete="SET NULL"))
    kind: Mapped[str] = mapped_column(String(16))  # investigation | scenario | answer
    title: Mapped[str] = mapped_column(Text)
    body: Mapped[dict] = mapped_column(JSONB)
    digest: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    at: Mapped[datetime] = mapped_column(TS, server_default=func.now(), index=True)
    actor: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(48))
    subject: Mapped[str] = mapped_column(Text, default="")


class LoginSession(Base):
    """A signed-in browser. Only the digest of its cookie is kept, so a copy of this table opens nothing."""
    __tablename__ = "sessions"
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    email: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(TS)


class WaitlistEntry(Base):
    __tablename__ = "waitlist"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    email: Mapped[str] = mapped_column(Text, index=True)
    feature: Mapped[str] = mapped_column(String(24))
    answers: Mapped[dict] = mapped_column(JSONB)
    confirmed_at: Mapped[datetime | None] = mapped_column(TS)  # the person proved the address is theirs
    notified_at: Mapped[datetime | None] = mapped_column(TS)  # we were told about this entry
