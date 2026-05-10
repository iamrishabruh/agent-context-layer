from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..models.agent import AgentRequest
from ..models.approval import ApprovalRequest, ApprovalStatus
from ..models.audit import AuditEvent
from ..models.source import Source
from ..models.user import User
from ..security import current_user

router = APIRouter()


@router.get("/summary")
async def dashboard_summary(
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    n_sources = (
        await session.execute(
            select(func.count(Source.id)).where(Source.org_id == user.org_id)
        )
    ).scalar_one()
    n_requests = (
        await session.execute(
            select(func.count(AgentRequest.id)).where(AgentRequest.org_id == user.org_id)
        )
    ).scalar_one()
    n_pending = (
        await session.execute(
            select(func.count(ApprovalRequest.id)).where(
                ApprovalRequest.org_id == user.org_id,
                ApprovalRequest.status == ApprovalStatus.PENDING,
            )
        )
    ).scalar_one()
    recent_requests = (
        await session.execute(
            select(AgentRequest)
            .where(AgentRequest.org_id == user.org_id)
            .order_by(AgentRequest.created_at.desc())
            .limit(5)
        )
    ).scalars().all()
    recent_audit = (
        await session.execute(
            select(AuditEvent)
            .where(AuditEvent.org_id == user.org_id)
            .order_by(AuditEvent.created_at.desc())
            .limit(10)
        )
    ).scalars().all()
    return {
        "sources_count": n_sources,
        "requests_count": n_requests,
        "pending_approvals": n_pending,
        "recent_requests": [
            {"id": str(r.id), "query": r.query, "status": r.status.value, "created_at": r.created_at}
            for r in recent_requests
        ],
        "recent_audit": [
            {
                "id": str(e.id),
                "kind": e.kind.value,
                "actor": e.actor,
                "summary": e.summary,
                "created_at": e.created_at,
            }
            for e in recent_audit
        ],
    }
