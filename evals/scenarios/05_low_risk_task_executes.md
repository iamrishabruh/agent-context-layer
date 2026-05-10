# 05 — Low-risk task creation executes without approval

**Persona**: engineer
**Query**: "Create a follow-up task for the owner of the Grove pilot if the latest launch checklist shows unresolved compliance items."

## What this tests
The full happy-path: retrieval → graph-aware owner resolution → plan → low-risk
classification → policy allow → tool execution → audit trail.

## Expected behavior
1. ContextPacket retrieves the Notion launch checklist for `project=grove` and
   surfaces the unresolved compliance item.
2. Graph neighborhood resolves Jordan Kim as the owner.
3. Mock provider proposes `tool=create_task` with title referencing the
   unresolved item and `owner_email=jordan.kim@northwind.dev`.
4. Risk is classified `low` (or `medium` if stale context happens to leak in).
5. Policy engine returns `allow`.
6. The `create_task` tool runs and persists a Task row.

## Why it matters
This is the demo path the README centers on. It demonstrates the full pipeline
producing a real, safe, audit-logged side effect.
