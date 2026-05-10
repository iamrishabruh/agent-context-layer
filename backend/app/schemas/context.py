from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ContextSearchQuery(BaseModel):
    query: str
    top_k: int = 8


class ContextHit(BaseModel):
    id: uuid.UUID
    kind: str  # "document" | "message"
    source_kind: str
    source_name: str
    title: str
    snippet: str
    score: float
    project: str | None = None
    owner_email: str | None = None
    updated_at: datetime
    stale: bool = False
    redacted: bool = False


class GraphNeighbor(BaseModel):
    type: str
    label: str
    edge: str


class ContextPacketOut(BaseModel):
    request_id: uuid.UUID | None = None
    user: dict[str, Any]
    query: str
    retrieved: list[ContextHit] = Field(default_factory=list)
    graph: list[GraphNeighbor] = Field(default_factory=list)
    permitted_sources: list[str] = Field(default_factory=list)
    denied_sources: list[str] = Field(default_factory=list)
    signals: dict[str, Any] = Field(default_factory=dict)
    confidence: float = 0.0
