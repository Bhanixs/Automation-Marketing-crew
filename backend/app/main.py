"""
FastAPI application factory.

``create_app()`` wires together configuration, logging, exception handlers,
middleware, and routers. The module-level ``app`` is what uvicorn serves. The
lifespan hook is where MongoDB connect/disconnect is added in STEP 2.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.api import health, webhooks
from app.api.router import api_router
from app.core.config import settings
from app.core.config_cache import get_config_cache
from app.core.exceptions import register_exception_handlers
from app.core.logging_config import configure_logging, get_logger
from app.database.connection import (
    close_mongo_connection,
    connect_to_mongo,
    get_database,
)
from app.database.indexes import ensure_indexes

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Application startup/shutdown lifecycle."""
    configure_logging()
    logger.info("Starting %s v%s (env=%s)", settings.APP_NAME, __version__, settings.APP_ENV)

    connected = await connect_to_mongo()
    if connected:
        await ensure_indexes(get_database())
        await get_config_cache().reload()

    yield

    await close_mongo_connection()
    logger.info("Shutting down %s", settings.APP_NAME)


def create_app() -> FastAPI:
    """Build and configure the FastAPI application instance."""
    configure_logging()

    app = FastAPI(
        title=settings.APP_NAME,
        version=__version__,
        debug=settings.DEBUG,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # CORS — permissive in development; tighten origins for production.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if not settings.is_production else settings.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    # Health + versioned feature endpoints.
    app.include_router(health.router)
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)
    # Inbound webhooks — NOT behind Clerk auth (external services); own
    # shared-secret check inside each route instead.
    app.include_router(webhooks.router, prefix=f"{settings.API_V1_PREFIX}/webhooks", tags=["webhooks"])

    # Serve the CEO dashboard (static, no build step) and redirect root to it.
    static_dir = Path(__file__).resolve().parent / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

        @app.get("/", include_in_schema=False)
        async def _root() -> RedirectResponse:
            return RedirectResponse(url="/static/dashboard.html")

    return app


app = create_app()
