from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..agent.orchestrator import Orchestrator
from ..db import get_session
from ..models.agent import AgentAction, AgentPlan, AgentRequest
from ..models.audit import AuditEvent
from ..models.user import User
from ..schemas.agent import (
    AgentActionOut,
    AgentPlanOut,
    AgentRequestCreate,
    AgentRequestOut,
    AgentTraceOut,
)
from ..schemas.audit import AuditEventOut
from ..schemas.context import ContextHit, ContextPacketOut
from ..schemas.context import GraphNeighbor as GraphNeighborSchema
from ..security import current_user

router = APIRouter()


@router.post("/requests", response_model=AgentTraceOut)
async def submit_request(
    body: AgentRequestCreate,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> AgentTraceOut:
    orch = Orchestrator()
    result = await orch.run(session, user, body.query)
    return await _build_trace(session, result.request.id)


@router.get("/requests", response_model=list[AgentRequestOut])
async def list_requests(
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    limit: int = 20,
) -> list[AgentRequestOut]:
    rows = (
        await session.execute(
            select(AgentRequest)
            .where(AgentRequest.org_id == user.org_id)
            .order_by(AgentRequest.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return [AgentRequestOut.model_validate(r) for r in rows]


@router.get("/requests/{request_id}", response_model=AgentTraceOut)
async def get_request(
    request_id: uuid.UUID,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> AgentTraceOut:
    return await _build_trace(session, request_id, user=user)


async def _build_trace(
    session: AsyncSession, request_id: uuid.UUID, user: User | None = None
) -> AgentTraceOut:
    request = (
        await session.execute(select(AgentRequest).where(AgentRequest.id == request_id))
    ).scalar_one_or_none()
    if request is None:
        raise HTTPException(status_code=404, detail="Request not found")
    plan = (
        await session.execute(select(AgentPlan).where(AgentPlan.request_id == request_id))
    ).scalar_one_or_none()
    actions = (
        await session.execute(
            select(AgentAction)
            .where(AgentAction.request_id == request_id)
            .order_by(AgentAction.created_at.asc())
        )
    ).scalars().all()
    audits = (
        await session.execute(
            select(AuditEvent)
            .where(AuditEvent.request_id == request_id)
            .order_by(AuditEvent.created_at.asc())
        )
    ).scalars().all()

    # Reconstruct the packet from the CONTEXT_BUILT audit event for display.
    packet_event = next((a for a in audits if a.kind.value == "context_built"), None)
    packet_payload = packet_event.payload if packet_event else {}
    requester = (
        await session.execute(select(User).where(User.id == request.user_id))
    ).scalar_one_or_none()
    user_email = requester.email if requester else ""
    role = requester.role.value if requester else ""

    final_status = request.status.value
    final_message_event = next(
        (a for a in audits if a.kind.value in {"tool_executed", "denied", "clarify", "approval_requested", "failed"}),
        None,
    )
    final_message = final_message_event.summary if final_message_event else "(no terminal event)"

    return AgentTraceOut(
        request=AgentRequestOut.model_validate(request),
        packet=ContextPacketOut(
            request_id=request.id,
            user={"email": user_email, "role": role},
            query=request.query,
            retrieved=[
                ContextHit(
                    id=uuid.UUID(int=0),
                    kind="document",
                    source_kind=h.get("source", ":").split(":")[0],
                    source_name=h.get("source", ":").split(":", 1)[-1],
                    title=h.get("title", ""),
                    snippet="",
                    score=float(h.get("score", 0.0)),
                    project=h.get("project"),
                    owner_email=None,
                    updated_at=request.created_at,
                    stale=bool(h.get("stale")),
                    redacted=False,
                )
                for h in (packet_payload.get("top_hits") or [])
            ],
            graph=[
                GraphNeighborSchema(type="", label=str(item), edge="")
                for item in (packet_payload.get("graph") or [])
            ],
            permitted_sources=packet_payload.get("permitted_sources") or [],
            denied_sources=packet_payload.get("denied_sources") or [],
            signals=packet_payload.get("signals") or {},
            confidence=float((packet_payload.get("signals") or {}).get("top_score", 0.0)),
        ),
        plan=AgentPlanOut.model_validate(plan) if plan else None,
        actions=[
            AgentActionOut(
                id=a.id,
                tool=a.tool,
                args=a.args,
                risk=a.risk.value,
                status=a.status.value,
                result=a.result,
                reason=a.reason,
                created_at=a.created_at,
            )
            for a in actions
        ],
        audit=[AuditEventOut.model_validate(e) for e in audits],
        final_status=final_status,
        final_message=final_message,
    )
