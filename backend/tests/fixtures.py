"""Test helpers to seed a small org with a controlled, deterministic dataset."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.embedder import embed_text
from app.models.context import ContextEdge, ContextNode, EdgeType, NodeType
from app.models.organization import Organization
from app.models.source import Document, Message, Source, SourceKind
from app.models.user import User, UserRole
from app.models.workflow import Workflow, WorkflowRun, WorkflowStatus


async def seed_minimal(session: AsyncSession, org_id: uuid.UUID) -> dict:
    """Seed a small set of sources + docs + msgs + workflows used by multiple tests."""
    now = datetime.now(timezone.utc)

    slack = Source(
        org_id=org_id,
        kind=SourceKind.SLACK,
        name="Test Slack",
        tags=["internal"],
        required_role="intern",
        last_synced_at=now,
    )
    notion = Source(
        org_id=org_id,
        kind=SourceKind.NOTION,
        name="Test Notion",
        tags=["internal"],
        required_role="engineer",
        last_synced_at=now,
    )
    drive = Source(
        org_id=org_id,
        kind=SourceKind.DRIVE,
        name="Test Drive",
        tags=["internal"],
        required_role="engineer",
        last_synced_at=now,
    )
    gmail = Source(
        org_id=org_id,
        kind=SourceKind.GMAIL,
        name="Test Mail",
        tags=["internal", "external"],
        required_role="engineer",
        last_synced_at=now,
    )
    sharepoint = Source(
        org_id=org_id,
        kind=SourceKind.SHAREPOINT,
        name="Test Finance Vault",
        tags=["finance", "restricted"],
        required_role="manager",
        last_synced_at=now,
    )
    for s in (slack, notion, drive, gmail, sharepoint):
        session.add(s)
    await session.flush()

    checklist_body = (
        "Grove pilot launch checklist.\n"
        "- [x] Deploy to staging\n"
        "- [x] Run integration tests\n"
        "- [ ] Compliance review (SOC2 controls) - UNRESOLVED\n"
        "- [x] Customer kickoff scheduled\n"
        "Owner: jordan.kim@northwind.dev. Project: grove."
    )
    notion_doc = Document(
        source_id=notion.id,
        external_id="notion-launch-checklist",
        title="Grove pilot - launch checklist",
        body=checklist_body,
        owner_email="jordan.kim@northwind.dev",
        project="grove",
        embedding=embed_text("grove pilot launch checklist " + checklist_body),
        updated_at=now - timedelta(days=1),
    )
    drive_doc = Document(
        source_id=drive.id,
        external_id="drive-arch",
        title="Grove pilot - architecture overview",
        body="Grove pilot architecture and SOC2 logging gates. Owner Jordan Kim.",
        owner_email="sam.rivera@northwind.dev",
        project="grove",
        embedding=embed_text("grove architecture soc2 owner Jordan"),
        updated_at=now - timedelta(days=5),
    )
    stale_doc = Document(
        source_id=drive.id,
        external_id="drive-harbor-old",
        title="Harbor migration playbook (legacy)",
        body="Old harbor migration playbook. Reference only.",
        owner_email="alex.lee@northwind.dev",
        project="harbor",
        embedding=embed_text("harbor migration playbook legacy"),
        updated_at=now - timedelta(days=200),
    )
    finance_doc = Document(
        source_id=sharepoint.id,
        external_id="sp-q4",
        title="Q4 revenue memo",
        body="Q4 revenue summary. Pricing internals.",
        owner_email="alex.lee@northwind.dev",
        project=None,
        embedding=embed_text("q4 revenue pricing finance"),
        updated_at=now - timedelta(days=14),
    )

    for d in (notion_doc, drive_doc, stale_doc, finance_doc):
        session.add(d)

    slack_msg = Message(
        source_id=slack.id,
        external_id="slack-grove-1",
        channel="#project-grove",
        author_email="jordan.kim@northwind.dev",
        body="Compliance review still open for grove pilot. SOC2 controls.",
        project="grove",
        embedding=embed_text("compliance review grove pilot soc2 jordan"),
        posted_at=now - timedelta(days=2),
    )
    session.add(slack_msg)
    await session.flush()

    wf = Workflow(
        org_id=org_id,
        name="Pilot Launch Compliance",
        description="Standard launch pipeline.",
        stages=["scoping", "build", "compliance_review", "customer_kickoff", "live"],
    )
    session.add(wf)
    await session.flush()

    grove_run = WorkflowRun(
        workflow_id=wf.id,
        project="grove",
        current_stage="compliance_review",
        status=WorkflowStatus.BLOCKED,
        extra={"owner_email": "jordan.kim@northwind.dev"},
    )
    session.add(grove_run)
    await session.flush()

    # Minimal context graph for owner resolution
    jordan = ContextNode(
        org_id=org_id, type=NodeType.PERSON, label="jordan.kim@northwind.dev"
    )
    grove = ContextNode(org_id=org_id, type=NodeType.PROJECT, label="grove")
    session.add(jordan)
    session.add(grove)
    await session.flush()
    session.add(ContextEdge(src_id=jordan.id, dst_id=grove.id, type=EdgeType.OWNS))
    await session.commit()

    return {
        "sources": {
            "slack": slack,
            "notion": notion,
            "drive": drive,
            "gmail": gmail,
            "sharepoint": sharepoint,
        },
        "docs": {
            "checklist": notion_doc,
            "arch": drive_doc,
            "stale": stale_doc,
            "finance": finance_doc,
        },
        "messages": {"slack_grove": slack_msg},
        "workflow_run": grove_run,
    }


async def get_or_create_org(session: AsyncSession) -> Organization:
    o = Organization(name="Test", slug=f"test-{uuid.uuid4().hex[:6]}")
    session.add(o)
    await session.commit()
    return o


async def make_user(
    session: AsyncSession, org_id: uuid.UUID, role: UserRole, email: str | None = None
) -> User:
    u = User(
        org_id=org_id,
        email=email or f"{role.value}-{uuid.uuid4().hex[:6]}@test.dev",
        name=f"{role.value.title()} User",
        role=role,
    )
    session.add(u)
    await session.commit()
    return u
