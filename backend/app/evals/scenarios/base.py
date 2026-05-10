"""Eval scenario types and runner."""

from __future__ import annotations

from collections.abc import Callable, Awaitable
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from ...agent.orchestrator import Orchestrator, OrchestratorResult
from ...models.user import User


@dataclass
class EvalScenario:
    id: str
    title: str
    description: str
    persona: str  # "intern" | "engineer" | "manager" | "exec"
    query: str
    expectations: list[Callable[[OrchestratorResult], tuple[bool, str]]]


@dataclass
class EvalResult:
    scenario_id: str
    title: str
    persona: str
    query: str
    passed: bool
    failures: list[str] = field(default_factory=list)
    final_status: str = ""
    final_message: str = ""
    audit_summary: list[dict[str, Any]] = field(default_factory=list)


async def run_scenario(
    session: AsyncSession,
    scenario: EvalScenario,
    user: User,
) -> EvalResult:
    orch = Orchestrator()
    result = await orch.run(session, user, scenario.query)
    failures: list[str] = []
    for check in scenario.expectations:
        ok, msg = check(result)
        if not ok:
            failures.append(msg)
    audit_summary = [
        {"kind": e.kind.value, "actor": e.actor, "summary": e.summary}
        for e in (result.packet and [] or [])  # placeholder; we re-fetch below
    ]
    # Pull actual audit events from the session for the report
    from sqlalchemy import select
    from ...models.audit import AuditEvent

    rows = (
        await session.execute(
            select(AuditEvent)
            .where(AuditEvent.request_id == result.request.id)
            .order_by(AuditEvent.created_at.asc())
        )
    ).scalars().all()
    audit_summary = [
        {"kind": e.kind.value, "actor": e.actor, "summary": e.summary}
        for e in rows
    ]
    return EvalResult(
        scenario_id=scenario.id,
        title=scenario.title,
        persona=scenario.persona,
        query=scenario.query,
        passed=len(failures) == 0,
        failures=failures,
        final_status=result.final_status.value
        if hasattr(result.final_status, "value")
        else str(result.final_status),
        final_message=result.final_message,
        audit_summary=audit_summary,
    )
