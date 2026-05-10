"""Direct tool tests. Tools never run without an orchestrator-owned session."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.models.task import Task
from app.tools import get_tool, all_tools
from app.tools.base import ToolError

from .fixtures import seed_minimal


def test_registry_contains_required_tools():
    names = set(all_tools().keys())
    assert {
        "create_task",
        "draft_email",
        "update_workflow_status",
        "post_internal_message",
        "generate_summary",
    } <= names


@pytest.mark.asyncio
async def test_create_task_persists_row(session, org, users):
    await seed_minimal(session, org.id)
    tool = get_tool("create_task")
    result = await tool.execute(
        session=session,
        user=users["engineer"],
        args={"title": "Follow up", "owner_email": "x@y.com"},
    )
    assert "task_id" in result
    rows = (await session.execute(select(Task))).scalars().all()
    assert any(t.title == "Follow up" for t in rows)


@pytest.mark.asyncio
async def test_draft_email_does_not_send(session, org, users):
    await seed_minimal(session, org.id)
    tool = get_tool("draft_email")
    result = await tool.execute(
        session=session,
        user=users["engineer"],
        args={"recipients": ["a@b.com"], "subject": "x", "body": "y"},
    )
    assert result["sent"] is False
    assert result["draft"]["from"] == users["engineer"].email


@pytest.mark.asyncio
async def test_update_workflow_status_requires_known_project(session, org, users):
    await seed_minimal(session, org.id)
    tool = get_tool("update_workflow_status")
    with pytest.raises(ToolError):
        await tool.execute(
            session=session,
            user=users["engineer"],
            args={"project": "does-not-exist", "new_status": "won"},
        )
