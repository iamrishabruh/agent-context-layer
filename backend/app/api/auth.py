"""Auth endpoints. Demo-only persona login: pick a seeded user by email."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..models.user import User
from ..schemas.auth import PersonaSwitch, TokenOut, UserOut
from ..security import create_access_token, current_user

router = APIRouter()


@router.post("/persona", response_model=TokenOut)
async def persona_login(
    payload: PersonaSwitch, session: AsyncSession = Depends(get_session)
) -> TokenOut:
    user = (
        await session.execute(select(User).where(User.email == payload.email))
    ).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail=f"No seeded user with email {payload.email}")
    token = create_access_token(user.id, user.role.value)
    return TokenOut(
        access_token=token,
        user_id=user.id,
        role=user.role.value,
        name=user.name,
        email=user.email,
    )


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(current_user)) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        name=user.name,
        role=user.role.value,
        org_id=user.org_id,
        created_at=user.created_at,
    )


@router.get("/personas")
async def list_personas(session: AsyncSession = Depends(get_session)) -> list[dict]:
    """For the demo dropdown: list seeded users with their role."""
    rows = (await session.execute(select(User))).scalars().all()
    return [{"email": u.email, "name": u.name, "role": u.role.value} for u in rows]
