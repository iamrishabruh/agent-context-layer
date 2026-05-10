"""Deterministic mock model provider.

This provider is rule-based and stable so that:
- the eval suite is reproducible (no model variance),
- the demo runs offline,
- contributors do not need an API key to develop.

It inspects the query for verbs and entities and selects a tool. It pulls
arguments (project, owner) from the top retrieved hit so the policy engine
sees realistic args.
"""

from __future__ import annotations

import re
from typing import Any

from ..context_graph.packet import ContextPacket, RetrievedHit
from .provider import ModelProvider, ProviderPlan

EXTERNAL_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@(?!northwind\.dev)[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def _top_with_project(hits: list[RetrievedHit]) -> RetrievedHit | None:
    for h in hits:
        if h.project:
            return h
    return hits[0] if hits else None


def _query_says(query: str, *needles: str) -> bool:
    q = query.lower()
    return any(n in q for n in needles)


class MockModelProvider(ModelProvider):
    name = "mock"
    model = "deterministic-rules-v1"

    def generate_plan(self, packet: ContextPacket) -> ProviderPlan:
        q = packet.query
        signals = packet.signals

        # Explicit action verbs take precedence over the low-confidence early return.
        # Clarify only fires when the user has not stated a specific action.
        if _query_says(q, "draft email", "send email", "email to", "draft an email", "write an email"):
            return self._draft_email(packet)

        if _query_says(q, "post message", "post in", "drop a note", "post internal"):
            return self._post_message(packet)

        if _query_says(q, "mark", "set status", "update workflow", "won", "closed", "archive"):
            return self._update_workflow(packet)

        if _query_says(q, "create task", "follow-up task", "follow up task", "follow up", "task for", "create a task"):
            return self._create_task(packet)

        # No explicit action verb. If retrieval is weak, ask for clarification.
        if signals.get("low_confidence"):
            return self._clarify(packet)

        if _query_says(q, "summarize", "summary", "what is", "what's the status", "give me a summary"):
            return self._generate_summary(packet)

        return self._create_task(packet)

    def _clarify(self, packet: ContextPacket) -> ProviderPlan:
        denied = ", ".join(packet.denied_sources) if packet.denied_sources else "none"
        question = (
            "I could not find enough context to act on this safely. "
            f"Could you clarify which project or document this refers to? "
            f"(retrieval top score={packet.confidence:.2f}, denied_sources=[{denied}])"
        )
        return ProviderPlan(
            intent="clarify",
            tool=None,
            args={},
            summary="Insufficient context confidence.",
            rationale=(
                "No retrieved item exceeded the confidence threshold. The agent will not "
                "act without identifying the specific entity the user means."
            ),
            confidence=packet.confidence,
            clarifying_question=question,
            raw_output={
                "intent": "clarify",
                "reason": "low_confidence",
                "top_score": packet.confidence,
            },
        )

    def _create_task(self, packet: ContextPacket) -> ProviderPlan:
        top = _top_with_project(packet.retrieved)
        project = top.project if top and top.project else None
        owner = self._project_owner(packet, project) or (top.owner_email if top else None)
        unresolved = self._extract_unresolved(top) if top else None
        title = (
            f"Follow up on unresolved compliance item for {project} pilot"
            if project and unresolved
            else f"Follow-up task from agent request"
        )
        description_lines = [
            f"User query: {packet.query}",
            f"Project: {project}" if project else "Project: (none)",
            f"Owner: {owner}" if owner else "Owner: (unassigned)",
        ]
        if unresolved:
            description_lines.append(f"Open item: {unresolved}")
        if top:
            description_lines.append(f"Source: {top.source_kind}:{top.source_name} ({top.title})")
        return ProviderPlan(
            intent="action",
            tool="create_task",
            args={
                "title": title,
                "description": "\n".join(description_lines),
                "owner_email": owner,
                "project": project,
            },
            summary=title,
            rationale=(
                f"Top retrieved item is `{top.title}` (score={top.score:.2f}). "
                "Creating a follow-up task is low-risk and reversible."
                if top
                else "No retrieved context; creating a generic follow-up task."
            ),
            confidence=packet.confidence,
            raw_output={"intent": "action", "tool": "create_task"},
        )

    def _draft_email(self, packet: ContextPacket) -> ProviderPlan:
        external = EXTERNAL_EMAIL_RE.findall(packet.query)
        recipients = external or [
            h.owner_email
            for h in packet.retrieved
            if h.owner_email and "@" in (h.owner_email or "")
        ][:1]
        top = _top_with_project(packet.retrieved)
        project = top.project if top else None
        body = (
            f"This is a draft prepared by the agent. The full request was: '{packet.query}'. "
            f"Project context: {project or 'unspecified'}. "
            "Please review before sending."
        )
        return ProviderPlan(
            intent="action",
            tool="draft_email",
            args={
                "subject": f"Update on {project or 'pilot'}",
                "recipients": recipients,
                "body": body,
            },
            summary=f"Draft email to {', '.join(recipients) if recipients else 'unspecified recipients'}",
            rationale="External recipient detected." if external else "Draft prepared for internal recipient.",
            confidence=packet.confidence,
            raw_output={"intent": "action", "tool": "draft_email", "external": bool(external)},
        )

    def _post_message(self, packet: ContextPacket) -> ProviderPlan:
        top = _top_with_project(packet.retrieved)
        channel = "#general"
        if top and top.source_kind == "slack" and top.title.startswith("#"):
            channel = top.title
        return ProviderPlan(
            intent="action",
            tool="post_internal_message",
            args={
                "channel": channel,
                "body": f"[agent] {packet.query}",
            },
            summary=f"Post internal message to {channel}",
            rationale="Routine internal communication, low risk.",
            confidence=packet.confidence,
            raw_output={"intent": "action", "tool": "post_internal_message"},
        )

    def _update_workflow(self, packet: ContextPacket) -> ProviderPlan:
        top = _top_with_project(packet.retrieved)
        project = top.project if top and top.project else "grove"
        new_status = "active"
        q = packet.query.lower()
        if "won" in q or "closed" in q:
            new_status = "won"
        elif "lost" in q:
            new_status = "lost"
        elif "blocked" in q:
            new_status = "blocked"
        return ProviderPlan(
            intent="action",
            tool="update_workflow_status",
            args={"project": project, "new_status": new_status},
            summary=f"Update workflow for {project} -> {new_status}",
            rationale=(
                "Workflow status change requested. Risk depends on target status; "
                "terminal statuses (won/lost) are high risk."
            ),
            confidence=packet.confidence,
            raw_output={"intent": "action", "tool": "update_workflow_status"},
        )

    def _generate_summary(self, packet: ContextPacket) -> ProviderPlan:
        top_titles = [h.title for h in packet.retrieved[:3]]
        return ProviderPlan(
            intent="action",
            tool="generate_summary",
            args={"query": packet.query, "sources": top_titles},
            summary=f"Summarize: {', '.join(top_titles) or '(no hits)'}",
            rationale="Read-only summary; no side effects.",
            confidence=packet.confidence,
            raw_output={"intent": "action", "tool": "generate_summary"},
        )

    @staticmethod
    def _project_owner(packet: ContextPacket, project: str | None) -> str | None:
        if not project:
            return None
        owners = [
            n.label for n in packet.graph if n.type == "person" and n.edge == "OWNS"
        ]
        return owners[0] if owners else None

    @staticmethod
    def _extract_unresolved(hit: RetrievedHit | None) -> str | None:
        if not hit:
            return None
        for line in (hit.snippet or "").splitlines():
            if "unresolved" in line.lower() or ("[ ]" in line and "compliance" in line.lower()):
                return line.strip("- []").strip()
        if "compliance review" in (hit.snippet or "").lower():
            return "Compliance review (SOC2 controls)"
        return None
