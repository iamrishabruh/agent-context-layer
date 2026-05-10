from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..context_graph.roles import role_can_read
from ..db import get_session
from ..ingestion.pipeline import ingest_all_sources
from ..models.source import Source
from ..models.user import User
from ..schemas.source import SourceOut
from ..security import current_user

router = APIRouter()


@router.get("", response_model=list[SourceOut])
async def list_sources(
    user: User = Depends(current_user), session: AsyncSession = Depends(get_session)
) -> list[SourceOut]:
    rows = (
        await session.execute(select(Source).where(Source.org_id == user.org_id))
    ).scalars().all()
    return [
        SourceOut.model_validate(
            {
                "id": s.id,
                "kind": s.kind.value,
                "name": s.name,
                "tags": s.tags,
                "required_role": s.required_role,
                "last_synced_at": s.last_synced_at,
            }
        )
        for s in rows
    ]


@router.post("/sync")
async def resync_sources(
    user: User = Depends(current_user), session: AsyncSession = Depends(get_session)
) -> dict:
    """Re-run the ingestion pipeline against fixtures. Idempotent."""
    settings = get_settings()
    counts = await ingest_all_sources(session, settings.fixtures_path)
    return {"synced": counts}


@router.get("/permissions")
async def list_permitted_sources(
    user: User = Depends(current_user), session: AsyncSession = Depends(get_session)
) -> dict:
    rows = (
        await session.execute(select(Source).where(Source.org_id == user.org_id))
    ).scalars().all()
    permitted = []
    denied = []
    for s in rows:
        slot = {
            "kind": s.kind.value,
            "name": s.name,
            "tags": s.tags,
            "required_role": s.required_role,
        }
        if role_can_read(user.role.value, s.required_role):
            permitted.append(slot)
        else:
            denied.append(slot)
    return {"role": user.role.value, "permitted": permitted, "denied": denied}
