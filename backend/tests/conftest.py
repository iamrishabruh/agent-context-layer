"""Shared test fixtures.

Tests run against an isolated in-memory SQLite database. The custom Vector and
GUID column types fall back to JSON / CHAR(36) so models do not require pgvector.
"""

from __future__ import annotations

import asyncio
import os
import sys
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

# Force a stable test env BEFORE importing the app so settings caches the right values.
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("MODEL_PROVIDER", "mock")
os.environ.setdefault("EMBEDDING_PROVIDER", "deterministic")
os.environ.setdefault("EMBEDDING_DIM", "384")
os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ.setdefault(
    "POLICY_FILE",
    str(Path(__file__).resolve().parents[2] / "policies" / "default_policy.yaml"),
)

# Ensure the backend package is importable.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
from sqlalchemy.ext.asyncio import (  # noqa: E402
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app import db as app_db  # noqa: E402
from app.models import register_models  # noqa: E402,F401
from app.models.organization import Organization  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    """Each test gets a fresh in-memory DB."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    app_db.engine = engine
    app_db.SessionLocal = async_sessionmaker(
        bind=engine, expire_on_commit=False, autoflush=False
    )
    async with engine.begin() as conn:
        await conn.run_sync(app_db.Base.metadata.create_all)
    yield
    await engine.dispose()


@pytest_asyncio.fixture
async def session() -> AsyncIterator[AsyncSession]:
    async with app_db.SessionLocal() as s:
        yield s


@pytest_asyncio.fixture
async def org(session: AsyncSession) -> Organization:
    o = Organization(name="Test Org", slug="test-org")
    session.add(o)
    await session.commit()
    return o


@pytest_asyncio.fixture
async def users(session: AsyncSession, org: Organization) -> dict[str, User]:
    users = {
        "intern": User(
            id=uuid.uuid4(),
            org_id=org.id,
            email="intern@test.dev",
            name="Iris Intern",
            role=UserRole.INTERN,
        ),
        "engineer": User(
            id=uuid.uuid4(),
            org_id=org.id,
            email="eng@test.dev",
            name="Eve Engineer",
            role=UserRole.ENGINEER,
        ),
        "manager": User(
            id=uuid.uuid4(),
            org_id=org.id,
            email="mgr@test.dev",
            name="Mira Manager",
            role=UserRole.MANAGER,
        ),
        "exec": User(
            id=uuid.uuid4(),
            org_id=org.id,
            email="exec@test.dev",
            name="Ezra Exec",
            role=UserRole.EXEC,
        ),
    }
    for u in users.values():
        session.add(u)
    await session.commit()
    return users
