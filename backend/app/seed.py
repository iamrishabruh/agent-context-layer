"""Idempotent seed: loads fixtures into the DB and computes embeddings.

Run with `python -m app.seed` from the backend directory after the database is up.
Safe to run repeatedly: existing rows (matched by external_id or unique fields)
are updated rather than duplicated.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select

from .config import get_settings
from .db import SessionLocal, init_db
from .ingestion.embedder import embed_text
from .logging import get_logger, setup_logging
from .models.context import ContextEdge, ContextNode, EdgeType, NodeType
from .models.organization import Organization
from .models.policy import Policy
from .models.source import Document, Message, Source, SourceKind
from .models.user import User, UserRole
from .models.workflow import Workflow, WorkflowRun, WorkflowStatus
from .policy.engine import load_policy_file

log = get_logger("app.seed")


def _fixtures_root() -> Path:
    """Resolve the fixtures directory robustly across local + container layouts."""
    here = Path(__file__).resolve()
    candidates = [
        Path(get_settings().fixtures_dir).resolve(),
        here.parents[2] / "fixtures",  # backend/app -> repo
        Path("/app/fixtures"),
    ]
    for c in candidates:
        if c.exists():
            return c
    raise FileNotFoundError(f"Could not locate fixtures dir; tried: {candidates}")


def _policy_path() -> Path:
    settings = get_settings()
    p = Path(settings.policy_file)
    if p.exists():
        return p.resolve()
    here = Path(__file__).resolve()
    candidates = [
        here.parents[2] / "policies" / "default_policy.yaml",
        Path("/app/policies/default_policy.yaml"),
    ]
    for c in candidates:
        if c.exists():
            return c
    raise FileNotFoundError("Could not locate policy file")


SOURCE_KIND_MAP = {
    "slack": SourceKind.SLACK,
    "gmail": SourceKind.GMAIL,
    "drive": SourceKind.DRIVE,
    "clickup": SourceKind.CLICKUP,
    "notion": SourceKind.NOTION,
    "sharepoint": SourceKind.SHAREPOINT,
}


async def seed() -> None:
    setup_logging(get_settings().log_level)
    await init_db()
    fx = _fixtures_root()
    log.info("seed_start", extra={"ctx_fixtures": str(fx)})

    async with SessionLocal() as session:
        # ---- Organization
        org_data = json.loads((fx / "org.json").read_text(encoding="utf-8"))
        org = (
            await session.execute(select(Organization).where(Organization.slug == org_data["slug"]))
        ).scalar_one_or_none()
        if org is None:
            org = Organization(name=org_data["name"], slug=org_data["slug"])
            session.add(org)
            await session.flush()

        # ---- Users
        users_data = json.loads((fx / "users.json").read_text(encoding="utf-8"))
        users_by_email: dict[str, User] = {}
        for u in users_data:
            existing = (
                await session.execute(select(User).where(User.email == u["email"]))
            ).scalar_one_or_none()
            if existing is None:
                existing = User(
                    org_id=org.id,
                    email=u["email"],
                    name=u["name"],
                    role=UserRole(u["role"]),
                )
                session.add(existing)
            else:
                existing.role = UserRole(u["role"])
                existing.name = u["name"]
            users_by_email[u["email"]] = existing
        await session.flush()

        # ---- Sources + Documents/Messages
        now = datetime.now(timezone.utc)
        for kind in SOURCE_KIND_MAP.keys():
            src_dir = fx / kind
            if not src_dir.exists():
                continue
            src_meta = json.loads((src_dir / "source.json").read_text(encoding="utf-8"))
            src = (
                await session.execute(
                    select(Source).where(
                        Source.org_id == org.id,
                        Source.kind == SOURCE_KIND_MAP[kind],
                        Source.name == src_meta["name"],
                    )
                )
            ).scalar_one_or_none()
            if src is None:
                src = Source(
                    org_id=org.id,
                    kind=SOURCE_KIND_MAP[kind],
                    name=src_meta["name"],
                    tags=src_meta.get("tags", []),
                    required_role=src_meta.get("required_role", "engineer"),
                    last_synced_at=now,
                )
                session.add(src)
                await session.flush()
            else:
                src.tags = src_meta.get("tags", src.tags)
                src.required_role = src_meta.get("required_role", src.required_role)
                src.last_synced_at = now

            items = json.loads((src_dir / "items.json").read_text(encoding="utf-8"))
            for item in items:
                if kind == "slack":
                    posted = now - timedelta(days=item.get("posted_days_ago", 0))
                    msg = (
                        await session.execute(
                            select(Message).where(
                                Message.source_id == src.id,
                                Message.external_id == item["external_id"],
                            )
                        )
                    ).scalar_one_or_none()
                    body = item["body"]
                    embedding = embed_text(body)
                    if msg is None:
                        msg = Message(
                            source_id=src.id,
                            external_id=item["external_id"],
                            channel=item.get("channel"),
                            author_email=item.get("author_email"),
                            body=body,
                            project=item.get("project"),
                            extra=item.get("extra", {}),
                            embedding=embedding,
                            posted_at=posted,
                        )
                        session.add(msg)
                    else:
                        msg.body = body
                        msg.project = item.get("project")
                        msg.embedding = embedding
                        msg.posted_at = posted
                else:
                    updated = now - timedelta(
                        days=item.get("updated_days_ago", item.get("posted_days_ago", 0))
                    )
                    title = item.get("title") or item["body"][:80]
                    body = item["body"]
                    embedding = embed_text(f"{title}\n{body}")
                    doc = (
                        await session.execute(
                            select(Document).where(
                                Document.source_id == src.id,
                                Document.external_id == item["external_id"],
                            )
                        )
                    ).scalar_one_or_none()
                    if doc is None:
                        doc = Document(
                            source_id=src.id,
                            external_id=item["external_id"],
                            title=title,
                            body=body,
                            owner_email=item.get("author_email"),
                            project=item.get("project"),
                            extra=item.get("extra", {}),
                            embedding=embedding,
                            updated_at=updated,
                        )
                        session.add(doc)
                    else:
                        doc.title = title
                        doc.body = body
                        doc.project = item.get("project")
                        doc.embedding = embedding
                        doc.updated_at = updated
                        doc.extra = item.get("extra", {})

        await session.flush()

        # ---- Workflows
        wf_data = json.loads((fx / "workflows.json").read_text(encoding="utf-8"))
        for wf in wf_data:
            existing_wf = (
                await session.execute(
                    select(Workflow).where(Workflow.org_id == org.id, Workflow.name == wf["name"])
                )
            ).scalar_one_or_none()
            if existing_wf is None:
                existing_wf = Workflow(
                    org_id=org.id,
                    name=wf["name"],
                    description=wf.get("description"),
                    stages=wf.get("stages", []),
                )
                session.add(existing_wf)
                await session.flush()
            for run in wf.get("runs", []):
                existing_run = (
                    await session.execute(
                        select(WorkflowRun).where(
                            WorkflowRun.workflow_id == existing_wf.id,
                            WorkflowRun.project == run["project"],
                        )
                    )
                ).scalar_one_or_none()
                if existing_run is None:
                    existing_run = WorkflowRun(
                        workflow_id=existing_wf.id,
                        project=run["project"],
                        current_stage=run.get("current_stage"),
                        status=WorkflowStatus(run.get("status", "active")),
                        extra=run.get("extra", {}),
                    )
                    session.add(existing_run)
                else:
                    existing_run.current_stage = run.get("current_stage")
                    existing_run.status = WorkflowStatus(run.get("status", "active"))
                    existing_run.extra = run.get("extra", {})

        # ---- Policies (mirror YAML rules into DB)
        rules = load_policy_file(_policy_path())
        for rule in rules:
            existing = (
                await session.execute(select(Policy).where(Policy.rule_id == rule["id"]))
            ).scalar_one_or_none()
            if existing is None:
                session.add(
                    Policy(
                        org_id=org.id,
                        rule_id=rule["id"],
                        description=rule.get("description"),
                        when=rule.get("when", {}),
                        then=rule.get("then", {}),
                        enabled=rule.get("enabled", True),
                    )
                )
            else:
                existing.description = rule.get("description")
                existing.when = rule.get("when", {})
                existing.then = rule.get("then", {})
                existing.enabled = rule.get("enabled", True)

        await session.flush()

        # ---- Context graph (people, projects, sources, ownership)
        await _build_context_graph(session, org.id)

        await session.commit()

    log.info("seed_done")


async def _build_context_graph(session, org_id) -> None:
    """Populate the context graph from the seeded entities. Idempotent."""

    async def upsert_node(type_: NodeType, label: str, ref_id=None, extra=None) -> ContextNode:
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

    async def upsert_edge(src_id, dst_id, type_: EdgeType) -> None:
        existing = (
            await session.execute(
                select(ContextEdge).where(
                    ContextEdge.src_id == src_id,
                    ContextEdge.dst_id == dst_id,
                    ContextEdge.type == type_,
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            session.add(ContextEdge(src_id=src_id, dst_id=dst_id, type=type_))

    users = (await session.execute(select(User).where(User.org_id == org_id))).scalars().all()
    user_nodes: dict[str, ContextNode] = {}
    for u in users:
        user_nodes[u.email] = await upsert_node(NodeType.PERSON, u.email, ref_id=u.id)

    project_grove = await upsert_node(NodeType.PROJECT, "grove")
    project_harbor = await upsert_node(NodeType.PROJECT, "harbor")
    project_nodes = {"grove": project_grove, "harbor": project_harbor}

    if "jordan.kim@northwind.dev" in user_nodes:
        await upsert_edge(user_nodes["jordan.kim@northwind.dev"].id, project_grove.id, EdgeType.OWNS)
    if "alex.lee@northwind.dev" in user_nodes:
        await upsert_edge(user_nodes["alex.lee@northwind.dev"].id, project_harbor.id, EdgeType.OWNS)

    docs = (await session.execute(select(Document))).scalars().all()
    for d in docs:
        n = await upsert_node(NodeType.DOCUMENT, d.title, ref_id=d.id)
        if d.project and d.project in project_nodes:
            await upsert_edge(n.id, project_nodes[d.project].id, EdgeType.BELONGS_TO)
        if d.owner_email and d.owner_email in user_nodes:
            await upsert_edge(user_nodes[d.owner_email].id, n.id, EdgeType.OWNS)

    msgs = (await session.execute(select(Message))).scalars().all()
    for m in msgs:
        label = (m.body[:60] + "...") if len(m.body) > 60 else m.body
        n = await upsert_node(NodeType.MESSAGE, label, ref_id=m.id)
        if m.project and m.project in project_nodes:
            await upsert_edge(n.id, project_nodes[m.project].id, EdgeType.MENTIONS)
        if m.author_email and m.author_email in user_nodes:
            await upsert_edge(user_nodes[m.author_email].id, n.id, EdgeType.OWNS)


def main() -> None:
    asyncio.run(seed())


if __name__ == "__main__":
    main()
