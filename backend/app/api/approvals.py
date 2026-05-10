from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ..approval.service import decide_approval, list_pending_approvals
from ..db import get_session
from ..models.user import User
from ..schemas.approval import ApprovalDecide, ApprovalOut
from ..security import current_user

router = APIRouter()


@router.get("", response_model=list[ApprovalOut])
async def get_pending_approvals(
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> list[ApprovalOut]:
    rows = await list_pending_approvals(session, user)
    return [ApprovalOut(**r) for r in rows]


@router.post("/{approval_id}")
async def decide(
    approval_id: uuid.UUID,
    body: ApprovalDecide,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    try:
        return await decide_approval(
            session,
            user=user,
            approval_id=approval_id,
            approve=body.approve,
            note=body.note,
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
