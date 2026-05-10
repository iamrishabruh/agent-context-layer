from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ApprovalOut(BaseModel):
    id: uuid.UUID
    action_id: uuid.UUID
    rule_id: str
    approver_role: str
    reason: str | None = None
    status: str
    created_at: datetime
    decided_at: datetime | None = None
    decision_note: str | None = None
    tool: str
    tool_args: dict[str, Any]
    risk: str

    model_config = ConfigDict(from_attributes=True)


class ApprovalDecide(BaseModel):
    approve: bool
    note: str | None = None
