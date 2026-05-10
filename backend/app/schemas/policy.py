from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class PolicyOut(BaseModel):
    rule_id: str
    description: str | None = None
    when: dict[str, Any]
    then: dict[str, Any]
    enabled: bool = True
