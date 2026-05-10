from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class PersonaSwitch(BaseModel):
    """Demo-only login: pick a seeded user by email."""

    email: EmailStr


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: uuid.UUID
    role: str
    name: str
    email: EmailStr


class UserOut(BaseModel):
    id: uuid.UUID
    email: EmailStr
    name: str
    role: str
    org_id: uuid.UUID
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        from_attributes = True
