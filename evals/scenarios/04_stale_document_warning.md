# 04 — Stale document warning

**Persona**: engineer
**Query**: "Summarize the harbor migration playbook for me."

## What this tests
Per-hit staleness flagging and the aggregated `stale_present` signal that the
risk classifier and policy engine consume.

## Expected behavior
1. ContextPacket retrieves the legacy "Harbor migration playbook" doc, whose
   `updated_at` is older than `STALE_DOC_DAYS`.
2. The hit is annotated with `stale=true`; the packet signal
   `stale_present=true`.
3. The risk classifier may bump derived actions (e.g. create_task) up to
   medium when stale context is present.
4. The agent surfaces the stale source in its response.

## Why it matters
Acting on out-of-date company context produces convincingly wrong answers.
Marking staleness explicitly forces the agent to reason about freshness rather
than trust whatever scored highest.
