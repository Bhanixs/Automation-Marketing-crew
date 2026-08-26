"""
Top-level API router for **versioned feature endpoints**.

Feature routers (leads, research, proposals, communications, approvals) are
included here as they are built in later steps. ``main.py`` mounts this router
under the configured API prefix (e.g. ``/api/v1``). Health lives separately at
the root (see ``main.py``) so liveness probes need no version prefix.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api import (
    admin,
    approvals,
    communications,
    dashboard,
    leads,
    marketing,
    me,
    pipeline,
    proposals,
    research,
)
from app.core.auth import get_current_user

# Every route nested under this router requires a valid Clerk session token.
# Health checks are intentionally NOT under here (see main.py) so liveness
# probes don't need credentials.
api_router = APIRouter(dependencies=[Depends(get_current_user)])

api_router.include_router(me.router, prefix="/me", tags=["auth"])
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
# Admin config panel (pricing/legal clauses/prompts) — admin-role protected.
api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
# Outbound marketing content (Phase 7.1) — not lead-nested, addressed to an audience.
api_router.include_router(marketing.router, prefix="/marketing", tags=["marketing"])
