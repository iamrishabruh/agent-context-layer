"""AgentRequest, AgentPlan, AgentAction.

A single user request creates exactly one AgentRequest. Generating a plan
produces one AgentPlan with structured fields (intent, rationale, tool, args,
clarifying_question?). Each tool call (or rejected proposal) creates one
AgentAction with a status reflecting the policy + execution outcome.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from ..db import Base
from .types import GUID


class AgentRequestStatus(str, Enum):
    PENDING = "pending"
    PLANNED = "planned"
    EXECUTED = "executed"
    NEEDS_APPROVAL = "needs_approval"
    DENIED = "denied"
    CLARIFY = "clarify"
    FAILED = "failed"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ActionStatus(str, Enum):
    PROPOSED = "proposed"
    APPROVED = "approved"
    EXECUTED = "executed"
    REJECTED = "rejected"
    DENIED = "denied"
    FAILED = "failed"


class AgentRequest(Base):
    __tablename__ = "agent_requests"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("organizations.id"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id"), nullable=False)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[AgentRequestStatus] = mapped_column(
        SAEnum(AgentRequestStatus, name="agent_request_status"),
        default=AgentRequestStatus.PENDING,
        nullable=False,
    )
    trace_id: Mapped[str] = mapped_column(String(64), nullable=False)
    extra: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class AgentPlan(Base):
    __tablename__ = "agent_plans"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("agent_requests.id"), nullable=False
    )
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    raw_output: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    confidence: Mapped[float] = mapped_column(default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class AgentAction(Base):
    __tablename__ = "agent_actions"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    plan_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("agent_plans.id"), nullable=False)
    request_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("agent_requests.id"), nullable=False
    )
    tool: Mapped[str] = mapped_column(String(80), nullable=False)
    args: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    risk: Mapped[RiskLevel] = mapped_column(
        SAEnum(RiskLevel, name="risk_level"), default=RiskLevel.LOW, nullable=False
    )
    status: Mapped[ActionStatus] = mapped_column(
        SAEnum(ActionStatus, name="action_status"), default=ActionStatus.PROPOSED, nullable=False
    )
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
