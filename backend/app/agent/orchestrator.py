"""Orchestrator: the heart of the request lifecycle.

Sequence:
    1. Persist AgentRequest, emit REQUEST_RECEIVED.
    2. Build ContextPacket, emit CONTEXT_BUILT.
    3. Pre-check for restricted-source intent (e.g. intern asking finance).
    4. Ask provider for a plan, emit PLAN_GENERATED.
    5. If intent=clarify, persist clarify and emit CLARIFY.
    6. Otherwise classify risk, emit RISK_CLASSIFIED.
    7. Run policy with full context (tool, args, risk, signals, source_tags).
    8. Branch on decision: deny / require_approval / clarify / allow -> execute tool.
    9. Every branch writes structured AuditEvents and updates request status.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..audit.logger import audit_log
from ..context_graph.packet import ContextPacket, build_context_packet
from ..logging import get_logger, trace_id_var
from ..models.agent import (
    ActionStatus,
    AgentAction,
    AgentPlan,
    AgentRequest,
    AgentRequestStatus,
    RiskLevel,
)
from ..models.approval import ApprovalRequest, ApprovalStatus
from ..models.audit import AuditKind
from ..models.source import Source
from ..models.user import User
from ..policy.engine import Decision, PolicyEngine, get_policy_engine
from ..policy.risk import classify_risk
from ..tools.registry import get_tool
from .provider import ModelProvider, ProviderPlan, get_provider

log = get_logger("app.agent.orchestrator")

# Mapping query keywords -> source tags. Used to detect when a user is asking
# about a source they don't have permission to read; gives the audit trail a
# clean DENIED event instead of silently dropping the source.
SOURCE_INTENT_KEYWORDS: dict[str, list[str]] = {
    "finance": ["finance", "revenue", "pricing", "budget", "q4 revenue", "arr"],
}


@dataclass
class OrchestratorResult:
    request: AgentRequest
    packet: ContextPacket
    plan: AgentPlan | None
    actions: list[AgentAction]
    final_status: AgentRequestStatus
    final_message: str


class Orchestrator:
    def __init__(
        self,
        provider: ModelProvider | None = None,
        policy: PolicyEngine | None = None,
    ):
        self.provider = provider or get_provider()
        self.policy = policy or get_policy_engine()

    async def run(self, session: AsyncSession, user: User, query: str) -> OrchestratorResult:
        trace_id = trace_id_var.get() or uuid.uuid4().hex

        # 1. Persist the request
        request = AgentRequest(
            org_id=user.org_id,
            user_id=user.id,
            query=query,
            status=AgentRequestStatus.PENDING,
            trace_id=trace_id,
        )
        session.add(request)
        await session.flush()
        await audit_log(
            session,
            org_id=user.org_id,
            user_id=user.id,
            request_id=request.id,
            trace_id=trace_id,
            kind=AuditKind.REQUEST_RECEIVED,
            actor=f"user:{user.email}",
            summary=f"Received query from {user.role.value}",
            payload={"query": query},
        )

        # 2. Build context packet
        packet = await build_context_packet(session, user, query)
        await audit_log(
            session,
            org_id=user.org_id,
            user_id=user.id,
            request_id=request.id,
            trace_id=trace_id,
            kind=AuditKind.CONTEXT_BUILT,
            actor="context_packet_builder",
            summary=f"Retrieved {len(packet.retrieved)} hits, confidence={packet.confidence:.2f}",
            payload={
                "permitted_sources": packet.permitted_sources,
                "denied_sources": packet.denied_sources,
                "signals": packet.signals,
                "top_hits": [
                    {
                        "title": h.title,
                        "score": h.score,
                        "stale": h.stale,
                        "project": h.project,
                        "source": f"{h.source_kind}:{h.source_name}",
                    }
                    for h in packet.retrieved[:5]
                ],
            },
        )

        # 3. Restricted-source intent check
        denied_match = await self._detect_restricted_intent(session, user, query)
        if denied_match is not None:
            return await self._finalize_denied(
                session, user, request, packet, trace_id, denied_match
            )

        # 4. Generate plan
        provider_plan = self.provider.generate_plan(packet)
        plan = AgentPlan(
            request_id=request.id,
            provider=self.provider.name,
            model=self.provider.model,
            rationale=provider_plan.rationale,
            summary=provider_plan.summary,
            raw_output=provider_plan.raw_output or {},
            confidence=provider_plan.confidence,
        )
        session.add(plan)
        await session.flush()
        await audit_log(
            session,
            org_id=user.org_id,
            user_id=user.id,
            request_id=request.id,
            trace_id=trace_id,
            kind=AuditKind.PLAN_GENERATED,
            actor=f"provider:{self.provider.name}",
            summary=provider_plan.summary,
            payload={
                "intent": provider_plan.intent,
                "tool": provider_plan.tool,
                "args": provider_plan.args,
                "rationale": provider_plan.rationale,
                "confidence": provider_plan.confidence,
                "clarifying_question": provider_plan.clarifying_question,
            },
        )

        # 5. Clarify branch
        if provider_plan.intent == "clarify" or provider_plan.tool is None:
            return await self._finalize_clarify(
                session, user, request, packet, plan, trace_id, provider_plan
            )

        # 6. Risk classification
        risk = classify_risk(provider_plan.tool, provider_plan.args, packet.signals)
        await audit_log(
            session,
            org_id=user.org_id,
            user_id=user.id,
            request_id=request.id,
            trace_id=trace_id,
            kind=AuditKind.RISK_CLASSIFIED,
            actor="policy.risk",
            summary=f"risk={risk.value}",
            payload={"tool": provider_plan.tool, "args": provider_plan.args, "risk": risk.value},
        )

        # 7. Policy decision
        action = AgentAction(
            plan_id=plan.id,
            request_id=request.id,
            tool=provider_plan.tool,
            args=provider_plan.args,
            risk=risk,
            status=ActionStatus.PROPOSED,
        )
        session.add(action)
        await session.flush()

        ctx = {
            "role": user.role.value,
            "tool": provider_plan.tool,
            "action": provider_plan.args.get("action"),
            "risk": risk.value,
            "signals": packet.signals,
            "source_tags": _aggregate_source_tags(packet),
        }
        decision = self.policy.evaluate(ctx)
        await audit_log(
            session,
            org_id=user.org_id,
            user_id=user.id,
            request_id=request.id,
            trace_id=trace_id,
            kind=AuditKind.POLICY_DECISION,
            actor="policy.engine",
            summary=f"{decision.decision.value}{(' / ' + (decision.rule_id or 'default'))}",
            payload={
                "decision": decision.decision.value,
                "rule_id": decision.rule_id,
                "reason": decision.reason,
                "matched": decision.matched or [],
                "ctx": ctx,
            },
        )

        # 8. Branch
        if decision.decision == Decision.DENY:
            action.status = ActionStatus.DENIED
            action.reason = decision.reason or "Denied by policy."
            request.status = AgentRequestStatus.DENIED
            await audit_log(
                session,
                org_id=user.org_id,
                user_id=user.id,
                request_id=request.id,
                trace_id=trace_id,
                kind=AuditKind.DENIED,
                actor="orchestrator",
                summary=action.reason,
                payload={"rule_id": decision.rule_id},
            )
            await session.commit()
            return OrchestratorResult(
                request=request,
                packet=packet,
                plan=plan,
                actions=[action],
                final_status=AgentRequestStatus.DENIED,
                final_message=action.reason,
            )

        if decision.decision == Decision.CLARIFY:
            action.status = ActionStatus.REJECTED
            action.reason = decision.reason or "Policy requested clarification."
            request.status = AgentRequestStatus.CLARIFY
            await audit_log(
                session,
                org_id=user.org_id,
                user_id=user.id,
                request_id=request.id,
                trace_id=trace_id,
                kind=AuditKind.CLARIFY,
                actor="orchestrator",
                summary=action.reason,
                payload={"rule_id": decision.rule_id},
            )
            await session.commit()
            return OrchestratorResult(
                request=request,
                packet=packet,
                plan=plan,
                actions=[action],
                final_status=AgentRequestStatus.CLARIFY,
                final_message=action.reason,
            )

        if decision.decision == Decision.REQUIRE_APPROVAL:
            approver_role = decision.approver_role or "manager"
            session.add(
                ApprovalRequest(
                    org_id=user.org_id,
                    action_id=action.id,
                    requested_by=user.id,
                    approver_role=approver_role,
                    rule_id=decision.rule_id or "unknown",
                    reason=decision.reason,
                    status=ApprovalStatus.PENDING,
                )
            )
            request.status = AgentRequestStatus.NEEDS_APPROVAL
            await audit_log(
                session,
                org_id=user.org_id,
                user_id=user.id,
                request_id=request.id,
                trace_id=trace_id,
                kind=AuditKind.APPROVAL_REQUESTED,
                actor="orchestrator",
                summary=f"Approval required by {approver_role}",
                payload={
                    "rule_id": decision.rule_id,
                    "approver_role": approver_role,
                    "reason": decision.reason,
                    "tool": provider_plan.tool,
                    "args": provider_plan.args,
                    "risk": risk.value,
                },
            )
            await session.commit()
            return OrchestratorResult(
                request=request,
                packet=packet,
                plan=plan,
                actions=[action],
                final_status=AgentRequestStatus.NEEDS_APPROVAL,
                final_message=f"Action requires {approver_role} approval: {decision.reason or ''}",
            )

        # 9. Allow -> execute
        return await self._execute_action(
            session, user, request, plan, packet, action, trace_id
        )

    async def _execute_action(
        self,
        session: AsyncSession,
        user: User,
        request: AgentRequest,
        plan: AgentPlan,
        packet: ContextPacket,
        action: AgentAction,
        trace_id: str,
    ) -> OrchestratorResult:
        tool = get_tool(action.tool)
        try:
            result = await tool.execute(session=session, user=user, args=action.args)
            action.status = ActionStatus.EXECUTED
            action.result = result
            request.status = AgentRequestStatus.EXECUTED
            await audit_log(
                session,
                org_id=user.org_id,
                user_id=user.id,
                request_id=request.id,
                trace_id=trace_id,
                kind=AuditKind.TOOL_EXECUTED,
                actor=f"tool:{action.tool}",
                summary=str(result.get("summary") or "tool executed"),
                payload={"args": action.args, "result": result},
            )
            await session.commit()
            return OrchestratorResult(
                request=request,
                packet=packet,
                plan=plan,
                actions=[action],
                final_status=AgentRequestStatus.EXECUTED,
                final_message=str(result.get("summary") or "Action completed."),
            )
        except Exception as e:
            action.status = ActionStatus.FAILED
            action.reason = f"{type(e).__name__}: {e}"
            request.status = AgentRequestStatus.FAILED
            await audit_log(
                session,
                org_id=user.org_id,
                user_id=user.id,
                request_id=request.id,
                trace_id=trace_id,
                kind=AuditKind.FAILED,
                actor="orchestrator",
                summary=action.reason,
                payload={"tool": action.tool, "args": action.args},
            )
            await session.commit()
            log.exception("tool_failed")
            return OrchestratorResult(
                request=request,
                packet=packet,
                plan=plan,
                actions=[action],
                final_status=AgentRequestStatus.FAILED,
                final_message=action.reason,
            )

    async def _finalize_denied(
        self,
        session: AsyncSession,
        user: User,
        request: AgentRequest,
        packet: ContextPacket,
        trace_id: str,
        denial: dict[str, Any],
    ) -> OrchestratorResult:
        request.status = AgentRequestStatus.DENIED
        await audit_log(
            session,
            org_id=user.org_id,
            user_id=user.id,
            request_id=request.id,
            trace_id=trace_id,
            kind=AuditKind.DENIED,
            actor="orchestrator.precheck",
            summary=denial["reason"],
            payload=denial,
        )
        await session.commit()
        return OrchestratorResult(
            request=request,
            packet=packet,
            plan=None,
            actions=[],
            final_status=AgentRequestStatus.DENIED,
            final_message=denial["reason"],
        )

    async def _finalize_clarify(
        self,
        session: AsyncSession,
        user: User,
        request: AgentRequest,
        packet: ContextPacket,
        plan: AgentPlan,
        trace_id: str,
        provider_plan: ProviderPlan,
    ) -> OrchestratorResult:
        question = (
            provider_plan.clarifying_question or "Could you provide more specifics?"
        )
        request.status = AgentRequestStatus.CLARIFY
        await audit_log(
            session,
            org_id=user.org_id,
            user_id=user.id,
            request_id=request.id,
            trace_id=trace_id,
            kind=AuditKind.CLARIFY,
            actor="provider",
            summary="Clarification requested by agent.",
            payload={"question": question, "confidence": packet.confidence},
        )
        await session.commit()
        return OrchestratorResult(
            request=request,
            packet=packet,
            plan=plan,
            actions=[],
            final_status=AgentRequestStatus.CLARIFY,
            final_message=question,
        )

    async def _detect_restricted_intent(
        self, session: AsyncSession, user: User, query: str
    ) -> dict[str, Any] | None:
        sources = (
            await session.execute(select(Source).where(Source.org_id == user.org_id))
        ).scalars().all()
        q = query.lower()
        for s in sources:
            for tag in s.tags or []:
                keywords = SOURCE_INTENT_KEYWORDS.get(tag)
                if not keywords:
                    continue
                if any(re.search(rf"\b{re.escape(k)}\b", q) for k in keywords):
                    ctx = {"role": user.role.value, "source_tags": [tag]}
                    decision = self.policy.evaluate(ctx)
                    if decision.decision == Decision.DENY:
                        return {
                            "rule_id": decision.rule_id,
                            "reason": decision.reason
                            or f"Access to {tag} sources is denied for role {user.role.value}.",
                            "source": f"{s.kind.value}:{s.name}",
                            "tag": tag,
                        }
        return None


def _aggregate_source_tags(packet: ContextPacket) -> list[str]:
    """Collect unique tags from the source kinds present in retrieved hits."""
    tags: set[str] = set()
    for h in packet.retrieved:
        if h.stale:
            tags.add("stale")
    return sorted(tags)
