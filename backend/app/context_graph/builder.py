"""Programmatic graph builder.

Functions here expose the same upsert logic the seed uses, so future ingestion
runs (or POST /sources/sync) can rebuild graph state without re-running seed.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.context import ContextEdge, ContextNode, EdgeType, NodeType
from ..models.source import Document, Message
from ..models.user import User


async def upsert_node(
    session: AsyncSession, *, org_id, type_: NodeType, label: str, ref_id=None, extra=None
) -> ContextNode:
    existing = (
        await session.execute(
            select(ContextNode).where(
                ContextNode.org_id == org_id,
                ContextNode.type == type_,
                ContextNode.label == label,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        existing = ContextNode(
            org_id=org_id, type=type_, label=label, ref_id=ref_id, extra=extra or {}
        )
        session.add(existing)
        await session.flush()
    return existing


async def upsert_edge(
    session: AsyncSession, *, src_id, dst_id, type_: EdgeType
) -> ContextEdge | None:
    existing = (
        await session.execute(
            select(ContextEdge).where(
                ContextEdge.src_id == src_id,
                ContextEdge.dst_id == dst_id,
                ContextEdge.type == type_,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing
    edge = ContextEdge(src_id=src_id, dst_id=dst_id, type=type_)
    session.add(edge)
    return edge


async def rebuild_graph(session: AsyncSession, org_id) -> int:
    """Rebuild graph nodes/edges from current Documents/Messages/Users. Returns node count."""
    users = (await session.execute(select(User).where(User.org_id == org_id))).scalars().all()
    node_by_email: dict[str, ContextNode] = {}
    for u in users:
        node_by_email[u.email] = await upsert_node(
            session, org_id=org_id, type_=NodeType.PERSON, label=u.email, ref_id=u.id
        )

    docs = (await session.execute(select(Document))).scalars().all()
    for d in docs:
        node = await upsert_node(
            session, org_id=org_id, type_=NodeType.DOCUMENT, label=d.title, ref_id=d.id
        )
        if d.project:
            proj = await upsert_node(
                session, org_id=org_id, type_=NodeType.PROJECT, label=d.project
            )
            await upsert_edge(session, src_id=node.id, dst_id=proj.id, type_=EdgeType.BELONGS_TO)
        if d.owner_email and d.owner_email in node_by_email:
            await upsert_edge(
                session,
                src_id=node_by_email[d.owner_email].id,
                dst_id=node.id,
                type_=EdgeType.OWNS,
            )

    msgs = (await session.execute(select(Message))).scalars().all()
    for m in msgs:
        label = (m.body[:60] + "...") if len(m.body) > 60 else m.body
        node = await upsert_node(
            session, org_id=org_id, type_=NodeType.MESSAGE, label=label, ref_id=m.id
        )
        if m.project:
            proj = await upsert_node(
                session, org_id=org_id, type_=NodeType.PROJECT, label=m.project
            )
            await upsert_edge(session, src_id=node.id, dst_id=proj.id, type_=EdgeType.MENTIONS)
        if m.author_email and m.author_email in node_by_email:
            await upsert_edge(
                session,
                src_id=node_by_email[m.author_email].id,
                dst_id=node.id,
                type_=EdgeType.OWNS,
            )

    await session.flush()
    return (
        await session.execute(select(ContextNode).where(ContextNode.org_id == org_id))
    ).scalars().__sizeof__()
