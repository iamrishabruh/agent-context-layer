"""Approval lifecycle tests."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.agent.orchestrator import Orchestrator
from app.approval.service import decide_approval, list_pending_approvals
from app.models.approval import ApprovalRequest, ApprovalStatus
from app.models.workflow import WorkflowRun, WorkflowStatus

from .fixtures import seed_minimal


@pytest.mark.asyncio
async def test_intern_cannot_decide_manager_approvals(session, org, users):
    await seed_minimal(session, org.id)
    orch = Orchestrator()
    result = await orch.run(
        session,
        users["engineer"],
        "Mark the Grove workflow as won.",
    )
    approvals = (await session.execute(select(ApprovalRequest))).scalars().all()
    ap = approvals[0]
    visible = await list_pending_approvals(session, users["intern"])
    assert all(v["id"] != ap.id for v in visible)
    with pytest.raises(PermissionError):
        await decide_approval(
            session, user=users["intern"], approval_id=ap.id, approve=True, note=None
        )


@pytest.mark.asyncio
async def test_manager_approves_and_action_executes(session, org, users):
    seeded = await seed_minimal(session, org.id)
    orch = Orchestrator()
    result = await orch.run(
        session,
        users["engineer"],
        "Mark the Grove workflow as won.",
    )
    approvals = (await session.execute(select(ApprovalRequest))).scalars().all()
    ap = approvals[0]
    decision = await decide_approval(
        session,
        user=users["manager"],
        approval_id=ap.id,
        approve=True,
        note="Confirmed in standup.",
    )
    assert decision["approved"] is True
    assert decision["executed"] is True

    # Verify the workflow status flipped
    run = (
        await session.execute(
            select(WorkflowRun).where(WorkflowRun.project == "grove")
        )
    ).scalar_one()
    assert run.status == WorkflowStatus.WON


@pytest.mark.asyncio
async def test_manager_rejects_and_no_execution(session, org, users):
    await seed_minimal(session, org.id)
    orch = Orchestrator()
    await orch.run(
        session,
        users["engineer"],
        "Draft an email to client@external-vendor.example with the kickoff plan.",
    )
    ap = (await session.execute(select(ApprovalRequest))).scalars().first()
    decision = await decide_approval(
        session,
        user=users["manager"],
        approval_id=ap.id,
        approve=False,
        note="External recipient unverified.",
    )
    assert decision["approved"] is False
    assert decision["executed"] is False
    refreshed = (
        await session.execute(select(ApprovalRequest).where(ApprovalRequest.id == ap.id))
    ).scalar_one()
    assert refreshed.status == ApprovalStatus.REJECTED
