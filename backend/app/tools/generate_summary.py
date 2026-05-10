"""Read-only summarization tool. Returns a deterministic structured summary."""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from ..models.user import User
from .base import Tool
from .registry import register_tool


class GenerateSummaryTool(Tool):
    name = "generate_summary"
    description = "Produce a summary string. Read-only; never modifies state."

    async def execute(
        self,
        *,
        session: AsyncSession,
        user: User,
        args: dict[str, Any],
    ) -> dict[str, Any]:
        query = args.get("query") or ""
        sources = args.get("sources") or []
        joined = "; ".join(sources[:5])
        text = (
            f"Summary for query: '{query}'. "
            f"Top sources reviewed: {joined or 'none'}. "
            "This summary was produced from scoped retrieval only; no privileged sources accessed."
        )
        return {
            "tool": self.name,
            "summary_text": text,
            "summary": "Generated read-only summary",
        }


register_tool(GenerateSummaryTool())
