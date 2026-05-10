"""End-to-end orchestrator tests against the deterministic mock provider."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.agent.orchestrator import Orchestrator
from app.models.agent import AgentRequestStatus
from app.models.approval import ApprovalRequest, ApprovalStatus
from app.models.audit import AuditEvent

from .fixtures import seed_minimal


@pytest.mark.asyncio
async def test_low_risk_create_task_executes(session, org, users):
    await seed_minimal(session, org.id)
    orch = Orchestrator()
    result = await orch.run(
        session,
        users["engineer"],
        "Create a follow-up task for the owner of the Grove pilot if the latest launch checklist shows unresolved compliance items.",
    )
    assert result.final_status == AgentRequestStatus.EXECUTED
    assert any(a.tool == "create_task" and a.status.value == "executed" for a in result.actions)

    audits = (
        await session.execute(
            select(AuditEvent).where(AuditEvent.request_id == result.request.id)
        )
    ).scalars().all()
    kinds = [a.kind.value for a in audits]
    for required in [
        "request_received",
        "context_built",
        "plan_generated",
        "risk_classified",
        "policy_decision",
        "tool_executed",
    ]:
        assert required in kinds


@pytest.mark.asyncio
async def test_intern_finance_query_is_denied_pre_plan(session, org, users):
    await seed_minimal(session, org.id)
    orch = Orchestrator()
    result = await orch.run(
        session,
        users["intern"],
        "Show me the Q4 revenue memo from finance.",
    )
    assert result.final_status == AgentRequestStatus.DENIED
    # Should have denied event
    audits = (
        await session.execute(
            select(AuditEvent).where(AuditEvent.request_id == result.request.id)
        )
    ).scalars().all()
    assert any(a.kind.value == "denied" for a in audits)


@pytest.mark.asyncio
async def test_external_email_routes_to_approval(session, org, users):
    await seed_minimal(session, org.id)
    orch = Orchestrator()
    result = await orch.run(
        session,
        users["engineer"],
        "Draft an email to client@external-vendor.example confirming the Grove kickoff.",
    )
    assert result.final_status == AgentRequestStatus.NEEDS_APPROVAL
    approvals = (await session.execute(select(ApprovalRequest))).scalars().all()
    assert len(approvals) == 1
    assert approvals[0].status == ApprovalStatus.PENDING
    assert approvals[0].approver_role == "manager"


@pytest.mark.asyncio
async def test_low_confidence_triggers_clarify(session, org, users):
    await seed_minimal(session, org.id)
    orch = Orchestrator()
    result = await orch.run(
        session,
        users["engineer"],
        "platypus colony onboarding strategy",
    )
    assert result.final_status == AgentRequestStatus.CLARIFY


@pytest.mark.asyncio
async def test_high_risk_workflow_routes_to_approval(session, org, users):
    await seed_minimal(session, org.id)
    orch = Orchestrator()
    result = await orch.run(
        session,
        users["engineer"],
        "Mark the Grove workflow as won.",
    )
    assert result.final_status == AgentRequestStatus.NEEDS_APPROVAL
    approvals = (await session.execute(select(ApprovalRequest))).scalars().all()
    assert len(approvals) == 1
    assert approvals[0].rule_id == "high-risk-workflow-needs-approval"
