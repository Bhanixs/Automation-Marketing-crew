"""
WhatsApp sender via Meta's WhatsApp Cloud API (direct, no BSP).

Switched from Gupshup 2026-08-19: the Gupshup Partner API kept rejecting
requests with an undiagnosable "review parameters" error, and the classic
Enterprise API worked but added a third-party dependency and its own account
restrictions. A second, healthy, ad-spending Meta Business Portfolio became
available, making direct Cloud API integration viable — no BSP, no extra fees,
Meta's own documented API.

Auth: Bearer token from a permanent System User (Business Settings > System
Users), scoped to whatsapp_business_messaging + whatsapp_business_management
on the WhatsApp Business Account asset. Endpoint is per-phone-number:
graph.facebook.com/{version}/{PHONE_NUMBER_ID}/messages.

Mirrors email_sender.py's contract: raises ConfigurationError if unset,
raises on send failure (never silently swallowed) — a WhatsApp send failure
needs to be visible to whoever approved it.
"""

from __future__ import annotations

import httpx

from app.core.config import settings
from app.core.exceptions import ConfigurationError
from app.core.logging_config import get_logger

logger = get_logger(__name__)

_TIMEOUT = httpx.Timeout(15.0)


def _messages_url() -> str:
    return (
        f"https://graph.facebook.com/{settings.META_GRAPH_API_VERSION}/"
        f"{settings.META_WHATSAPP_PHONE_NUMBER_ID}/messages"
    )


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {settings.META_WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }


def _post(payload: dict) -> dict:
    with httpx.Client(timeout=_TIMEOUT) as client:
        res = client.post(_messages_url(), json=payload, headers=_headers())

    if res.status_code >= 400:
        logger.error("WhatsApp send to %s failed (%d): %s", payload.get("to"), res.status_code, res.text)
        raise RuntimeError(f"WhatsApp send failed ({res.status_code}): {res.text[:300]}")

    result = res.json() if res.content else {}
    message_id = (result.get("messages") or [{}])[0].get("id")
    if not message_id:
        logger.error("WhatsApp send to %s had no message id: %s", payload.get("to"), result)
        raise RuntimeError(f"WhatsApp send did not return a message id: {result}")

    logger.info("WhatsApp message sent to %s (messageId=%s)", payload.get("to"), message_id)
    return result


def send_whatsapp_text(*, to_number: str, body: str) -> dict:
    """Send a plain-text WhatsApp message. Raises on missing config or failure.

    ``to_number`` must be in E.164-without-plus format (e.g. "918073946496").
    Note: WhatsApp only allows freeform text within a 24-hour window after the
    recipient last messaged in; outside that window, use an approved template
    instead (not yet implemented here — see Phase 4.3).
    """
    try:
        settings.require_meta_whatsapp()
    except RuntimeError as exc:
        raise ConfigurationError(str(exc)) from exc

    payload = {
        "messaging_product": "whatsapp",
        "to": to_number,
        "type": "text",
        "text": {"body": body},
    }
    return _post(payload)


def send_whatsapp_buttons(*, to_number: str, body: str, options: list[str], header: str = "Cravent") -> dict:
    """Send a WhatsApp interactive reply-button message.

    WhatsApp limits interactive button messages to 3 options; more than that
    needs a "list" message type instead (not implemented here). Each button
    needs a stable id — the option's own text, lowercased, since the funnel
    matches replies back against the option title anyway.
    """
    if len(options) > 3:
        raise ValueError("WhatsApp button messages support at most 3 options.")

    try:
        settings.require_meta_whatsapp()
    except RuntimeError as exc:
        raise ConfigurationError(str(exc)) from exc

    payload = {
        "messaging_product": "whatsapp",
        "to": to_number,
        "type": "interactive",
        "interactive": {
            "type": "button",
            "header": {"type": "text", "text": header},
            "body": {"text": body},
            "action": {
                "buttons": [
                    {"type": "reply", "reply": {"id": opt.strip().lower(), "title": opt}}
                    for opt in options
                ]
            },
        },
    }
    return _post(payload)
