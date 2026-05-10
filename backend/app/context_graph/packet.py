"""ContextPacketBuilder.

The agent never gets unscoped database access. It receives a `ContextPacket`:
    - retrieved hits already filtered by user permissions
    - stale-warning flags on individual hits
    - graph neighborhood for the strongest project signal
    - aggregated `signals` dict that the policy engine consumes

Every retrieval decision (permit/deny/redact) is recorded in the packet so the
audit log can reconstruct exactly what the model saw.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..ingestion.embedder import cosine_similarity, embed_text
from ..models.context import ContextEdge, ContextNode, EdgeType, NodeType
from ..models.source import Document, Message, Source
from ..models.user import User
from .roles import role_can_read

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
INTERNAL_DOMAINS_DEFAULT = {"northwind.dev"}


@dataclass
class RetrievedHit:
    id: str
    kind: str  # "document" | "message"
    source_kind: str
    source_name: str
    title: str
    snippet: str
    score: float
    project: str | None
    owner_email: str | None
    updated_at: datetime
    stale: bool
    redacted: bool = False


@dataclass
class GraphNeighbor:
    type: str
    label: str
    edge: str


@dataclass
class ContextPacket:
    user: dict[str, Any]
    query: str
    retrieved: list[RetrievedHit] = field(default_factory=list)
    graph: list[GraphNeighbor] = field(default_factory=list)
    permitted_sources: list[str] = field(default_factory=list)
    denied_sources: list[str] = field(default_factory=list)
    signals: dict[str, Any] = field(default_factory=dict)
    confidence: float = 0.0


def _snippet(text: str, max_len: int = 220) -> str:
    s = (text or "").strip().replace("\n", " ")
    return s if len(s) <= max_len else s[:max_len].rsplit(" ", 1)[0] + "..."


def _is_external_email(query: str, internal_domains: set[str]) -> bool:
    for match in EMAIL_RE.findall(query):
        domain = match.split("@")[1].lower()
        if domain not in internal_domains:
            return True
    return False


async def build_context_packet(
    session: AsyncSession,
    user: User,
    query: str,
    top_k: int | None = None,
) -> ContextPacket:
    settings = get_settings()
    k = top_k or settings.retrieval_top_k

    # 1. Resolve which sources are readable by this user.
    sources = (await session.execute(select(Source).where(Source.org_id == user.org_id))).scalars().all()
    permitted_ids: set = set()
    permitted_names: list[str] = []
    denied_names: list[str] = []
    for s in sources:
        if role_can_read(user.role.value, s.required_role):
            permitted_ids.add(s.id)
            permitted_names.append(f"{s.kind.value}:{s.name}")
        else:
            denied_names.append(f"{s.kind.value}:{s.name}")

    # 2. Embed the query and score every doc + message in permitted sources.
    qvec = embed_text(query)
    docs = (await session.execute(select(Document))).scalars().all()
    msgs = (await session.execute(select(Message))).scalars().all()

    source_by_id = {s.id: s for s in sources}
    now = datetime.now(timezone.utc)
    stale_after = timedelta(days=settings.stale_doc_days)

    raw_hits: list[RetrievedHit] = []
    for d in docs:
        if d.source_id not in permitted_ids:
            continue
        score = cosine_similarity(qvec, d.embedding)
        s = source_by_id[d.source_id]
        # ensure timezone-aware comparison even if SQLite returns naive datetimes
        updated = d.updated_at if d.updated_at.tzinfo else d.updated_at.replace(tzinfo=timezone.utc)
        raw_hits.append(
            RetrievedHit(
                id=str(d.id),
                kind="document",
                source_kind=s.kind.value,
                source_name=s.name,
                title=d.title,
                snippet=_snippet(d.body),
                score=float(score),
                project=d.project,
                owner_email=d.owner_email,
                updated_at=updated,
                stale=(now - updated) > stale_after,
            )
        )
    for m in msgs:
        if m.source_id not in permitted_ids:
            continue
        score = cosine_similarity(qvec, m.embedding)
        s = source_by_id[m.source_id]
        posted = m.posted_at if m.posted_at.tzinfo else m.posted_at.replace(tzinfo=timezone.utc)
        raw_hits.append(
            RetrievedHit(
                id=str(m.id),
                kind="message",
                source_kind=s.kind.value,
                source_name=s.name,
                title=m.channel or "(no channel)",
                snippet=_snippet(m.body),
                score=float(score),
                project=m.project,
                owner_email=m.author_email,
                updated_at=posted,
                stale=(now - posted) > stale_after,
            )
        )

    raw_hits.sort(key=lambda h: h.score, reverse=True)
    top_hits = raw_hits[:k]

    confidence = top_hits[0].score if top_hits else 0.0

    # 3. Graph neighborhood: pick a project that the top hits agree on.
    projects: dict[str, int] = {}
    for h in top_hits:
        if h.project:
            projects[h.project] = projects.get(h.project, 0) + 1
    graph_neighbors: list[GraphNeighbor] = []
    if projects:
        top_project = max(projects.items(), key=lambda kv: kv[1])[0]
        proj_node = (
            await session.execute(
                select(ContextNode).where(
                    ContextNode.org_id == user.org_id,
                    ContextNode.type == NodeType.PROJECT,
                    ContextNode.label == top_project,
                )
            )
        ).scalar_one_or_none()
        if proj_node is not None:
            inbound = (
                (
                    await session.execute(
                        select(ContextEdge, ContextNode)
                        .join(ContextNode, ContextEdge.src_id == ContextNode.id)
                        .where(ContextEdge.dst_id == proj_node.id)
                    )
                )
                .all()
            )
            for edge, src in inbound:
                graph_neighbors.append(
                    GraphNeighbor(type=src.type.value, label=src.label, edge=edge.type.value)
                )

    # 4. Signals fed to the policy engine + risk classifier.
    has_stale = any(h.stale for h in top_hits)
    low_confidence = confidence < settings.low_confidence_score
    external = _is_external_email(query, INTERNAL_DOMAINS_DEFAULT)
    signals = {
        "stale_present": has_stale,
        "low_confidence": low_confidence,
        "external_recipient": external,
        "top_score": confidence,
        "n_retrieved": len(top_hits),
    }

    return ContextPacket(
        user={
            "id": str(user.id),
            "email": user.email,
            "name": user.name,
            "role": user.role.value,
        },
        query=query,
        retrieved=top_hits,
        graph=graph_neighbors,
        permitted_sources=permitted_names,
        denied_sources=denied_names,
        signals=signals,
        confidence=confidence,
    )
