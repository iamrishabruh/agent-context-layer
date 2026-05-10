from __future__ import annotations

from fastapi import APIRouter, Depends

from ..models.user import User
from ..policy.engine import get_policy_engine
from ..schemas.policy import PolicyOut
from ..security import current_user

router = APIRouter()


@router.get("", response_model=list[PolicyOut])
async def list_policies(user: User = Depends(current_user)) -> list[PolicyOut]:
    rules = get_policy_engine().list_rules()
    return [
        PolicyOut(
            rule_id=r["id"],
            description=r.get("description"),
            when=r.get("when", {}),
            then=r.get("then", {}),
            enabled=r.get("enabled", True),
        )
        for r in rules
    ]
