"""Draft email tool.

The MVP only DRAFTS emails. There is no send-side effect because real outbound
messaging requires production-grade controls (DKIM, audit, reply tracking) that
are out of scope for this demo.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from ..models.user import User
from .base import Tool
from .registry import register_tool


class DraftEmailTool(Tool):
    name = "draft_email"
    description = "Prepare a draft email. Never actually sends."

    async def execute(
        self,
        *,
        session: AsyncSession,
        user: User,
        args: dict[str, Any],
    ) -> dict[str, Any]:
        recipients = args.get("recipients") or []
        subject = args.get("subject") or "(no subject)"
        body = args.get("body") or ""
        return {
            "tool": self.name,
            "draft": {
                "from": user.email,
                "to": recipients,
                "subject": subject,
                "body": body,
            },
            "sent": False,
            "summary": f"Drafted email '{subject}' to {', '.join(recipients) or '[]'} (not sent)",
        }


register_tool(DraftEmailTool())
