from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SourceOut(BaseModel):
    id: uuid.UUID
    kind: str
    name: str
    tags: list[str]
    required_role: str
    last_synced_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class DocumentOut(BaseModel):
    id: uuid.UUID
    source_id: uuid.UUID
    title: str
    body: str
    owner_email: str | None = None
    project: str | None = None
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MessageOut(BaseModel):
    id: uuid.UUID
    source_id: uuid.UUID
    channel: str | None = None
    author_email: str | None = None
    body: str
    project: str | None = None
    posted_at: datetime

    model_config = ConfigDict(from_attributes=True)
