"""Post internal message: simulated. Records intent without external side effects."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.source import Message, Source, SourceKind
from ..models.user import User
from ..ingestion.embedder import embed_text
from .base import Tool, ToolError
from .registry import register_tool


class PostInternalMessageTool(Tool):
    name = "post_internal_message"
    description = "Post an internal message into a Slack channel (simulated)."

    async def execute(
        self,
        *,
        session: AsyncSession,
        user: User,
        args: dict[str, Any],
    ) -> dict[str, Any]:
        channel = args.get("channel")
        body = args.get("body")
        if not channel or not body:
            raise ToolError("post_internal_message requires 'channel' and 'body'")
        slack = (
            await session.execute(
                select(Source).where(
                    Source.org_id == user.org_id,
                    Source.kind == SourceKind.SLACK,
                )
            )
        ).scalar_one_or_none()
        if slack is None:
            raise ToolError("No slack source registered")
        msg = Message(
            source_id=slack.id,
            external_id=f"agent-msg-{datetime.now(timezone.utc).timestamp():.0f}",
            channel=channel,
            author_email=user.email,
            body=body,
            project=args.get("project"),
            extra={"posted_by": "agent"},
            embedding=embed_text(body),
            posted_at=datetime.now(timezone.utc),
        )
        session.add(msg)
        await session.flush()
        return {
            "tool": self.name,
            "message_id": str(msg.id),
            "channel": channel,
            "summary": f"Posted to {channel}: {body[:80]}",
        }


register_tool(PostInternalMessageTool())
