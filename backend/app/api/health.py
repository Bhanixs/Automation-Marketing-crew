"""
Health and readiness endpoints.

``/health`` is a liveness probe — it confirms the process is up and reports
which integrations are configured (without exposing secrets). It deliberately
does NOT call MongoDB or the LLM so it stays fast and dependency-free. A deeper
readiness check that pings MongoDB is added in STEP 2.
"""

from __future__ import annotations

from fastapi import APIRouter

from app import __version__
from app.core.config import settings
from app.database.connection import is_connected, ping

router = APIRouter(tags=["health"])


@router.get("/health", summary="Liveness check")
async def health() -> dict:
    """Return basic service status and configuration readiness flags."""
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": __version__,
        "environment": settings.APP_ENV,
        "config": {
            "mongodb_configured": settings.MONGODB_URI is not None,
            "mongodb_connected": is_connected(),
            "llm_provider": settings.LLM_PROVIDER,
            "llm_model": settings.LLM_MODEL,
            "llm_key_configured": settings.active_llm_api_key is not None,
            "tavily_configured": settings.TAVILY_API_KEY is not None,
        },
    }


@router.get("/health/db", summary="Database readiness check")
async def health_db() -> dict:
    """Ping MongoDB and report whether it is reachable."""
    reachable = await ping()
    return {
        "database": settings.MONGODB_DB_NAME,
        "configured": settings.MONGODB_URI is not None,
        "connected": reachable,
        "status": "ok" if reachable else "unavailable",
    }
