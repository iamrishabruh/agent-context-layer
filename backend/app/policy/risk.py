"""Risk classifier.

Risk is a function of: the tool being called, the args (scope of effect), and
the context signals (e.g., external recipient, stale source). The classifier
is intentionally rule-based and explicit so the audit log can reproduce the
decision; ML-based risk scoring is future work.
"""

from __future__ import annotations

from typing import Any

from ..models.agent import RiskLevel

# Default risk floor for each tool. Args + signals can escalate but never lower.
TOOL_RISK_FLOOR = {
    "create_task": RiskLevel.LOW,
    "post_internal_message": RiskLevel.LOW,
    "generate_summary": RiskLevel.LOW,
    "draft_email": RiskLevel.MEDIUM,
    "update_workflow_status": RiskLevel.MEDIUM,
}


def _max(a: RiskLevel, b: RiskLevel) -> RiskLevel:
    order = [RiskLevel.LOW, RiskLevel.MEDIUM, RiskLevel.HIGH]
    return order[max(order.index(a), order.index(b))]


def classify_risk(tool: str, args: dict[str, Any], signals: dict[str, Any]) -> RiskLevel:
    risk = TOOL_RISK_FLOOR.get(tool, RiskLevel.MEDIUM)

    if tool == "draft_email":
        if signals.get("external_recipient"):
            risk = _max(risk, RiskLevel.HIGH)
        recipients = args.get("recipients") or []
        if any("@" in r and not r.endswith("@northwind.dev") for r in recipients):
            risk = _max(risk, RiskLevel.HIGH)

    if tool == "update_workflow_status":
        new_status = (args.get("new_status") or "").lower()
        if new_status in {"won", "lost", "archived"}:
            risk = _max(risk, RiskLevel.HIGH)
        if signals.get("stale_present"):
            risk = _max(risk, RiskLevel.MEDIUM)

    if tool == "create_task" and signals.get("stale_present"):
        risk = _max(risk, RiskLevel.MEDIUM)

    return risk
