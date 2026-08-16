"""
Application exception hierarchy and FastAPI exception handlers.

Raise these domain exceptions from services/agents instead of returning ad-hoc
error dicts. ``register_exception_handlers(app)`` wires them to clean,
consistent JSON responses so the API never leaks stack traces to clients.
"""

from __future__ import annotations

from typing import Any, Optional

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.core.logging_config import get_logger

logger = get_logger(__name__)


class CraventError(Exception):
    """Base class for all application-specific errors."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code: str = "internal_error"

    def __init__(self, message: str, *, details: Optional[Any] = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details


class ConfigurationError(CraventError):
    """A required configuration value (key, URI) is missing or invalid."""

    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code = "configuration_error"


class NotFoundError(CraventError):
    """A requested resource does not exist."""

    status_code = status.HTTP_404_NOT_FOUND
    error_code = "not_found"


class ValidationError(CraventError):
    """Input failed business-rule validation (beyond schema validation)."""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    error_code = "validation_error"


class AgentError(CraventError):
    """An AI agent failed to produce a valid result."""

    status_code = status.HTTP_502_BAD_GATEWAY
    error_code = "agent_error"


class DatabaseError(CraventError):
    """A database operation failed."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "database_error"


class AuthenticationError(CraventError):
    """The request has no valid identity (missing/invalid/expired token)."""

    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "authentication_error"


class AuthorizationError(CraventError):
    """The request has a valid identity but lacks permission for this action."""

    status_code = status.HTTP_403_FORBIDDEN
    error_code = "authorization_error"


def _error_payload(error_code: str, message: str, details: Any = None) -> dict:
    body: dict[str, Any] = {"error": {"code": error_code, "message": message}}
    if details is not None:
        body["error"]["details"] = details
    return body


def register_exception_handlers(app: FastAPI) -> None:
    """Attach handlers that convert exceptions into consistent JSON responses."""

    @app.exception_handler(CraventError)
    async def _handle_cravent_error(_: Request, exc: CraventError) -> JSONResponse:
        log = logger.error if exc.status_code >= 500 else logger.warning
        log("%s: %s", exc.error_code, exc.message)
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(exc.error_code, exc.message, exc.details),
        )

    @app.exception_handler(Exception)
    async def _handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload("internal_error", "An unexpected error occurred."),
        )
