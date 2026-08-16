"""
Thin REST client for the self-hosted Twenty CRM instance.

Every method returns ``None`` on failure instead of raising — Twenty being
down, slow, or misconfigured must never block Cravent's own lead pipeline
(see services/twenty_sync_service.py, which is the only caller). Failures are
logged so they're visible in the activity trail, but they're never fatal.
"""

from __future__ import annotations

from typing import Any, Optional

import httpx

from app.core.config import settings
from app.core.logging_config import get_logger

logger = get_logger(__name__)

_TIMEOUT = httpx.Timeout(10.0)


def is_configured() -> bool:
    return bool(settings.TWENTY_API_URL and settings.TWENTY_API_KEY)


def _headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {settings.TWENTY_API_KEY}",
        "Content-Type": "application/json",
    }


async def _request(method: str, path: str, *, json: Optional[dict] = None) -> Optional[dict]:
    if not is_configured():
        return None
    url = f"{settings.TWENTY_API_URL.rstrip('/')}{path}"
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            res = await client.request(method, url, headers=_headers(), json=json)
        if res.status_code >= 400:
            logger.warning("Twenty API %s %s -> %d: %s", method, path, res.status_code, res.text[:300])
            return None
        return res.json() if res.content else {}
    except httpx.HTTPError as exc:
        logger.warning("Twenty API %s %s failed: %s", method, path, exc)
        return None


async def create_company(payload: dict[str, Any]) -> Optional[str]:
    """Create a Company record; returns its Twenty id, or None on failure."""
    res = await _request("POST", "/rest/companies", json=payload)
    return res.get("data", {}).get("createCompany", {}).get("id") if res else None


async def update_company(company_id: str, payload: dict[str, Any]) -> bool:
    res = await _request("PATCH", f"/rest/companies/{company_id}", json=payload)
    return res is not None


async def create_person(payload: dict[str, Any]) -> Optional[str]:
    res = await _request("POST", "/rest/people", json=payload)
    return res.get("data", {}).get("createPerson", {}).get("id") if res else None


async def update_person(person_id: str, payload: dict[str, Any]) -> bool:
    res = await _request("PATCH", f"/rest/people/{person_id}", json=payload)
    return res is not None


async def create_opportunity(payload: dict[str, Any]) -> Optional[str]:
    res = await _request("POST", "/rest/opportunities", json=payload)
    return res.get("data", {}).get("createOpportunity", {}).get("id") if res else None


async def update_opportunity(opportunity_id: str, payload: dict[str, Any]) -> bool:
    res = await _request("PATCH", f"/rest/opportunities/{opportunity_id}", json=payload)
    return res is not None
