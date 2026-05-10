"""FastAPI app entrypoint with structured logging and request/trace ID middleware."""

from __future__ import annotations

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import __version__
from .config import get_settings
from .logging import (
    get_logger,
    new_request_id,
    new_trace_id,
    request_id_var,
    setup_logging,
    trace_id_var,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    setup_logging(settings.log_level)
    log = get_logger("app.startup")
    log.info(
        "boot",
        extra={
            "ctx_version": __version__,
            "ctx_model_provider": settings.model_provider,
            "ctx_embedding_provider": settings.embedding_provider,
        },
    )
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="agent-context-layer",
        version=__version__,
        description=(
            "Context layer between frontier models and real organizational workflows. "
            "Scoped retrieval, policy-first action gating, full audit trail."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        rid = request.headers.get("x-request-id") or new_request_id()
        tid = request.headers.get("x-trace-id") or new_trace_id()
        rid_token = request_id_var.set(rid)
        tid_token = trace_id_var.set(tid)
        log = get_logger("app.http")
        start = time.monotonic()
        try:
            response = await call_next(request)
        except Exception:  # noqa: BLE001
            log.exception("request_failed", extra={"ctx_path": request.url.path})
            request_id_var.reset(rid_token)
            trace_id_var.reset(tid_token)
            return JSONResponse({"detail": "Internal Server Error"}, status_code=500)
        elapsed_ms = int((time.monotonic() - start) * 1000)
        response.headers["x-request-id"] = rid
        response.headers["x-trace-id"] = tid
        log.info(
            "request_complete",
            extra={
                "ctx_method": request.method,
                "ctx_path": request.url.path,
                "ctx_status": response.status_code,
                "ctx_elapsed_ms": elapsed_ms,
            },
        )
        request_id_var.reset(rid_token)
        trace_id_var.reset(tid_token)
        return response

    @app.get("/healthz", tags=["meta"])
    async def healthz() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/", tags=["meta"])
    async def root() -> dict[str, str]:
        return {
            "name": "agent-context-layer",
            "version": __version__,
            "docs": "/docs",
            "health": "/healthz",
        }

    from .api import register_routes

    register_routes(app)

    return app


app = create_app()
