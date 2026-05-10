# Policy engine

## File location

Default: `policies/default_policy.yaml`. Override with the `POLICY_FILE` environment variable.

## Predicate grammar

A rule has three top-level keys:

```yaml
- id: <unique identifier>
  description: <human-readable explanation>
  when: <predicate>
  then: <decision>
  enabled: <bool, default true>
```

### `when` predicates (all are AND'd together)

| Key | Match against | Wildcard |
|---|---|---|
| `role` | The calling user's role | exact |
| `source_tag` | Any tag in `ctx.source_tags` (list) | exact |
| `tool` | The proposed tool name | `"*"` matches all |
| `action` | A semantic action verb (e.g. `"delete"`) | `"*"` matches all |
| `risk` | `low` / `medium` / `high` | exact |
| `signal` | A signal name; matches when `ctx.signals[signal]` is truthy | exact |

Unknown keys cause the rule to *not* match (fail closed) so a typo cannot silently grant access.

### `then` decisions

```yaml
then:
  decision: allow | deny | require_approval | clarify
  reason: <optional human-readable string>
  approver_role: <required when decision == require_approval>
```

## Evaluation order

1. Walk rules in declaration order.
2. The first matching rule with `decision in {deny, require_approval, clarify}` wins immediately.
3. Matching `allow` rules accumulate; the most recently matched `allow` is returned at the end.
4. If no rule matches, return `allow` with a `default allow` reason.

This means strict rules can sit later in the file and still override permissive defaults. To deny an action regardless of risk, place the deny rule first.

## How the orchestrator builds the context

Two evaluations happen per request:

1. **Pre-check (intent-based)**: before any plan is generated, the orchestrator scans the query for keywords associated with denied source tags (e.g. `q4 revenue` → `finance`). If a deny rule matches, the request is terminated early.
2. **Action evaluation**: after a plan is generated and risk classified, the orchestrator builds a context dict:
   ```python
   ctx = {
     "role": user.role.value,
     "tool": plan.tool,
     "action": plan.args.get("action"),
     "risk": risk.value,
     "signals": packet.signals,
     "source_tags": [...],
   }
   ```
   and runs `engine.evaluate(ctx)`.

## Authoring guidelines

- Put deny rules first, especially for cross-role data access.
- Be specific: `tool: draft_email + signal: external_recipient` is better than `tool: draft_email`.
- Always include a `reason`. The reason ends up in the audit trail and approval card.
- Pick the tightest `approver_role` that still works operationally. A future enhancement is per-rule approver chains.

## Risk classifier

The risk classifier (`app/policy/risk.py`) is intentionally rule-based:

- Each tool has a default risk floor (`create_task=low`, `draft_email=medium`, ...).
- Args + signals can escalate; nothing lowers risk below the floor.
- External recipients on `draft_email` → high.
- Terminal workflow statuses (`won`, `lost`, `archived`) → high.
- Stale context on a write tool → at least medium.

ML-based risk scoring is future work, but the rule-based classifier is what allows the audit log to fully reproduce a decision.
