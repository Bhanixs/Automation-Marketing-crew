"""
WhatsApp sender via Gupshup's classic Enterprise API.

Confirmed live against Cravent's production Gupshup app 2026-08-16 — a real
message was submitted and delivered. Note this is a *different* API from
Gupshup's newer Partner v3 API (partner.gupshup.io) despite using the same
API key: classic endpoint, form-urlencoded body, header name "apikey" (not
Authorization). The Partner v3 API kept rejecting every request with a
generic "review parameters" error for reasons never fully diagnosed — this
classic endpoint is what Gupshup's own account-scoped Sandbox test panel
generates, so it's the one confirmed to actually work for this account.

Mirrors email_sender.py's contract: raises ConfigurationError if unset,
raises on send failure (never silently swallowed) — a WhatsApp send failure
needs to be visible to whoever approved it.
"""

from __future__ import annotations

import json

import httpx

from app.core.config import settings
from app.core.exceptions import ConfigurationError
from app.core.logging_config import get_logger

logger = get_logger(__name__)

_URL = "https://api.gupshup.io/wa/api/v1/msg"
_TIMEOUT = httpx.Timeout(15.0)


def send_whatsapp_text(*, to_number: str, body: str) -> dict:
    """Send a plain-text WhatsApp message. Raises on missing config or failure.

    ``to_number`` must be in E.164-without-plus format (e.g. "918073946496").
    Note: WhatsApp only allows freeform text within a 24-hour window after the
    recipient last messaged in; outside that window, use an approved template
    instead (not yet implemented here — see Phase 4 plan).
    """
    try:
        settings.require_gupshup()
    except RuntimeError as exc:
        raise ConfigurationError(str(exc)) from exc

    data = {
        "channel": "whatsapp",
        "source": settings.GUPSHUP_SOURCE_NUMBER,
        "destination": to_number,
        "message": json.dumps({"type": "text", "text": body}),
        "src.name": "cravent",
    }
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "apikey": settings.GUPSHUP_API_KEY,
    }

    with httpx.Client(timeout=_TIMEOUT) as client:
        res = client.post(_URL, data=data, headers=headers)

    if res.status_code >= 400:
        logger.error("WhatsApp send to %s failed (%d): %s", to_number, res.status_code, res.text)
        # A real send/runtime failure (e.g. outside the 24h session window),
        # not a config problem — matches email_sender.py letting the real
        # transport error propagate rather than wrapping it as ConfigurationError.
        raise RuntimeError(f"WhatsApp send failed ({res.status_code}): {res.text[:300]}")

    result = res.json() if res.content else {}
    if result.get("status") != "submitted":
        logger.error("WhatsApp send to %s not submitted: %s", to_number, result)
        raise RuntimeError(f"WhatsApp send not submitted: {result}")

    logger.info("WhatsApp message sent to %s (messageId=%s)", to_number, result.get("messageId"))
    return result


def send_whatsapp_buttons(*, to_number: str, body: str, options: list[str], header: str = "Cravent") -> dict:
    """Send a WhatsApp interactive quick_reply (button) message.

    Confirmed live against Cravent's production Gupshup app 2026-08-16 — a
    real quick_reply message was submitted successfully using this exact
    schema. WhatsApp limits interactive button messages to 3 options; more
    than that needs a "list" message type instead (not implemented here).
    """
    if len(options) > 3:
        raise ValueError("WhatsApp button messages support at most 3 options.")

    try:
        settings.require_gupshup()
    except RuntimeError as exc:
        raise ConfigurationError(str(exc)) from exc

    message = {
        "type": "quick_reply",
        "content": {"type": "text", "header": header, "text": body},
        "options": [{"type": "text", "title": opt} for opt in options],
    }
    data = {
        "channel": "whatsapp",
        "source": settings.GUPSHUP_SOURCE_NUMBER,
        "destination": to_number,
        "message": json.dumps(message),
        "src.name": "cravent",
    }
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "apikey": settings.GUPSHUP_API_KEY,
    }

    with httpx.Client(timeout=_TIMEOUT) as client:
        res = client.post(_URL, data=data, headers=headers)

    if res.status_code >= 400:
        logger.error("WhatsApp buttons to %s failed (%d): %s", to_number, res.status_code, res.text)
        raise RuntimeError(f"WhatsApp buttons send failed ({res.status_code}): {res.text[:300]}")

    result = res.json() if res.content else {}
    if result.get("status") != "submitted":
        raise RuntimeError(f"WhatsApp buttons send not submitted: {result}")

    logger.info("WhatsApp buttons sent to %s (messageId=%s)", to_number, result.get("messageId"))
    return result
