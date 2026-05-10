from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..context_graph.packet import build_context_packet
from ..db import get_session
from ..models.user import User
from ..schemas.context import (
    ContextHit,
    ContextPacketOut,
    ContextSearchQuery,
)
from ..schemas.context import GraphNeighbor as GraphNeighborSchema
from ..security import current_user

router = APIRouter()


@router.post("/search", response_model=ContextPacketOut)
async def search_context(
    body: ContextSearchQuery,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> ContextPacketOut:
    packet = await build_context_packet(session, user, body.query, top_k=body.top_k)
    return ContextPacketOut(
        user=packet.user,
        query=packet.query,
        retrieved=[
            ContextHit(
                id=h.id,
                kind=h.kind,
                source_kind=h.source_kind,
                source_name=h.source_name,
                title=h.title,
                snippet=h.snippet,
                score=h.score,
                project=h.project,
                owner_email=h.owner_email,
                updated_at=h.updated_at,
                stale=h.stale,
                redacted=h.redacted,
            )
            for h in packet.retrieved
        ],
        graph=[GraphNeighborSchema(type=g.type, label=g.label, edge=g.edge) for g in packet.graph],
        permitted_sources=packet.permitted_sources,
        denied_sources=packet.denied_sources,
        signals=packet.signals,
        confidence=packet.confidence,
    )
