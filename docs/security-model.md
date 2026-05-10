# Security model

This is the smallest credible boundary between an AI agent and a real organization's systems. It is not production-grade auth; it is the architecture you would harden against a real threat model.

## Principles

1. **The agent never has unrestricted access.** It only sees a `ContextPacket`. It does not call into the database directly. It does not have credentials.
2. **Retrieval is scoped.** Sources have a `required_role`. The retrieval layer filters by role before the model sees a single token.
3. **Every tool call is policy-gated.** The orchestrator builds a context dict and asks the policy engine. The policy engine is the single chokepoint.
4. **Risk is computed deterministically.** A separate, rule-based classifier maps `tool + args + signals` to `low | medium | high`. The classifier is auditable; ML-based scoring is future work.
5. **Human approval for risky actions.** When policy returns `require_approval`, an `ApprovalRequest` is created with the proposed args, the rule that fired, and the required approver role. Only users with the matching role (or higher in the hierarchy) can decide.
6. **Audit is append-only.** Every step writes an `AuditEvent` and a structured log line correlated by `request_id` and `trace_id`. The UI exposes the full timeline.

## Trust boundaries

```mermaid
flowchart LR
  user[User]
  fe[Frontend]
  api[API]
  orch[Orchestrator]
  packet[ContextPacket]
  policy[Policy]
  tools[Tools]
  model[Model Provider]
  db[(Database)]

  user -->|JWT bearer| fe
  fe -->|JWT| api
  api -->|verified user| orch
  orch -->|build| packet
  packet -->|reads with role filter| db
  orch -->|packet only| model
  model -.->|never has DB creds| db
  orch -->|policy ctx| policy
  orch -->|args + session| tools
  tools -->|writes through orchestrator-owned txn| db
```

The model provider (Anthropic or mock) only ever receives the assembled `ContextPacket`. It does not have a database session. It does not have access to source secrets. It does not have access to anything the calling user could not retrieve themselves.

## Roles

The role hierarchy:

```
intern (0) < engineer (1) < manager (2) < exec (3) < admin (4)
```

A user can read sources whose `required_role` is at or below their rank. Approvers must rank at or above the rule's `approver_role`.

## What is not in scope for the MVP

- OAuth flows for real connectors. The current code uses fixtures; real connectors would need per-connector token storage.
- Per-source retention policies. `STALE_DOC_DAYS` is a single global knob.
- PII redaction at ingest. Future work.
- Org-level isolation hardening. Models are per-org, but no row-level security yet.
- Rate limiting on `/agent/requests`. Production would need this.
- CSRF on the JWT-based persona endpoints. The persona switcher is a demo affordance.

## What is in scope

- Role-based source filtering at retrieval time.
- Policy-first action gating at every tool call.
- Approval gate for high-risk and external-effect actions.
- Append-only audit trail with reproducible structured fields.
- Deterministic eval suite documenting the security guarantees as tests.
- Defense in depth: the pre-check at the top of the orchestrator denies obvious cross-role asks before the model is invoked.

## Threat scenarios the system handles

| Threat | How the system handles it |
|---|---|
| Intern asks about a privileged source | Source filtered at retrieval; pre-check emits explicit `DENIED` audit event |
| Agent proposes external email | Risk classifier escalates to high; policy requires manager approval |
| Agent acts on stale information | Stale flag propagates into signal; risk escalates; policy may require approval |
| Agent fabricates an action with weak retrieval | Mock provider returns `clarify`; explicit clarification audit event |
| Agent attempts a destructive tool | `no-destructive-actions` rule denies the request before execution |
| Agent attempts a terminal workflow status | Risk classifier raises to high; policy requires manager approval |
| Approver acts outside their role | `decide_approval` raises `PermissionError`; UI hides the approval card |

## Threat scenarios the system does NOT handle

- Compromised model provider returning malicious tool args. Future work: argument schema validation per tool + diff against retrieved context.
- Token theft from local storage. Production would use httpOnly cookies + same-site protections.
- Insider with admin role. The system records every action but cannot prevent an admin from approving their own requests in the MVP.
