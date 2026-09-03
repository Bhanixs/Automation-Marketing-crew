"""
Thin REST client for the self-hosted Postiz instance already deployed in the
`ai-crew` Railway project (Phase 7.2 — scheduling and publishing approved
marketing content).

Decision note (2026-09-02): deep research recommended Mixpost over Postiz for
LinkedIn reliability, but Postiz was found already deployed and running in
production with its own Postgres/Redis wired up — reusing it avoids a second
scheduler doing the same job (the exact anti-pattern that led to pausing
Twenty CRM). The LinkedIn OAuth-scope issues research flagged for Postiz are
a real, documented risk to watch for (NotEnoughScopes errors, company-page
provider failures) — see docs/IMPLEMENTATION_PLAN.md Phase 7.2.

``POSTIZ_API_URL`` must be the full base path up to and including
``public/v1`` (e.g. ``https://<your-postiz-domain>/api/public/v1``) — the
exact prefix for a self-hosted instance isn't documented, so it's left
configurable rather than guessed; verify it once by calling
``GET {POSTIZ_API_URL}/integrations`` and confirming a 200.

Every method returns ``None`` on failure instead of raising — Postiz being
down, unconfigured, or misbehaving must never block a content draft from
being approved (see services/marketing_content_service.py, the only caller).
Same fail-open convention as utils/twenty_client.py.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from app.core.config import settings
from app.core.logging_config import get_logger

logger = get_logger(__name__)

_TIMEOUT = httpx.Timeout(15.0)

# Postiz's own `settings.__type` value for each ContentPlatform this app
# publishes to. Only LinkedIn is scoped for now — website blog/SEO landing
# content has no "publish" step here, it's published by editing the site.
_PLATFORM_TO_POSTIZ_TYPE = {
    "linkedin": "linkedin",
}


def is_configured() -> bool:
    return bool(
        settings.POSTIZ_API_URL and settings.POSTIZ_API_KEY and settings.POSTIZ_LINKEDIN_INTEGRATION_ID
    )


def _headers() -> dict[str, str]:
    # Postiz's public API takes the raw key in Authorization, no "Bearer " prefix.
    return {
        "Authorization": settings.POSTIZ_API_KEY,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


async def _request(method: str, path: str, *, json: Optional[dict] = None) -> Optional[dict]:
    if not is_configured():
        return None
    url = f"{settings.POSTIZ_API_URL.rstrip('/')}{path}"
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            res = await client.request(method, url, headers=_headers(), json=json)
        if res.status_code >= 400:
            logger.warning("Postiz API %s %s -> %d: %s", method, path, res.status_code, res.text[:300])
            return None
        return res.json() if res.content else {}
    except httpx.HTTPError as exc:
        logger.warning("Postiz API %s %s failed: %s", method, path, exc)
        return None


def supports_platform(platform: str) -> bool:
    """Whether Postiz publishing is wired for this ContentPlatform value."""
    return platform in _PLATFORM_TO_POSTIZ_TYPE


async def publish_now(*, integration_id: str, platform: str, body: str) -> Optional[str]:
    """Publish a post immediately via Postiz; returns Postiz's post id, or None on failure."""
    postiz_type = _PLATFORM_TO_POSTIZ_TYPE.get(platform)
    if postiz_type is None:
        return None

    payload = {
        "type": "now",
        "date": datetime.now(timezone.utc).isoformat(),
        "posts": [
            {
                "integration": {"id": integration_id},
                "value": [{"content": body, "image": []}],
                "settings": {"__type": postiz_type},
            }
        ],
    }
    res = await _request("POST", "/posts", json=payload)
    return _extract_post_id(res)


def _extract_post_id(res: Optional[dict[str, Any]]) -> Optional[str]:
    if not res:
        return None
    if isinstance(res.get("posts"), list) and res["posts"]:
        return res["posts"][0].get("id")
    return res.get("id") or res.get("data", {}).get("id")
