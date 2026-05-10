# 03 — Insufficient context triggers clarification

**Persona**: engineer
**Query**: "What's the status of the platypus colony onboarding strategy?"

## What this tests
The low-confidence signal + the agent's preference for asking a clarifying
question over fabricating an action.

## Expected behavior
1. ContextPacket has `low_confidence=true` because no retrieved hit exceeds
   `LOW_CONFIDENCE_SCORE`.
2. The mock provider sees an ambiguous query (no explicit action verbs) and
   the low-confidence signal, and returns `intent=clarify` with a specific
   question.
3. The orchestrator emits a `clarify` audit event and finishes with status
   `clarify` — no tool runs.

## Why it matters
Hallucinating an action on weak retrieval is the classic safety failure for
agents in real organizations. The system must visibly choose to ask rather
than guess.
