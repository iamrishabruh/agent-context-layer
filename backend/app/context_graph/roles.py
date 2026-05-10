"""Role hierarchy used by both retrieval scoping and the policy engine."""

from __future__ import annotations

ROLE_RANK = {
    "intern": 0,
    "engineer": 1,
    "manager": 2,
    "exec": 3,
    "admin": 4,
}


def role_rank(role: str) -> int:
    return ROLE_RANK.get((role or "").lower(), 0)


def role_can_read(user_role: str, required_role: str) -> bool:
    return role_rank(user_role) >= role_rank(required_role)
