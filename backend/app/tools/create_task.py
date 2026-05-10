from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from ..models.task import Task, TaskStatus
from ..models.user import User
from .base import Tool, ToolError
from .registry import register_tool


class CreateTaskTool(Tool):
    name = "create_task"
    description = "Create a follow-up task for a project owner."

    async def execute(
        self,
        *,
        session: AsyncSession,
        user: User,
        args: dict[str, Any],
    ) -> dict[str, Any]:
        title = args.get("title")
        if not title:
            raise ToolError("create_task requires a 'title' arg")
        task = Task(
            org_id=user.org_id,
            title=title,
            description=args.get("description"),
            project=args.get("project"),
            owner_email=args.get("owner_email"),
            status=TaskStatus.OPEN,
            created_by_agent=True,
            extra={"args": args},
        )
        session.add(task)
        await session.flush()
        return {
            "tool": self.name,
            "task_id": str(task.id),
            "title": task.title,
            "summary": f"Created task '{task.title}' for {task.owner_email or 'unassigned'}",
        }


register_tool(CreateTaskTool())
