"""YAML policy engine.

Rules are loaded once at boot. Each rule has a `when` predicate (a small dict
of named conditions) and a `then` decision. Evaluation walks the rules in
declaration order and stops on the first matching deny / require_approval /
clarify. `allow` matches do not short-circuit so a more specific stricter rule
later in the list can still apply.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

import yaml

from ..config import get_settings


class Decision(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    REQUIRE_APPROVAL = "require_approval"
    CLARIFY = "clarify"


@dataclass
class PolicyDecision:
    decision: Decision
    reason: str | None = None
    rule_id: str | None = None
    approver_role: str | None = None
    matched: list[str] | None = None


def load_policy_file(path: Path | str) -> list[dict[str, Any]]:
    p = Path(path)
    raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"Policy file {p} must be a YAML list of rules")
    rules: list[dict[str, Any]] = []
    for r in raw:
        if not isinstance(r, dict) or "id" not in r or "when" not in r or "then" not in r:
            raise ValueError(f"Invalid policy rule: {r}")
        rules.append(r)
    return rules


def _matches(rule_when: dict[str, Any], ctx: dict[str, Any]) -> bool:
    """Predicate check. All keys present in `rule_when` must match `ctx`."""
    for key, expected in rule_when.items():
        if key == "role":
            if (ctx.get("role") or "").lower() != str(expected).lower():
                return False
        elif key == "source_tag":
            tags = ctx.get("source_tags") or []
            if str(expected) not in tags:
                return False
        elif key == "tool":
            if expected != "*" and ctx.get("tool") != expected:
                return False
        elif key == "action":
            if expected != "*" and ctx.get("action") != expected:
                return False
        elif key == "risk":
            if ctx.get("risk") != expected:
                return False
        elif key == "signal":
            signals = ctx.get("signals") or {}
            if not signals.get(str(expected)):
                return False
        else:
            # Unknown keys default to mismatch so typos do not silently pass.
            return False
    return True


class PolicyEngine:
    """Evaluates a list of policy rules against a request context."""

    def __init__(self, rules: list[dict[str, Any]]):
        self.rules = rules

    def evaluate(self, ctx: dict[str, Any]) -> PolicyDecision:
        matched: list[str] = []
        decision: PolicyDecision | None = None
        for rule in self.rules:
            if not rule.get("enabled", True):
                continue
            if not _matches(rule.get("when", {}), ctx):
                continue
            matched.append(rule["id"])
            then = rule.get("then", {})
            d = Decision(then.get("decision", "allow"))
            current = PolicyDecision(
                decision=d,
                reason=then.get("reason"),
                rule_id=rule["id"],
                approver_role=then.get("approver_role"),
                matched=list(matched),
            )
            if d in (Decision.DENY, Decision.REQUIRE_APPROVAL, Decision.CLARIFY):
                return current
            decision = current
        if decision is None:
            return PolicyDecision(
                decision=Decision.ALLOW,
                rule_id=None,
                reason="No rule matched; default allow.",
                matched=matched,
            )
        return decision

    def list_rules(self) -> list[dict[str, Any]]:
        return list(self.rules)


_engine: PolicyEngine | None = None


def get_policy_engine() -> PolicyEngine:
    global _engine
    if _engine is None:
        settings = get_settings()
        path = settings.policy_path
        if not path.exists():
            here = Path(__file__).resolve()
            for candidate in (
                here.parents[3] / "policies" / "default_policy.yaml",
                Path("/app/policies/default_policy.yaml"),
            ):
                if candidate.exists():
                    path = candidate
                    break
        rules = load_policy_file(path)
        _engine = PolicyEngine(rules)
    return _engine


def set_policy_engine(engine: PolicyEngine) -> None:
    """Test hook: install a custom engine instance."""
    global _engine
    _engine = engine
