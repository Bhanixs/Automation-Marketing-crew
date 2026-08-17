"""
Email sender — sends a single email via Resend's HTTP API.

Switched from raw SMTP (Errno 101, "Network is unreachable" — Railway blocks
outbound SMTP ports 25/587 by default, a common PaaS anti-abuse restriction)
to Resend, which sends over plain HTTPS and isn't affected by that block.
Confirmed live 2026-08-17 after the SMTP path failed silently in production.

Sending is gated by ``settings.EMAIL_SENDING_ENABLED`` and requires
``RESEND_API_KEY``. Runs synchronously; callers use ``asyncio.to_thread``.
"""

from __future__ import annotations

from typing import Optional

import httpx

from app.core.config import settings
from app.core.exceptions import ConfigurationError
from app.core.logging_config import get_logger

logger = get_logger(__name__)

_URL = "https://api.resend.com/emails"
_TIMEOUT = httpx.Timeout(15.0)


def send_email(
    *,
    to_address: str,
    subject: str,
    text_body: str,
    html_body: Optional[str] = None,
) -> None:
    """Send one email via Resend. Raises ConfigurationError if unset,
    raises RuntimeError on a real send failure (never silently swallowed).
    """
    try:
        settings.require_resend()
    except RuntimeError as exc:
        raise ConfigurationError(str(exc)) from exc

    payload = {
        "from": f"{settings.EMAIL_FROM_NAME} <{settings.RESEND_FROM_EMAIL}>",
        "to": [to_address],
        "subject": subject,
        "text": text_body,
    }
    if html_body:
        payload["html"] = html_body

    headers = {
        "Authorization": f"Bearer {settings.RESEND_API_KEY}",
        "Content-Type": "application/json",
    }

    with httpx.Client(timeout=_TIMEOUT) as client:
        res = client.post(_URL, json=payload, headers=headers)

    if res.status_code >= 400:
        logger.error("Email send to %s failed (%d): %s", to_address, res.status_code, res.text)
        raise RuntimeError(f"Email send failed ({res.status_code}): {res.text[:300]}")

    logger.info("Email sent to %s (subject=%s)", to_address, subject)
