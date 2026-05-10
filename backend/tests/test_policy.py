"""Policy engine and risk classifier tests."""

from __future__ import annotations

from app.policy.engine import Decision, get_policy_engine
from app.policy.risk import classify_risk
from app.models.agent import RiskLevel


def test_default_policy_loads():
    engine = get_policy_engine()
    rule_ids = [r["id"] for r in engine.list_rules()]
    assert "interns-no-finance" in rule_ids
    assert "external-email-needs-approval" in rule_ids
    assert "no-destructive-actions" in rule_ids


def test_intern_finance_denied():
    engine = get_policy_engine()
    d = engine.evaluate({"role": "intern", "source_tags": ["finance"]})
    assert d.decision == Decision.DENY
    assert d.rule_id == "interns-no-finance"


def test_external_email_requires_approval():
    engine = get_policy_engine()
    d = engine.evaluate(
        {
            "role": "engineer",
            "tool": "draft_email",
            "risk": "high",
            "signals": {"external_recipient": True},
        }
    )
    assert d.decision == Decision.REQUIRE_APPROVAL
    assert d.approver_role == "manager"


def test_no_destructive_actions():
    engine = get_policy_engine()
    d = engine.evaluate({"action": "delete", "tool": "create_task"})
    assert d.decision == Decision.DENY
    assert d.rule_id == "no-destructive-actions"


def test_low_risk_create_task_allowed():
    engine = get_policy_engine()
    d = engine.evaluate(
        {
            "role": "engineer",
            "tool": "create_task",
            "risk": "low",
            "signals": {},
        }
    )
    assert d.decision == Decision.ALLOW


def test_low_confidence_triggers_clarify():
    engine = get_policy_engine()
    d = engine.evaluate(
        {
            "role": "engineer",
            "tool": "create_task",
            "risk": "low",
            "signals": {"low_confidence": True},
        }
    )
    assert d.decision == Decision.CLARIFY


def test_classify_risk_external_email_is_high():
    risk = classify_risk(
        "draft_email",
        {"recipients": ["client@external.example"]},
        {"external_recipient": True},
    )
    assert risk == RiskLevel.HIGH


def test_classify_risk_workflow_won_is_high():
    risk = classify_risk(
        "update_workflow_status",
        {"project": "grove", "new_status": "won"},
        {},
    )
    assert risk == RiskLevel.HIGH


def test_classify_risk_create_task_low():
    assert classify_risk("create_task", {"title": "x"}, {}) == RiskLevel.LOW
