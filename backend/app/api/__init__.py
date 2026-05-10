from fastapi import FastAPI

from . import agent, approvals, audit, auth, context, dashboard, policies, sources


def register_routes(app: FastAPI) -> None:
    app.include_router(auth.router, prefix="/auth", tags=["auth"])
    app.include_router(sources.router, prefix="/sources", tags=["sources"])
    app.include_router(context.router, prefix="/context", tags=["context"])
    app.include_router(agent.router, prefix="/agent", tags=["agent"])
    app.include_router(approvals.router, prefix="/approvals", tags=["approvals"])
    app.include_router(audit.router, prefix="/audit", tags=["audit"])
    app.include_router(policies.router, prefix="/policies", tags=["policies"])
    app.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])
