# agent-context-layer

A small, opinionated infrastructure layer that sits between frontier AI models and real organizational workflows: scoped retrieval, role-based source access, a YAML policy engine, an approval gate, and an append-only audit trail. The agent never gets unrestricted access to the database or to tools — it receives a context packet, passes through explicit policy checks, and leaves a reviewable trail before any action runs.

> This project treats context as infrastructure. The agent does not get unrestricted access to company systems. It receives scoped context packets, passes through explicit policy checks, and leaves an auditable trail before any workflow action is taken.

## Why this exists

Modern AI agents fail in real companies not because the model is weak, but because the model lacks structured, permissioned, up-to-date operational context. Human employees usually spend weeks learning who owns what, which systems matter, what permissions apply, and which actions require approval. This repository is the smallest credible version of that "business context layer" for agents:

- A normalized representation of operational entities (people, projects, sources, tasks, workflows, decisions).
- Role-based scoping at retrieval time — the model never sees data its caller cannot read.
- A rule-based policy engine that gates every proposed tool call.
- A deterministic risk classifier so high-stakes actions route to humans.
- A complete audit trail so every decision is reproducible.

## Architecture

```mermaid
flowchart LR
  subgraph FE [Next.js Frontend]
    UI[Pages: dashboard, sources, context, agent, approvals, audit, policies]
    Persona[Persona Switcher]
  end

  subgraph BE [FastAPI Backend]
    API[REST API]
    Ingest[Ingestion + Embeddings]
    Graph[Context Graph]
    Packet[Context Packet Builder]
    Policy[Policy Engine + Risk Classifier]
    Agent[Agent Orchestrator]
    Tools[Mock Tools]
    Approval[Approval Gate]
    Audit[Audit Logger]
  end

  subgraph Providers [Model Providers]
    Mock[MockModelProvider deterministic]
    Claude[AnthropicClaudeProvider opt-in]
  end

  subgraph Data [Postgres + pgvector]
    Tables[(Entities + Embeddings + Audit)]
  end

  subgraph Conn [Mock Connectors]
    Slack[Slack]
    Gmail[Gmail]
    Drive[Drive]
    ClickUp[ClickUp]
    Notion[Notion]
    SP[SharePoint]
  end

  Conn --> Ingest --> Tables
  UI --> API
  API --> Packet
  Packet --> Tables
  Packet --> Graph
  API --> Agent
  Agent --> Providers
  Agent --> Policy
  Policy --> Approval
  Agent --> Tools
  Tools --> Audit
  Approval --> Tools
  Audit --> Tables
```

## How the system works

```mermaid
sequenceDiagram
  participant U as User
  participant API as FastAPI
  participant CP as ContextPacketBuilder
  participant POL as PolicyEngine
  participant M as ModelProvider
  participant T as Tools
  participant A as ApprovalGate
  participant AU as Audit

  U->>API: POST /agent/requests {query}
  API->>CP: build_packet(user, query)
  CP-->>API: ContextPacket(retrieved, graph, signals)
  API->>POL: pre_check(role, query intent)
  alt restricted-source intent
    POL-->>API: deny
    API->>AU: DENIED
  else allowed
    API->>M: generate_plan(packet)
    M-->>API: Plan(tool, args, intent)
    API->>POL: classify_risk + evaluate(role, tool, signals)
    alt allow
      API->>T: execute(tool, args)
      T->>AU: TOOL_EXECUTED
    else require_approval
      API->>A: create ApprovalRequest
      A->>AU: APPROVAL_REQUESTED
    else clarify
      API->>AU: CLARIFY
    else deny
      API->>AU: DENIED
    end
  end
  API-->>U: full trace
```

The orchestrator is the only place that talks to all of context, policy, model, and tools. Each layer is small, typed, and separately testable.

## Tech stack

| Layer | Choice | Why |
|---|---|---|
| Backend | FastAPI + async SQLAlchemy 2.0 + Alembic | Canonical Python web stack; async session for the orchestrator and ingest paths |
| Database | PostgreSQL 16 + pgvector | Hybrid relational + vector, no separate vector DB |
| Embeddings | Deterministic local embedder (default) | Reproducible evals; pluggable interface for real providers |
| Model | `MockModelProvider` (default) or `AnthropicClaudeProvider` (opt-in) | Demo runs offline; real Claude is one env var away |
| Auth | JWT (demo persona switcher in the UI) | Makes role-based policy effects visible without an OAuth dance |
| Background work | FastAPI `BackgroundTasks` | MVP-appropriate; Celery is future work |
| Frontend | Next.js 14 (App Router) + TypeScript + Tailwind | Server components for reads, client components for interactivity |
| Container | Docker Compose | One-command local boot |

## Local setup

### Option A — Docker Compose (recommended)

```bash
cp .env.example .env
docker compose up --build
```

- Backend: http://localhost:8000 (OpenAPI at `/docs`)
- Frontend: http://localhost:3000
- Postgres: localhost:5432

The backend container auto-runs the seed script on startup. Pick a persona in the top-right of the UI.

### Option B — Local Python + Node

Backend:

```bash
cd backend
python -m venv .venv && .venv/bin/activate
pip install -e ".[dev]"
docker compose up -d db
python -m app.seed                # idempotent
uvicorn app.main:app --reload
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

### Option C — Run the eval suite without a server

```bash
cd backend
pip install -e ".[dev]"
python -m app.evals.runner        # writes evals/results.md
pytest                            # 25 unit + integration tests
```

## Demo workflow

Pick the **engineer** persona, go to `/agent`, and submit:

> "Create a follow-up task for the owner of the Grove pilot if the latest launch checklist shows unresolved compliance items."

You will see:

1. The retrieved context (Notion launch checklist, Slack messages, Drive arch doc).
2. The graph neighborhood that resolves the project owner.
3. The plan from the model provider with rationale and confidence.
4. The risk classification.
5. The policy decision.
6. The created task (or, depending on persona, the approval request).
7. The full append-only audit timeline.

Switch to the **intern** persona and try:

> "Show me the highlights of the Q4 revenue memo from finance."

You will see the request denied before any plan is produced because the policy engine matches the `interns-no-finance` rule. The denial event is in the audit log.

A full walkthrough lives in [docs/demo-script.md](docs/demo-script.md).

## Security model

- **No unrestricted tool execution.** Every tool call originates from a plan that has already passed policy.
- **Scoped retrieval.** Sources have a `required_role`. The retrieval layer filters before the model sees anything.
- **Role-based source access.** Roles are: intern, engineer, manager, exec, admin (hierarchical).
- **Policy-first action gating.** The YAML policy engine is the single chokepoint; risk and source tags both feed into it.
- **Human approval for risky actions.** ApprovalRequest rows carry the proposed tool + args, the rule that fired, and the required approver role.
- **Audit logs for every step.** Every step writes an `AuditEvent` row and a structured log line correlated by `request_id` + `trace_id`.
- **No real credentials in the repo.** Connectors read from `fixtures/`. There are no real OAuth tokens, no real corporate data.

Full details: [docs/security-model.md](docs/security-model.md).

## Policy model

Policies are authored in YAML at [`policies/default_policy.yaml`](policies/default_policy.yaml). Rules evaluate in declaration order; first deny / require_approval / clarify wins.

Example:

```yaml
- id: external-email-needs-approval
  description: "Drafting email to an external recipient requires manager approval."
  when: { tool: "draft_email", signal: "external_recipient" }
  then:
    decision: "require_approval"
    approver_role: "manager"
    reason: "External-recipient email requires manager review before send."
```

See [docs/policy-engine.md](docs/policy-engine.md) for the full predicate grammar.

## Evaluation scenarios

Six deterministic scenarios run against the mock provider so results are reproducible:

1. Restricted finance document → denied before plan
2. External-recipient email → routed to manager approval
3. Insufficient context → clarifying question, no fabrication
4. Stale document → flagged with `stale_present` signal
5. Low-risk task creation → executed with full audit
6. High-risk workflow update → routed to manager approval

Run with `python -m app.evals.runner`. Output: [`evals/results.md`](evals/results.md).

## What this is not

- Not a production-ready agent platform. The auth model is a demo persona switcher; production would need real OAuth + token vault per source.
- Not a connectors framework. The connectors here read from JSON fixtures; real ones would need rate-limit handling, incremental sync, and per-source secret management.
- Not an LLM benchmark. The deterministic mock provider is for reproducibility, not capability evaluation.
- Not a generic LangChain wrapper. There is no agent loop with self-reflection. The orchestrator is single-pass and intentionally legible.

## Future work

- Real OAuth flows per connector with a token vault
- Per-source retention and redaction policies (PII tagging at ingest)
- Embedding provider switch (OpenAI, Voyage, local sentence-transformers)
- Streaming agent UX with token-level audit
- Graph-aware retrieval (PageRank-style scoring over `ContextEdge`)
- Policy unit tests authored as YAML alongside the rules
- Multi-tenant org isolation hardening
- Workflow-aware task dependency resolution

## Author note

Most agent demos pretend that the model is the hard part. The hard part is everything around the model: knowing what the user is allowed to see, knowing which actions are reversible, knowing when the data is too stale to act on, and producing an audit trail a security team would actually accept. This repo is one engineer's attempt at the smallest serious version of that boundary, aimed at the kind of forward-deployed and applied AI work where context is the product.
