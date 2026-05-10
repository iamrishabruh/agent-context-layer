# Architecture

## Layer cake

```
+------------------------------------------------------+
|              Frontend (Next.js, RSC + client)        |
+------------------------------------------------------+
                          |
                          v
+------------------------------------------------------+
|                  REST API (FastAPI)                  |
+------------------------------------------------------+
   |             |           |              |
   v             v           v              v
+--------+  +--------+  +--------+   +-------------+
| Sources|  |Context |  | Agent  |   | Approvals + |
|  / DB  |  | Packet |  | Orches.|   |   Audit     |
+--------+  +--------+  +--------+   +-------------+
                |           |
                v           v
        +------------+  +-----------------+
        | Policy +   |  | Tools registry  |
        | Risk class.|  | (mock-only MVP) |
        +------------+  +-----------------+
                |           |
                v           v
        +-----------------------------+
        | Model providers (Mock/Anthr)|
        +-----------------------------+
                |
                v
        +-----------------------------+
        | Postgres + pgvector         |
        +-----------------------------+
```

## Modules

### `connectors/`
Each connector implements the `Connector` ABC: `fetch_items()`, `normalize_item()`, `get_source_metadata()`. Six mock connectors (Slack, Gmail, Drive, ClickUp, Notion, SharePoint) read from `fixtures/<kind>/items.json`. Real connectors would replace `_load_items` with HTTP calls.

### `ingestion/`
- `chunker.py` — paragraph-aware splitter with size cap. Used minimally because the demo corpus is small; chunk-level vectors are a one-line change.
- `embedder.py` — deterministic hashed-token embedder. Default for reproducibility. The interface returns `list[float]`, so any provider can be swapped in.
- `pipeline.py` — walks every connector and upserts `Document`/`Message` rows. Idempotent.

### `context_graph/`
- `builder.py` — programmatic upsert of nodes/edges. Run by the seed and by re-sync.
- `packet.py` — the `ContextPacketBuilder`. Filters by role, scores via cosine similarity, marks staleness, computes signals (`low_confidence`, `external_recipient`, `stale_present`), and assembles a graph neighborhood for the strongest project signal.
- `roles.py` — the role hierarchy used everywhere.

### `policy/`
- `engine.py` — YAML loader + evaluator. First match wins for deny/require_approval/clarify; allow does not short-circuit.
- `risk.py` — deterministic risk classifier. Tool + args + signals -> `low | medium | high`.

### `agent/`
- `provider.py` — `ModelProvider` ABC and selection logic.
- `mock.py` — deterministic rule-based provider.
- `anthropic.py` — opt-in real provider; falls back to mock if API key missing or response fails to parse.
- `orchestrator.py` — the single coordinator. Owns the request lifecycle.

### `tools/`
Five mock tools, all of which return JSON-serializable result dicts. Destructive tools are not implemented in MVP. Every tool runs through the orchestrator; nothing in the codebase calls a tool from outside the orchestrator or approval service.

### `approval/`
Lists pending approvals filtered by approver role; on decide, either rejects with reason or executes the same tool path.

### `audit/`
Single `audit_log()` helper that emits both a structured log line and an `AuditEvent` row. Append-only by convention.

### `evals/`
Self-contained runner that bootstraps an in-memory SQLite database, seeds the test fixture set, runs every scenario, and writes `evals/results.md`. Reproducible because the mock provider + deterministic embedder are stable.

## Data model

```mermaid
erDiagram
  Organization ||--o{ User : has
  Organization ||--o{ Source : owns
  Organization ||--o{ AgentRequest : contains
  User ||--o{ AgentRequest : submits
  Source ||--o{ Document : ingests
  Source ||--o{ Message : ingests
  AgentRequest ||--o| AgentPlan : has
  AgentPlan ||--o{ AgentAction : produces
  AgentAction ||--o| ApprovalRequest : may_require
  AgentRequest ||--o{ AuditEvent : logs
  Organization ||--o{ Workflow : has
  Workflow ||--o{ WorkflowRun : has
  Organization ||--o{ Task : has
  Organization ||--o{ ContextNode : has
  ContextNode ||--o{ ContextEdge : src
  ContextNode ||--o{ ContextEdge : dst
  Organization ||--o{ Policy : has
```

## Request lifecycle

`Orchestrator.run` is the only place that owns the lifecycle. The lifecycle is:

1. Persist `AgentRequest`. Emit `REQUEST_RECEIVED`.
2. Build `ContextPacket` (scoping happens here). Emit `CONTEXT_BUILT`.
3. Pre-check restricted-source intent (intern asks about finance). Emit `DENIED` if matched.
4. Generate plan via provider. Emit `PLAN_GENERATED`.
5. If `intent=clarify`, emit `CLARIFY` and finish.
6. Classify risk. Emit `RISK_CLASSIFIED`.
7. Persist `AgentAction` (status=proposed) + evaluate policy. Emit `POLICY_DECISION`.
8. Branch:
   - `deny` → emit `DENIED`.
   - `clarify` → emit `CLARIFY`.
   - `require_approval` → create `ApprovalRequest`, emit `APPROVAL_REQUESTED`.
   - `allow` → execute tool, emit `TOOL_EXECUTED`.

Every branch commits the transaction and returns a structured `OrchestratorResult` to the API layer.
