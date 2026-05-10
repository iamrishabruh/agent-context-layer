"""Source, Document, and Message models.

A `Source` is a connector instance (e.g., the Slack workspace, the Drive folder).
Documents and Messages are normalized records ingested from a source. Both have
embeddings so retrieval can score them with the same distance metric.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from ..db import Base
from .types import GUID, Vector384


class SourceKind(str, Enum):
    SLACK = "slack"
    GMAIL = "gmail"
    DRIVE = "drive"
    CLICKUP = "clickup"
    NOTION = "notion"
    SHAREPOINT = "sharepoint"


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("organizations.id"), nullable=False)
    kind: Mapped[SourceKind] = mapped_column(SAEnum(SourceKind, name="source_kind"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    # tags drive policy decisions (e.g. ["finance"], ["public"]).
    tags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    # required_role is the minimum role needed to read this source.
    required_role: Mapped[str] = mapped_column(String(40), default="engineer", nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    def __repr__(self) -> str:
        return f"<Source {self.kind.value}:{self.name}>"


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("sources.id"), nullable=False)
    external_id: Mapped[str] = mapped_column(String(200), nullable=False)
    title: Mapped[str] = mapped_column(String(400), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    owner_email: Mapped[str | None] = mapped_column(String(200), nullable=True)
    project: Mapped[str | None] = mapped_column(String(120), nullable=True)
    extra: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    embedding = mapped_column(Vector384(), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    __table_args__ = (Index("ix_documents_source_external", "source_id", "external_id", unique=True),)


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("sources.id"), nullable=False)
    external_id: Mapped[str] = mapped_column(String(200), nullable=False)
    channel: Mapped[str | None] = mapped_column(String(200), nullable=True)
    author_email: Mapped[str | None] = mapped_column(String(200), nullable=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    project: Mapped[str | None] = mapped_column(String(120), nullable=True)
    extra: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    embedding = mapped_column(Vector384(), nullable=True)
    posted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    __table_args__ = (Index("ix_messages_source_external", "source_id", "external_id", unique=True),)
