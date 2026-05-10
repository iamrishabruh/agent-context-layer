from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from .audit import AuditEventOut
from .context import ContextPacketOut


class AgentRequestCreate(BaseModel):
    query: str = Field(min_length=3)


class AgentActionOut(BaseModel):
    id: uuid.UUID
    tool: str
    args: dict[str, Any]
    risk: str
    status: str
    result: dict[str, Any] | None = None
    reason: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AgentPlanOut(BaseModel):
    id: uuid.UUID
    provider: str
    model: str
    rationale: str
    summary: str
    confidence: float
    raw_output: dict[str, Any]

    model_config = ConfigDict(from_attributes=True)


class AgentRequestOut(BaseModel):
    id: uuid.UUID
    query: str
    status: str
    trace_id: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AgentTraceOut(BaseModel):
    """The full result returned to the UI after an agent request."""

    request: AgentRequestOut
    packet: ContextPacketOut
    plan: AgentPlanOut | None = None
    actions: list[AgentActionOut] = Field(default_factory=list)
    audit: list[AuditEventOut] = Field(default_factory=list)
    final_status: str
    final_message: str
