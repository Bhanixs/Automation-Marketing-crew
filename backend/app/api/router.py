"""
Top-level API router for **versioned feature endpoints**.

Feature routers (leads, research, proposals, communications, approvals) are
included here as they are built in later steps. ``main.py`` mounts this router
under the configured API prefix (e.g. ``/api/v1``). Health lives separately at
the root (see ``main.py``) so liveness probes need no version prefix.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api import (
    approvals,
    communications,
    dashboard,
    leads,
    pipeline,
    proposals,
    research,
)

api_router = APIRouter()

api_router.include_router(leads.router, prefix="/leads", tags=["leads"])
# Research + proposal + communication endpoints are nested under /leads/{lead_id}/...
api_router.include_router(research.router, prefix="/leads", tags=["research"])
api_router.include_router(proposals.router, prefix="/leads", tags=["proposals"])
api_router.include_router(communications.router, prefix="/leads", tags=["communications"])
# CEO approval queue (not nested under leads).
api_router.include_router(approvals.router, prefix="/approvals", tags=["approvals"])
# Full end-to-end pipeline.
api_router.include_router(pipeline.router, prefix="/pipeline", tags=["pipeline"])
# Read-only aggregations for the CEO dashboard UI.
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])
