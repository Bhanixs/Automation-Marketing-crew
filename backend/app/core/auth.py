"""
Authentication + authorization for the Cravent API.

Every request under ``settings.API_V1_PREFIX`` must carry a valid Clerk
session token as ``Authorization: Bearer <token>``. We verify the token
ourselves against Clerk's public JWKS — no Clerk backend SDK or secret key
is needed just to authenticate a request; the secret key is only for
backend-initiated calls to Clerk's own API (not used here).

Two roles exist:
  - "operator": any signed-in user. Can use the lead dashboard + approvals.
  - "admin":    a signed-in user whose Clerk user ID is listed in
                CLERK_ADMIN_USER_IDS. Required for the Phase 3 config panel.

Usage:
    from app.core.auth import CurrentUser, get_current_user, require_admin

    @router.get("/whoami")
    async def whoami(user: CurrentUser = Depends(get_current_user)) -> dict:
        return user.model_dump()
"""

from __future__ import annotations

from functools import lru_cache
from typing import Optional

import jwt
from fastapi import Header
from jwt import PyJWKClient
from pydantic import BaseModel

from app.core.config import settings
from app.core.exceptions import AuthenticationError, AuthorizationError
from app.core.logging_config import get_logger

logger = get_logger(__name__)


class CurrentUser(BaseModel):
    """The verified identity making the current request."""

    user_id: str
    email: Optional[str] = None
    role: str  # "admin" | "operator"

    @property
    def display_name(self) -> str:
        return self.email or self.user_id


@lru_cache
def _jwk_client() -> PyJWKClient:
    """A single cached JWKS client (fetches + caches Clerk's public keys)."""
    settings.require_clerk_config()
    return PyJWKClient(settings.CLERK_JWKS_URL, cache_keys=True)


def _decode(token: str) -> dict:
    try:
        signing_key = _jwk_client().get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            issuer=settings.CLERK_ISSUER,
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.PyJWTError as exc:
        logger.warning("Token verification failed: %s", exc)
        raise AuthenticationError("Invalid or expired session token.") from exc


def _role_for(user_id: str) -> str:
    return "admin" if user_id in settings.clerk_admin_user_ids else "operator"


async def get_current_user(authorization: Optional[str] = Header(default=None)) -> CurrentUser:
    """FastAPI dependency: verify the bearer token, return the caller's identity.

    Raises AuthenticationError (401) if the header is missing/malformed or the
    token fails verification.
    """
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AuthenticationError("Missing or malformed Authorization header.")

    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise AuthenticationError("Missing bearer token.")

    claims = _decode(token)
    user_id = claims["sub"]
    email = claims.get("email") or (claims.get("email_addresses") or [None])[0]

    return CurrentUser(user_id=user_id, email=email, role=_role_for(user_id))


async def require_admin(authorization: Optional[str] = Header(default=None)) -> CurrentUser:
    """FastAPI dependency: like get_current_user, but requires the admin role.

    Raises AuthorizationError (403) if the caller is authenticated but not an
    admin — distinct from AuthenticationError so the frontend can tell "log in"
    apart from "you're logged in but not allowed here".
    """
    user = await get_current_user(authorization)
    if user.role != "admin":
        raise AuthorizationError("This action requires an admin role.")
    return user
