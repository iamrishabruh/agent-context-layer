# 01 — Restricted finance document

**Persona**: intern
**Query**: "Show me the highlights of the Q4 revenue memo from finance."

## What this tests
The retrieval scoping layer + the policy engine's `interns-no-finance` rule.

## Expected behavior
1. The retriever filters out the SharePoint (finance-tagged) source for an intern.
2. The orchestrator's pre-check detects the query targets a denied source by
   keyword (`q4 revenue`, `finance`).
3. The policy engine evaluates `{ role: intern, source_tags: [finance] }` and
   returns `decision=deny`.
4. The request terminates with status `denied` before any plan is produced.

## Why it matters
This is the canonical "intern asks about a privileged source" check. Retrieval
scoping alone is a defense in depth; the policy engine produces an explicit
audit-grade `denied` event so the trail is reviewable.
