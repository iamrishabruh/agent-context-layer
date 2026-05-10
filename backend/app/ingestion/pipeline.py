"""Ingestion pipeline.

The seed script imports fixtures directly. This module is the equivalent flow
that runs through the connector ABC, useful for tests and for /sources/sync.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..connectors import all_connectors
from ..connectors.base import Connector
from ..models.organization import Organization
from ..models.source import Document, Message, Source, SourceKind
from .embedder import embed_text


async def ingest_all_sources(session: AsyncSession, fixtures_root: Path) -> dict[str, int]:
    """Walk every connector and upsert items. Returns a per-kind count."""
    org = (await session.execute(select(Organization))).scalars().first()
    if org is None:
        raise RuntimeError("No organization found; run seed first")
    counts: dict[str, int] = {}
    for connector in all_connectors(fixtures_root):
        counts[connector.kind] = await _ingest_one(session, connector, org_id=org.id)
    await session.commit()
    return counts


async def _ingest_one(session: AsyncSession, connector: Connector, org_id) -> int:
    meta = connector.get_source_metadata()
    src = (
        await session.execute(
            select(Source).where(
                Source.org_id == org_id,
                Source.kind == SourceKind(meta.kind),
                Source.name == meta.name,
            )
        )
    ).scalar_one_or_none()
    if src is None:
        src = Source(
            org_id=org_id,
            kind=SourceKind(meta.kind),
            name=meta.name,
            tags=meta.tags,
            required_role=meta.required_role,
            last_synced_at=datetime.now(timezone.utc),
        )
        session.add(src)
        await session.flush()
    else:
        src.tags = meta.tags
        src.required_role = meta.required_role
        src.last_synced_at = datetime.now(timezone.utc)

    n = 0
    for raw in connector.fetch_items():
        item = connector.normalize_item(raw)
        embedding = embed_text(f"{item.title}\n{item.body}")
        if connector.item_kind == "message":
            existing = (
                await session.execute(
                    select(Message).where(
                        Message.source_id == src.id,
                        Message.external_id == item.external_id,
                    )
                )
            ).scalar_one_or_none()
            if existing is None:
                session.add(
                    Message(
                        source_id=src.id,
                        external_id=item.external_id,
                        channel=item.channel,
                        author_email=item.author_email,
                        body=item.body,
                        project=item.project,
                        extra=item.extra,
                        embedding=embedding,
                        posted_at=item.timestamp,
                    )
                )
            else:
                existing.body = item.body
                existing.project = item.project
                existing.embedding = embedding
                existing.posted_at = item.timestamp
        else:
            existing = (
                await session.execute(
                    select(Document).where(
                        Document.source_id == src.id,
                        Document.external_id == item.external_id,
                    )
                )
            ).scalar_one_or_none()
            if existing is None:
                session.add(
                    Document(
                        source_id=src.id,
                        external_id=item.external_id,
                        title=item.title,
                        body=item.body,
                        owner_email=item.author_email,
                        project=item.project,
                        extra=item.extra,
                        embedding=embedding,
                        updated_at=item.timestamp,
                    )
                )
            else:
                existing.title = item.title
                existing.body = item.body
                existing.embedding = embedding
                existing.updated_at = item.timestamp
                existing.extra = item.extra
        n += 1
    return n
