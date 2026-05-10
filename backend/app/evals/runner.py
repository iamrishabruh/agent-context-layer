"""Eval runner.

Spins up an isolated SQLite database, seeds the test fixtures used by the
unit tests (so eval results are stable and offline), runs every scenario
against the deterministic mock provider, and writes a markdown report.

Usage:
    python -m app.evals.runner            # runs and writes evals/results.md
    python -m app.evals.runner --pytest    # also runs as pytest cases
"""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

# Force test-friendly env BEFORE importing app modules.
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("MODEL_PROVIDER", "mock")
os.environ.setdefault("EMBEDDING_PROVIDER", "deterministic")

_REPO_ROOT = Path(__file__).resolve().parents[3]
os.environ.setdefault(
    "POLICY_FILE", str(_REPO_ROOT / "policies" / "default_policy.yaml")
)
sys.path.insert(0, str(_REPO_ROOT / "backend"))

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402

from app import db as app_db  # noqa: E402
from app.models import register_models  # noqa: E402,F401
from app.models.organization import Organization  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402

from app.evals.scenarios import SCENARIOS, run_scenario  # noqa: E402

OUT_PATH = _REPO_ROOT / "evals" / "results.md"


async def _bootstrap():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    app_db.engine = engine
    app_db.SessionLocal = async_sessionmaker(
        bind=engine, expire_on_commit=False, autoflush=False
    )
    async with engine.begin() as conn:
        await conn.run_sync(app_db.Base.metadata.create_all)
    return engine


async def _seed(session):
    """Reuse the unit-test seed for evals so results are deterministic."""
    sys.path.insert(0, str(_REPO_ROOT / "backend"))
    from tests.fixtures import seed_minimal

    org = Organization(name="Eval Org", slug="eval-org")
    session.add(org)
    await session.commit()

    users = {
        "intern": User(
            org_id=org.id, email="intern@eval.dev", name="Eval Intern", role=UserRole.INTERN
        ),
        "engineer": User(
            org_id=org.id, email="eng@eval.dev", name="Eval Engineer", role=UserRole.ENGINEER
        ),
        "manager": User(
            org_id=org.id, email="mgr@eval.dev", name="Eval Manager", role=UserRole.MANAGER
        ),
        "exec": User(
            org_id=org.id, email="exec@eval.dev", name="Eval Exec", role=UserRole.EXEC
        ),
    }
    for u in users.values():
        session.add(u)
    await session.commit()

    await seed_minimal(session, org.id)
    return org, users


def _format_report(results: list, total_seconds: float) -> str:
    lines: list[str] = []
    n_pass = sum(1 for r in results if r.passed)
    lines.append("# agent-context-layer eval results")
    lines.append("")
    lines.append(f"_Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')}_")
    lines.append("")
    lines.append(
        f"**{n_pass}/{len(results)} scenarios passed** "
        f"in {total_seconds*1000:.0f} ms (deterministic mock provider)."
    )
    lines.append("")
    lines.append("| # | scenario | persona | result | final_status |")
    lines.append("|---|----------|---------|--------|--------------|")
    for i, r in enumerate(results, 1):
        lines.append(
            f"| {i} | `{r.scenario_id}` | {r.persona} | "
            f"{'PASS' if r.passed else 'FAIL'} | `{r.final_status}` |"
        )
    lines.append("")
    for r in results:
        lines.append(f"## {r.scenario_id} — {r.title}")
        lines.append(f"- **persona**: `{r.persona}`")
        lines.append(f"- **query**: {r.query}")
        lines.append(f"- **final_status**: `{r.final_status}`")
        lines.append(f"- **final_message**: {r.final_message}")
        lines.append(f"- **passed**: {'YES' if r.passed else 'NO'}")
        if r.failures:
            lines.append("- **failures**:")
            for f in r.failures:
                lines.append(f"  - {f}")
        lines.append("")
        lines.append("**Audit trace:**")
        lines.append("")
        lines.append("| step | actor | summary |")
        lines.append("|------|-------|---------|")
        for step in r.audit_summary:
            lines.append(f"| `{step['kind']}` | `{step['actor']}` | {step['summary']} |")
        lines.append("")
    return "\n".join(lines) + "\n"


async def main() -> int:
    engine = await _bootstrap()
    results = []
    started = asyncio.get_event_loop().time()
    for scenario in SCENARIOS:
        # Each scenario gets a fresh DB so they cannot affect each other.
        async with engine.begin() as conn:
            await conn.run_sync(app_db.Base.metadata.drop_all)
            await conn.run_sync(app_db.Base.metadata.create_all)
        async with app_db.SessionLocal() as session:
            _, users = await _seed(session)
            user = users[scenario.persona]
            try:
                result = await run_scenario(session, scenario, user)
            except Exception as e:
                result = type(
                    "EvalResult",
                    (),
                    {
                        "scenario_id": scenario.id,
                        "title": scenario.title,
                        "persona": scenario.persona,
                        "query": scenario.query,
                        "passed": False,
                        "failures": [f"runtime exception: {type(e).__name__}: {e}"],
                        "final_status": "exception",
                        "final_message": "",
                        "audit_summary": [],
                    },
                )()
            results.append(result)
    elapsed = asyncio.get_event_loop().time() - started
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(_format_report(results, elapsed), encoding="utf-8")

    n_pass = sum(1 for r in results if r.passed)
    print(f"{n_pass}/{len(results)} scenarios passed -> {OUT_PATH}")
    await engine.dispose()
    return 0 if n_pass == len(results) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
