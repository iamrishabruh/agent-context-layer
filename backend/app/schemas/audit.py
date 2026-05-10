from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class AuditEventOut(BaseModel):
    id: uuid.UUID
    request_id: uuid.UUID | None
    user_id: uuid.UUID | None
    trace_id: str
    kind: str
    actor: str
    summary: str
    payload: dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
