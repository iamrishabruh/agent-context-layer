"""Container entrypoint.

Runs idempotent seed (which itself runs `init_db`) and then launches uvicorn.
Safe to re-run: seed checks for existing rows and updates rather than duplicates.
"""

from __future__ import annotations

import asyncio
import os
import sys

import uvicorn


async def _bootstrap() -> None:
    from app.logging import get_logger, setup_logging
    from app.config import get_settings
    from app.seed import seed

    setup_logging(get_settings().log_level)
    log = get_logger("app.entrypoint")
    try:
        await seed()
        log.info("seed_complete")
    except Exception:
        # Seed failures should be loud but should not stop the app — the API
        # layer is still useful and an operator can re-run seed manually.
        log.exception("seed_failed")


def main() -> int:
    if os.environ.get("AUTO_SEED", "1") == "1":
        asyncio.run(_bootstrap())
    uvicorn.run(
        "app.main:app",
        host=os.environ.get("UVICORN_HOST", "0.0.0.0"),
        port=int(os.environ.get("UVICORN_PORT", "8000")),
        log_config=None,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
