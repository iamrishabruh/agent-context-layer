"""AuditEvent: append-only ledger of every step the system takes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from ..db import Base
from .types import GUID


class AuditKind(str, Enum):
    REQUEST_RECEIVED = "request_received"
    CONTEXT_BUILT = "context_built"
    POLICY_PRECHECK = "policy_precheck"
    PLAN_GENERATED = "plan_generated"
    RISK_CLASSIFIED = "risk_classified"
    POLICY_DECISION = "policy_decision"
    TOOL_EXECUTED = "tool_executed"
    APPROVAL_REQUESTED = "approval_requested"
    APPROVAL_DECIDED = "approval_decided"
    DENIED = "denied"
    CLARIFY = "clarify"
    FAILED = "failed"


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("organizations.id"), nullable=False)
    request_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("agent_requests.id"), nullable=True
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(GUID(), ForeignKey("users.id"), nullable=True)
    trace_id: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[AuditKind] = mapped_column(SAEnum(AuditKind, name="audit_kind"), nullable=False)
    actor: Mapped[str] = mapped_column(String(120), nullable=False)
    summary: Mapped[str] = mapped_column(String(400), nullable=False, default="")
    payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    __table_args__ = (
        Index("ix_audit_request", "request_id"),
        Index("ix_audit_trace", "trace_id"),
    )
