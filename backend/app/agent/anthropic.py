"""Anthropic Claude provider (opt-in via ANTHROPIC_API_KEY).

Uses the official `anthropic` SDK. The provider asks Claude to produce a
strict JSON object describing the next action; if parsing fails it falls back
to the deterministic mock so the demo never crashes.
"""

from __future__ import annotations

import json
from typing import Any

from ..context_graph.packet import ContextPacket
from .mock import MockModelProvider
from .provider import ModelProvider, ProviderPlan

_SYSTEM = (
    "You are the planning component of agent-context-layer. "
    "Given a scoped context packet, return a STRICT JSON object describing the next "
    "action. Do NOT execute anything yourself. Keys: intent (action|clarify|refuse), "
    "tool (one of: create_task, draft_email, update_workflow_status, post_internal_message, "
    "generate_summary, or null), args (object), summary (string), rationale (string), "
    "confidence (float 0..1), clarifying_question (string or null). "
    "If retrieval confidence is low or the query is ambiguous, return intent=clarify."
)


class AnthropicClaudeProvider(ModelProvider):
    name = "anthropic"

    def __init__(self, api_key: str, model: str = "claude-sonnet-4-5"):
        try:
            import anthropic  # type: ignore

            self._client = anthropic.Anthropic(api_key=api_key)
        except Exception:  # pragma: no cover
            self._client = None
        self.model = model
        self._fallback = MockModelProvider()

    def generate_plan(self, packet: ContextPacket) -> ProviderPlan:
        if self._client is None:
            return self._fallback.generate_plan(packet)
        try:
            user_payload = self._serialize_packet(packet)
            resp = self._client.messages.create(
                model=self.model,
                max_tokens=1024,
                system=_SYSTEM,
                messages=[
                    {
                        "role": "user",
                        "content": json.dumps(user_payload, default=str),
                    }
                ],
            )
            text = "".join(
                block.text for block in resp.content if getattr(block, "type", "") == "text"
            )
            data = self._parse_json(text)
            return ProviderPlan(
                intent=data.get("intent", "action"),
                tool=data.get("tool"),
                args=data.get("args") or {},
                summary=data.get("summary", ""),
                rationale=data.get("rationale", ""),
                confidence=float(data.get("confidence", packet.confidence)),
                clarifying_question=data.get("clarifying_question"),
                raw_output=data,
            )
        except Exception as e:  # pragma: no cover - defensive fallback
            fallback = self._fallback.generate_plan(packet)
            fallback.raw_output = {"fallback_reason": str(e), "fallback_from": "anthropic"}
            return fallback

    @staticmethod
    def _serialize_packet(packet: ContextPacket) -> dict[str, Any]:
        return {
            "user": packet.user,
            "query": packet.query,
            "retrieved": [
                {
                    "title": h.title,
                    "snippet": h.snippet,
                    "source": f"{h.source_kind}:{h.source_name}",
                    "score": h.score,
                    "stale": h.stale,
                    "project": h.project,
                    "owner_email": h.owner_email,
                }
                for h in packet.retrieved
            ],
            "graph": [{"type": g.type, "label": g.label, "edge": g.edge} for g in packet.graph],
            "permitted_sources": packet.permitted_sources,
            "denied_sources": packet.denied_sources,
            "signals": packet.signals,
            "confidence": packet.confidence,
        }

    @staticmethod
    def _parse_json(text: str) -> dict[str, Any]:
        # Strip code fences if present.
        t = text.strip()
        if t.startswith("```"):
            t = t.strip("`")
            if t.lower().startswith("json"):
                t = t[4:]
        start = t.find("{")
        end = t.rfind("}")
        if start == -1 or end == -1:
            raise ValueError("No JSON object in model output")
        return json.loads(t[start : end + 1])
