"""
GET /me — returns the caller's verified identity.

Mainly exists so a real person can log in once, see their own Clerk user_id,
and paste it into CLERK_ADMIN_USER_IDS in .env to bootstrap the first admin
(there's no other user to grant that role, so this has to be a manual step).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.auth import CurrentUser, get_current_user

router = APIRouter()


@router.get("", summary="Get the current authenticated user's identity + role")
async def whoami(user: CurrentUser = Depends(get_current_user)) -> dict:
    return user.model_dump()
