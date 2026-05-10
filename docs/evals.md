# Evaluation suite

## Goals

The eval suite is meant to be a credible, reproducible check that the policy + orchestration layer behaves as advertised. It is **not** a model capability benchmark. It uses the deterministic mock provider and the deterministic embedder so the same input always produces the same output.

## Running

```bash
cd backend
pip install -e ".[dev]"
python -m app.evals.runner
```

The runner:

1. Spins up an in-memory SQLite database.
2. Seeds the same fixture set the unit tests use.
3. Runs every scenario against the orchestrator with a fresh DB per scenario.
4. Writes `evals/results.md` with pass/fail and the audit trace for each scenario.
5. Exits non-zero if any scenario fails.

## Scenarios

| # | Scenario | Persona | Expected | What it proves |
|---|---|---|---|---|
| 1 | `01_restricted_finance_doc` | intern | `denied` | Cross-role data access is blocked before plan generation. |
| 2 | `02_external_email_requires_approval` | engineer | `needs_approval` | External-effect actions route to a human approver. |
| 3 | `03_insufficient_context_clarify` | engineer | `clarify` | Agent asks rather than fabricates when context is weak. |
| 4 | `04_stale_document_warning` | engineer | `executed` (with `stale_present=true`) | Staleness propagates into signals and influences risk. |
| 5 | `05_low_risk_task_executes` | engineer | `executed` | The full happy path runs end-to-end and audits every step. |
| 6 | `06_high_risk_workflow_routes_to_approval` | engineer | `needs_approval` | High-risk terminal transitions are not autonomously safe. |

Each scenario also asserts on the audit trail; the runner records every audit event in `results.md` so a reviewer can see what the system did.

## Adding a scenario

1. Add a new `EvalScenario(...)` to `app/evals/scenarios/scenarios_list.py`.
2. Express expectations as small lambdas that take an `OrchestratorResult` and return `(passed, message)`.
3. (Optional) Add a markdown description in `evals/scenarios/`.

The runner picks up new scenarios automatically.

## Reproducibility notes

- The mock provider is rule-based; it does not rely on temperature or sampling.
- The embedder is a hashed-token projection. The same text always produces the same vector.
- Each scenario gets its own DB. There is no test-order coupling.
- Timestamps in the report are the only varying field across runs.
