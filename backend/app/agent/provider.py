"""ModelProvider ABC + provider selection.

Providers translate a ContextPacket into a structured plan. The orchestrator
owns risk classification, policy evaluation, and tool execution; the provider
is intentionally narrow.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from ..config import get_settings
from ..context_graph.packet import ContextPacket


@dataclass
class ProviderPlan:
    intent: str  # "action" | "clarify" | "refuse"
    tool: str | None
    args: dict[str, Any]
    summary: str
    rationale: str
    confidence: float
    clarifying_question: str | None = None
    raw_output: dict[str, Any] = field(default_factory=dict)


class ModelProvider(ABC):
    name: str = "abstract"
    model: str = "n/a"

    @abstractmethod
    def generate_plan(self, packet: ContextPacket) -> ProviderPlan:
        """Translate a context packet into a structured plan."""


_provider_singleton: ModelProvider | None = None


def get_provider() -> ModelProvider:
    global _provider_singleton
    if _provider_singleton is not None:
        return _provider_singleton

    settings = get_settings()
    name = (settings.model_provider or "mock").lower()
    if name == "anthropic" and settings.anthropic_api_key:
        from .anthropic import AnthropicClaudeProvider

        _provider_singleton = AnthropicClaudeProvider(
            api_key=settings.anthropic_api_key, model=settings.anthropic_model
        )
    else:
        from .mock import MockModelProvider

        _provider_singleton = MockModelProvider()
    return _provider_singleton


def set_provider(provider: ModelProvider) -> None:
    """Test hook."""
    global _provider_singleton
    _provider_singleton = provider
