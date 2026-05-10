"""Context graph: nodes and typed edges over operational entities."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from ..db import Base
from .types import GUID


class NodeType(str, Enum):
    PERSON = "person"
    PROJECT = "project"
    DOCUMENT = "document"
    MESSAGE = "message"
    TASK = "task"
    WORKFLOW = "workflow"
    SOURCE = "source"
    DECISION = "decision"
    CHANNEL = "channel"


class EdgeType(str, Enum):
    OWNS = "OWNS"
    MENTIONS = "MENTIONS"
    DEPENDS_ON = "DEPENDS_ON"
    APPROVES = "APPROVES"
    BELONGS_TO = "BELONGS_TO"
    RELATED_TO = "RELATED_TO"


class ContextNode(Base):
    __tablename__ = "context_nodes"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("organizations.id"), nullable=False)
    type: Mapped[NodeType] = mapped_column(SAEnum(NodeType, name="node_type"), nullable=False)
    ref_id: Mapped[uuid.UUID | None] = mapped_column(GUID(), nullable=True)
    label: Mapped[str] = mapped_column(String(300), nullable=False)
    extra: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    __table_args__ = (Index("ix_context_node_type_label", "type", "label"),)


class ContextEdge(Base):
    __tablename__ = "context_edges"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    src_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("context_nodes.id"), nullable=False)
    dst_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("context_nodes.id"), nullable=False)
    type: Mapped[EdgeType] = mapped_column(SAEnum(EdgeType, name="edge_type"), nullable=False)
    weight: Mapped[float] = mapped_column(default=1.0, nullable=False)
    extra: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    __table_args__ = (Index("ix_context_edge_src_type", "src_id", "type"),)
