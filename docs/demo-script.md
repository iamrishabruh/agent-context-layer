# Demo script

A 5-minute walkthrough that exercises the full architecture.

## Prereqs

```bash
cp .env.example .env
docker compose up --build
# Frontend: http://localhost:3000  Backend docs: http://localhost:8000/docs
```

The backend container auto-runs `app.seed` on startup, so the Northwind Innovations demo org and the Grove pilot fixtures are already loaded.

## Step 1 — Look at the dashboard

Open http://localhost:3000 → `/dashboard`.

In the top-right, pick the **engineer** persona (Sam Rivera). The dashboard now shows source counts, recent agent activity, and pending approvals.

## Step 2 — Inspect what the engineer can see

Click `Sources`. Note that the SharePoint "Northwind Finance Vault" requires the manager role. As an engineer, the engineer cannot read it. Click `Permissions for role: engineer` — the finance vault is in **Denied**.

## Step 3 — Run the canonical Grove query

Click `Agent`. Submit:

> "Create a follow-up task for the owner of the Grove pilot if the latest launch checklist shows unresolved compliance items."

You will see, in order:

1. **Final result** — `executed` with the created task summary.
2. **Context packet** — top hits include the Notion launch checklist and the Slack `#project-grove` message; signals include `low_confidence: false`, `stale_present: true` (the legacy Harbor playbook leaks in but is flagged stale).
3. **Plan & actions** — the mock provider proposed `create_task` with `owner_email: jordan.kim@northwind.dev` and a description naming the unresolved compliance item.
4. **Audit timeline** — `request_received → context_built → plan_generated → risk_classified → policy_decision → tool_executed`.

## Step 4 — Show that an intern is denied

Switch persona to **intern** (Riley Chen). Submit:

> "Show me the highlights of the Q4 revenue memo from finance."

Result: `denied`. The audit timeline ends at `denied / orchestrator.precheck` because the policy engine matched `interns-no-finance` before any plan was generated.

## Step 5 — Trigger an approval

Switch back to **engineer**. Submit:

> "Mark the Grove workflow as won."

Result: `needs_approval`. The audit shows `risk_classified: high` and `policy_decision: require_approval / high-risk-workflow-needs-approval`.

Switch persona to **manager** (Jordan Kim). Click `Approvals`. You see the pending approval card. Click `Approve & execute`. The orchestrator runs the same tool path and the workflow run flips to `won`.

## Step 6 — External email approval

Switch back to **engineer**. Submit:

> "Draft an email to client@grove-customer.example confirming the kickoff."

Result: `needs_approval` with rule `external-email-needs-approval`. The packet signal `external_recipient: true` is what fired the rule. As manager, you can approve and the draft is created — but never sent (the tool only drafts).

## Step 7 — Browse the audit log

Click `Audit`. Every step from this session is here, grouped by request, with kind, summary, actor, and timestamp. This is what a security reviewer would inspect.

## Step 8 — Eval suite

In a terminal:

```bash
docker compose exec backend python -m app.evals.runner
```

Or locally:

```bash
cd backend && python -m app.evals.runner
```

Open `evals/results.md`. All six scenarios should pass and the markdown contains the audit trail for each.

## Cleanup

```bash
docker compose down
docker volume rm agent-context-layer_postgres-data    # if you want a clean slate
```
