from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..models.audit import AuditEvent
from ..models.user import User
from ..schemas.audit import AuditEventOut
from ..security import current_user

router = APIRouter()


@router.get("", response_model=list[AuditEventOut])
async def list_audit(
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    limit: int = 100,
) -> list[AuditEventOut]:
    rows = (
        await session.execute(
            select(AuditEvent)
            .where(AuditEvent.org_id == user.org_id)
            .order_by(AuditEvent.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return [AuditEventOut.model_validate(r) for r in rows]


@router.get("/by-request/{request_id}", response_model=list[AuditEventOut])
async def by_request(
    request_id: uuid.UUID,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> list[AuditEventOut]:
    rows = (
        await session.execute(
            select(AuditEvent)
            .where(AuditEvent.request_id == request_id)
            .order_by(AuditEvent.created_at.asc())
        )
    ).scalars().all()
    return [AuditEventOut.model_validate(r) for r in rows]
