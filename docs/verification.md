# Reproduction and engineering review

Verified November 26, 2026 on macOS arm64 with Python 3.12.12. The starting source was `93a1722f83e3f93b983adc7b3250184661926fe8`; the setup corrections below were applied before verification.

## What ran

```sh
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest -q
python -m app.evals.runner
```

**25 backend tests passed. All six deterministic evaluation scenarios passed.** The [generated report](../evals/results.md) includes each persona, final status, and audit trace.

The tests exercise role filtering, stale-context signals, policy decisions, approval authorization, task creation, and orchestration. The evaluator runs fixture-backed requests against SQLite with the mock provider. No production source, model API, or PostgreSQL deployment was exercised.

## Setup issues corrected

The editable installation originally failed because Hatchling does not allow a project README outside the backend project directory. The package metadata now uses an inline description; the full documentation stays at the repository root. The SQLAlchemy dependency now requests its `asyncio` extra so `greenlet` is installed on this platform. The local environment activation command in the README is also corrected.

## Design decisions to inspect

1. [Context packet construction](../backend/app/context_graph/packet.py) separates permitted sources from denied sources before assembling retrieved snippets. It also records stale-context and confidence signals.
2. [The orchestrator](../backend/app/agent/orchestrator.py) is a single-pass request lifecycle: persist the request, build context, obtain a plan, evaluate policy, and choose execution, approval, clarification, or denial.
3. [Policy rules](../policies/default_policy.yaml) keep approval and denial behavior outside the model prompt.
4. [Approval handling](../backend/app/approval/service.py) checks the approver role before executing the proposed action.
5. [Audit events](../backend/app/audit/logger.py) make the path inspectable through a shared request/trace identity.

## Trade-offs and limits

The deterministic provider and fixture connectors make behavior reproducible, but do not measure live-model reliability. The role hierarchy and demo persona login are teaching mechanisms, not enterprise identity management. The six scenarios are regression checks, not comprehensive authorization or prompt-injection testing. A production system would need independent review of tenant boundaries, connector authorization, approval replay/races, retention, and failure recovery.

No throughput, latency service-level objective, security certification, or employer production result is inferred from these tests.
