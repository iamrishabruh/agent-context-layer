"""Tool ABC. Tools never bypass the orchestrator; they always run with a session
that the orchestrator owns and they always return a structured `result` dict
that becomes part of the audit record.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from ..models.user import User


class ToolError(Exception):
    pass


class Tool(ABC):
    name: str = ""
    description: str = ""

    @abstractmethod
    async def execute(
        self,
        *,
        session: AsyncSession,
        user: User,
        args: dict[str, Any],
    ) -> dict[str, Any]:
        """Run the tool. Must return a JSON-serializable result dict."""
