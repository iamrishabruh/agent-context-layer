"""Approval service: list pending approvals, decide on them, execute on approve."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..audit.logger import audit_log
from ..context_graph.roles import role_can_read
from ..models.agent import ActionStatus, AgentAction, AgentRequest, AgentRequestStatus
from ..models.approval import ApprovalRequest, ApprovalStatus
from ..models.audit import AuditKind
from ..models.user import User
from ..tools.registry import get_tool


async def list_pending_approvals(
    session: AsyncSession, user: User
) -> list[dict[str, Any]]:
    """Return approvals visible to this user, based on role hierarchy."""
    rows = (
        await session.execute(
            select(ApprovalRequest, AgentAction)
            .join(AgentAction, ApprovalRequest.action_id == AgentAction.id)
            .where(
                ApprovalRequest.org_id == user.org_id,
                ApprovalRequest.status == ApprovalStatus.PENDING,
            )
            .order_by(ApprovalRequest.created_at.desc())
        )
    ).all()
    out: list[dict[str, Any]] = []
    for ap, act in rows:
        if not role_can_read(user.role.value, ap.approver_role):
            continue
        out.append(
            {
                "id": ap.id,
                "action_id": act.id,
                "rule_id": ap.rule_id,
                "approver_role": ap.approver_role,
                "reason": ap.reason,
                "status": ap.status.value,
                "created_at": ap.created_at,
                "decided_at": ap.decided_at,
                "decision_note": ap.decision_note,
                "tool": act.tool,
                "tool_args": act.args,
                "risk": act.risk.value,
            }
        )
    return out


async def decide_approval(
    session: AsyncSession,
    *,
    user: User,
    approval_id,
    approve: bool,
    note: str | None,
) -> dict[str, Any]:
    ap = (
        await session.execute(select(ApprovalRequest).where(ApprovalRequest.id == approval_id))
    ).scalar_one_or_none()
    if ap is None:
        raise ValueError("Approval not found")
    if ap.status != ApprovalStatus.PENDING:
        raise ValueError(f"Approval already {ap.status.value}")
    if not role_can_read(user.role.value, ap.approver_role):
        raise PermissionError(
            f"Role '{user.role.value}' cannot decide approvals requiring '{ap.approver_role}'."
        )

    action = (
        await session.execute(select(AgentAction).where(AgentAction.id == ap.action_id))
    ).scalar_one_or_none()
    if action is None:
        raise ValueError("Linked action missing")
    request = (
        await session.execute(select(AgentRequest).where(AgentRequest.id == action.request_id))
    ).scalar_one_or_none()
    if request is None:
        raise ValueError("Linked request missing")

    ap.status = ApprovalStatus.APPROVED if approve else ApprovalStatus.REJECTED
    ap.decided_by = user.id
    ap.decided_at = datetime.now(timezone.utc)
    ap.decision_note = note

    if not approve:
        action.status = ActionStatus.REJECTED
        action.reason = note or "Approver rejected the proposed action."
        request.status = AgentRequestStatus.DENIED
        await audit_log(
            session,
            org_id=user.org_id,
            user_id=user.id,
            request_id=request.id,
            trace_id=request.trace_id,
            kind=AuditKind.APPROVAL_DECIDED,
            actor=f"approver:{user.email}",
            summary=f"Approval {ap.id} rejected",
            payload={"approve": False, "note": note, "rule_id": ap.rule_id},
        )
        await session.commit()
        return {
            "approval_id": str(ap.id),
            "approved": False,
            "executed": False,
            "summary": action.reason,
        }

    # Approved: execute the action
    tool = get_tool(action.tool)
    try:
        result = await tool.execute(session=session, user=user, args=action.args)
        action.status = ActionStatus.EXECUTED
        action.result = result
        request.status = AgentRequestStatus.EXECUTED
        await audit_log(
            session,
            org_id=user.org_id,
            user_id=user.id,
            request_id=request.id,
            trace_id=request.trace_id,
            kind=AuditKind.APPROVAL_DECIDED,
            actor=f"approver:{user.email}",
            summary=f"Approval {ap.id} approved",
            payload={"approve": True, "note": note, "rule_id": ap.rule_id},
        )
        await audit_log(
            session,
            org_id=user.org_id,
            user_id=user.id,
            request_id=request.id,
            trace_id=request.trace_id,
            kind=AuditKind.TOOL_EXECUTED,
            actor=f"tool:{action.tool}",
            summary=str(result.get("summary") or "tool executed"),
            payload={"args": action.args, "result": result, "post_approval": True},
        )
        await session.commit()
        return {
            "approval_id": str(ap.id),
            "approved": True,
            "executed": True,
            "summary": result.get("summary") or "Action executed.",
        }
    except Exception as e:
        action.status = ActionStatus.FAILED
        action.reason = f"{type(e).__name__}: {e}"
        request.status = AgentRequestStatus.FAILED
        await audit_log(
            session,
            org_id=user.org_id,
            user_id=user.id,
            request_id=request.id,
            trace_id=request.trace_id,
            kind=AuditKind.FAILED,
            actor="approval.service",
            summary=action.reason,
            payload={"tool": action.tool, "args": action.args},
        )
        await session.commit()
        return {
            "approval_id": str(ap.id),
            "approved": True,
            "executed": False,
            "summary": action.reason,
        }
