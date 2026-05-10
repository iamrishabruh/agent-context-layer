from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.user import User
from ..models.workflow import WorkflowRun, WorkflowStatus
from .base import Tool, ToolError
from .registry import register_tool


class UpdateWorkflowStatusTool(Tool):
    name = "update_workflow_status"
    description = "Update the status of a workflow run for a project."

    async def execute(
        self,
        *,
        session: AsyncSession,
        user: User,
        args: dict[str, Any],
    ) -> dict[str, Any]:
        project = args.get("project")
        new_status = args.get("new_status")
        if not project or not new_status:
            raise ToolError("update_workflow_status requires 'project' and 'new_status'")
        try:
            target_status = WorkflowStatus(new_status)
        except ValueError as e:
            raise ToolError(f"Invalid status: {new_status}") from e
        run = (
            await session.execute(
                select(WorkflowRun).where(WorkflowRun.project == project)
            )
        ).scalar_one_or_none()
        if run is None:
            raise ToolError(f"No workflow run for project '{project}'")
        before = run.status.value
        run.status = target_status
        return {
            "tool": self.name,
            "project": project,
            "before": before,
            "after": target_status.value,
            "summary": f"Workflow for {project} moved {before} -> {target_status.value}",
        }


register_tool(UpdateWorkflowStatusTool())
