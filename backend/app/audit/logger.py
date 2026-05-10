"""Audit logger.

Emits both:
    1. A structured log line with request/trace IDs (so external log infra can pick it up).
    2. An AuditEvent row for the in-app timeline view.

The AuditEvent rows are append-only.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from ..logging import get_logger
from ..models.audit import AuditEvent, AuditKind

log = get_logger("app.audit")


async def audit_log(
    session: AsyncSession,
    *,
    org_id: uuid.UUID,
    user_id: uuid.UUID | None,
    request_id: uuid.UUID | None,
    trace_id: str,
    kind: AuditKind,
    actor: str,
    summary: str,
    payload: dict[str, Any] | None = None,
) -> AuditEvent:
    event = AuditEvent(
        org_id=org_id,
        user_id=user_id,
        request_id=request_id,
        trace_id=trace_id,
        kind=kind,
        actor=actor,
        summary=summary[:400],
        payload=payload or {},
    )
    session.add(event)
    await session.flush()
    log.info(
        f"audit:{kind.value}",
        extra={
            "ctx_kind": kind.value,
            "ctx_actor": actor,
            "ctx_request_id": str(request_id) if request_id else None,
            "ctx_trace_id": trace_id,
            "ctx_summary": summary,
        },
    )
    return event
