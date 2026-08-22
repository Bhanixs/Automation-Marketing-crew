"""
Inbound webhooks from external services. NOT behind Clerk auth (external
services can't hold a session) — mounted directly in main.py, outside
api_router.

  GET  /webhooks/whatsapp — Meta's one-time subscription verification
                             handshake (hub.challenge echo)
  POST /webhooks/whatsapp — Meta WhatsApp Cloud API inbound payload,
                             authenticated via X-Hub-Signature-256 (HMAC-SHA256
                             over the raw body, keyed with META_APP_SECRET) —
                             Meta's webhook config has no custom-header option,
                             so this replaces the old Gupshup shared-secret
                             header check.

WhatsApp qualification funnel (Phase 4.4): a fresh inbound message from an
unknown number, if it's just a bare opener ("hi"), gets a 2-step button
funnel (vertical -> timeline) instead of going straight to the LLM. A
substantive first message, or free text typed at ANY point instead of
tapping a button, always escapes straight to the existing LLM qualification
path — buttons are a shortcut into the same scoring, never a cage.
"""

from __future__ import annotations

import hashlib
import hmac
import re
from typing import Optional

from fastapi import APIRouter, Header, Request, status
from fastapi.responses import PlainTextResponse

from app.core.config import settings
from app.core.logging_config import get_logger
from app.database.repositories import ActivityLogRepository, LeadRepository
from app.schemas.approval import ActivityEventType
from app.schemas.lead import (
    BusinessInfo,
    ContactInfo,
    GrowthChallenge,
    Lead,
    LeadCreate,
    LeadPriority,
    LeadSource,
    WhatsAppFunnelStep,
)
from app.services.lead_service import LeadService
from app.utils.validators import normalize_indian_phone
from app.utils.whatsapp_client import send_whatsapp_buttons, send_whatsapp_text

logger = get_logger(__name__)
router = APIRouter()

# --- Funnel copy -------------------------------------------------------------
_VERTICAL_OPTIONS = ["Branding", "Marketing", "Strategy/Tech"]
_VERTICAL_MAP = {
    "branding": GrowthChallenge.BRANDING_POSITIONING,
    "marketing": GrowthChallenge.MARKETING_SEO_SOCIAL,
    "strategy/tech": GrowthChallenge.BUSINESS_STRATEGY_PITCH,
}
_TIMELINE_OPTIONS = ["Right away", "Next few months", "Just exploring"]
_TIMELINE_MAP = {
    "right away": "immediate",
    "next few months": "3_months",
    "just exploring": "6_months_plus",
}
_CALL_OPTIONS = ["Yes, call me", "Continue on WhatsApp"]

_GREETING_RE = re.compile(r"^(hi+|hey+|hello+|yo+|hii+|sup|good\s?(morning|afternoon|evening))[!.\s]*$", re.I)
_MIN_SUBSTANTIVE_LEN = 20


_STEP_OPTIONS = {
    WhatsAppFunnelStep.AWAITING_VERTICAL: _VERTICAL_OPTIONS,
    WhatsAppFunnelStep.AWAITING_TIMELINE: _TIMELINE_OPTIONS,
    WhatsAppFunnelStep.AWAITING_CALL_CONFIRM: _CALL_OPTIONS,
}


def _matches_current_step_option(step: Optional["WhatsAppFunnelStep"], text: str) -> Optional[str]:
    """If typed text matches one of the current step's option titles
    (case-insensitive), return the canonical title — WhatsApp quick_reply
    taps arrive back as plain text containing the button's title, not as a
    distinct "interactive"/"button" message type (confirmed live 2026-08-16;
    the two defensive shapes in _extract_inbound never actually fire for this
    account). Without this, every real button tap would be misread as free
    text and silently escape to the LLM instead of advancing the funnel.
    """
    if step is None:
        return None
    for option in _STEP_OPTIONS.get(step, []):
        if option.strip().lower() == text.strip().lower():
            return option
    return None


def _is_minimal_opener(text: str) -> bool:
    """Heuristic: is this just a bare greeting, or real content worth an LLM
    read? Deliberately cheap (no LLM call) — false positives just mean we
    show buttons unnecessarily, which is a minor UX cost, not a bad outcome.
    """
    stripped = text.strip()
    if not stripped:
        return True
    if _GREETING_RE.match(stripped):
        return True
    return len(stripped) < _MIN_SUBSTANTIVE_LEN


def _extract_inbound(payload: dict) -> Optional[dict]:
    """Pull the first inbound event out of a Meta-format (v3) webhook payload.

    Returns a dict with "from", "name", and either "text" (free text) or
    "button_title" (a tapped quick-reply option) — or None for non-message
    events (status updates, etc.), which are ack'd with 200 and ignored.

    Button-tap replies aren't yet confirmed live (can't tap a real phone's
    button remotely) — both plausible Meta payload shapes are handled
    defensively; whichever one doesn't fire in practice can be dropped later.
    """
    try:
        entry = payload["entry"][0]
        value = entry["changes"][0]["value"]
        messages = value.get("messages")
        if not messages:
            return None
        message = messages[0]
        contacts = value.get("contacts") or [{}]
        profile_name = contacts[0].get("profile", {}).get("name")
        base = {"from": message.get("from"), "name": profile_name}

        msg_type = message.get("type")
        if msg_type == "interactive":
            button_reply = message.get("interactive", {}).get("button_reply", {})
            if button_reply.get("title"):
                return {**base, "button_title": button_reply["title"]}
        if msg_type == "button":
            button_text = message.get("button", {}).get("text")
            if button_text:
                return {**base, "button_title": button_text}

        return {**base, "text": message.get("text", {}).get("body", "")}
    except (KeyError, IndexError, TypeError):
        return None


def _safe_send_buttons(phone: str, body: str, options: list[str]) -> None:
    """Send buttons, respecting the WHATSAPP_SENDING_ENABLED kill switch —
    same convention as EMAIL_SENDING_ENABLED. In dev/testing this is off by
    default so funnel logic can be exercised without spamming a real phone.
    """
    if not settings.WHATSAPP_SENDING_ENABLED:
        logger.info("WHATSAPP_SENDING_ENABLED is off — skipping send to %s: %r", phone, body)
        return
    send_whatsapp_buttons(to_number=phone.lstrip("+"), body=body, options=options)


def _safe_send_text(phone: str, body: str) -> None:
    if not settings.WHATSAPP_SENDING_ENABLED:
        logger.info("WHATSAPP_SENDING_ENABLED is off — skipping send to %s: %r", phone, body)
        return
    send_whatsapp_text(to_number=phone.lstrip("+"), body=body)


async def _send_vertical_buttons(phone: str) -> None:
    _safe_send_buttons(phone, "Thanks for reaching out to Cravent! 👋 What are you looking to grow?", _VERTICAL_OPTIONS)


async def _send_timeline_buttons(phone: str) -> None:
    _safe_send_buttons(phone, "Got it! When are you looking to get started?", _TIMELINE_OPTIONS)


async def _send_call_offer(phone: str) -> None:
    _safe_send_buttons(
        phone, "This sounds like exactly what we help with — want us to give you a call?", _CALL_OPTIONS,
    )


@router.get("/whatsapp", response_model=None, summary="Meta webhook subscription verification handshake")
async def whatsapp_webhook_verify(request: Request) -> PlainTextResponse:
    """Meta calls this once (and whenever you re-verify) with hub.mode=subscribe,
    hub.verify_token, and hub.challenge — echo the challenge back as plain text
    if the verify token matches, or the subscription is rejected.
    """
    params = request.query_params
    if (
        params.get("hub.mode") == "subscribe"
        and settings.WHATSAPP_WEBHOOK_VERIFY_TOKEN
        and params.get("hub.verify_token") == settings.WHATSAPP_WEBHOOK_VERIFY_TOKEN
    ):
        return PlainTextResponse(params.get("hub.challenge", ""))
    logger.warning("WhatsApp webhook verification failed: %s", dict(params))
    return PlainTextResponse("Forbidden", status_code=status.HTTP_403_FORBIDDEN)


def _verify_meta_signature(raw_body: bytes, signature_header: Optional[str]) -> bool:
    """Verify X-Hub-Signature-256: HMAC-SHA256 of the raw body, keyed with the
    Meta App Secret, hex-encoded and prefixed "sha256=". If META_APP_SECRET
    isn't configured, verification is skipped (dev/local convenience) — set
    it in production or inbound webhooks are unauthenticated.
    """
    if not settings.META_APP_SECRET:
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(
        settings.META_APP_SECRET.encode(), raw_body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header[len("sha256="):])


@router.post("/whatsapp", status_code=status.HTTP_200_OK, summary="Meta WhatsApp Cloud API inbound webhook")
async def whatsapp_webhook(
    request: Request,
    x_hub_signature_256: Optional[str] = Header(default=None),
) -> dict:
    # Webhooks must always return 200 quickly, even on a rejected/malformed
    # payload — returning an error status makes Meta retry-storm.
    raw_body = await request.body()
    if not _verify_meta_signature(raw_body, x_hub_signature_256):
        logger.warning("WhatsApp webhook: bad/missing X-Hub-Signature-256")
        return {"status": "ignored"}

    try:
        payload = await request.json()
    except Exception:  # noqa: BLE001 - malformed body, ack and drop
        return {"status": "ignored"}

    logger.info("WhatsApp webhook RAW payload: %s", str(payload)[:2000])

    event = _extract_inbound(payload)
    logger.info("WhatsApp webhook PARSED event: %s", event)
    if event is None or not event.get("from"):
        return {"status": "ignored"}

    phone = normalize_indian_phone(event["from"])
    lead_repo = LeadRepository()
    activity_repo = ActivityLogRepository()
    service = LeadService(lead_repo=lead_repo, activity_repo=activity_repo)
    existing = await lead_repo.get_by_whatsapp_number(phone)

    try:
        if existing is None:
            await _handle_new_contact(phone, event, service, lead_repo)
        elif existing.whatsapp_funnel_step and "button_title" in event:
            await _handle_funnel_reply(existing, event["button_title"], service, lead_repo)
        elif "button_title" in event:
            # A button tap with no active funnel — stale/duplicate, just log.
            await activity_repo.log(
                event_type=ActivityEventType.WHATSAPP_RECEIVED, lead_id=existing.id,
                input_summary=f"Stale button tap from {phone}", output_summary=event["button_title"],
            )
        elif existing.whatsapp_funnel_step and (
            matched := _matches_current_step_option(existing.whatsapp_funnel_step, event.get("text", ""))
        ):
            # Typed text that happens to match a current option — treat as a
            # tap, not free text (see _matches_current_step_option).
            await _handle_funnel_reply(existing, matched, service, lead_repo)
        else:
            # Genuine free text — escapes any active funnel to the LLM path.
            await _handle_free_text(existing, event.get("text", ""), service, lead_repo)
    except Exception as exc:  # noqa: BLE001 - webhook must never 500, log and move on
        logger.error("WhatsApp webhook processing failed for %s: %s", phone, exc)
        return {"status": "error_logged"}

    return {"status": "received"}


async def _handle_new_contact(
    phone: str, event: dict, service: LeadService, lead_repo: LeadRepository,
) -> None:
    text = event.get("text", "")
    if not _is_minimal_opener(text):
        # Substantive first message — skip the funnel, go straight to the
        # existing LLM qualification path (same as the website form).
        payload_in = LeadCreate(
            contact_info=ContactInfo(
                full_name=event.get("name") or phone, phone=phone, whatsapp_number=phone,
                preferred_contact_method="whatsapp",
            ),
            business_info=BusinessInfo(company_name=event.get("name") or "Unknown (WhatsApp)", description=text[:500]),
            lead_source=LeadSource.WHATSAPP,
        )
        await service.create_and_qualify(payload_in)
        return

    # Bare opener — create a lead with no qualification yet, start the funnel.
    lead = Lead(
        contact_info=ContactInfo(
            full_name=event.get("name") or phone, phone=phone, whatsapp_number=phone,
            preferred_contact_method="whatsapp",
        ),
        business_info=BusinessInfo(company_name=event.get("name") or "Unknown (WhatsApp)"),
        lead_source=LeadSource.WHATSAPP,
        whatsapp_funnel_step=WhatsAppFunnelStep.AWAITING_VERTICAL,
    )
    created = await lead_repo.create(lead)
    await service.activity_repo.log(
        event_type=ActivityEventType.LEAD_CREATED, lead_id=created.id,
        input_summary=f"WhatsApp opener from {phone}", output_summary="Funnel started",
    )
    await _send_vertical_buttons(phone)


async def _handle_funnel_reply(
    lead: Lead, button_title: str, service: LeadService, lead_repo: LeadRepository,
) -> None:
    phone = lead.contact_info.whatsapp_number or lead.contact_info.phone
    step = lead.whatsapp_funnel_step
    key = button_title.strip().lower()

    if step == WhatsAppFunnelStep.AWAITING_VERTICAL:
        challenge = _VERTICAL_MAP.get(key)
        if challenge is None:
            return  # unrecognized tap, ignore rather than guess
        await lead_repo.update(lead.id, {
            "interest.growth_challenge": challenge.value,
            "whatsapp_funnel_step": WhatsAppFunnelStep.AWAITING_TIMELINE.value,
        })
        await _send_timeline_buttons(phone)
        return

    if step == WhatsAppFunnelStep.AWAITING_TIMELINE:
        timeline = _TIMELINE_MAP.get(key)
        if timeline is None:
            return
        await lead_repo.update(lead.id, {"interest.timeline": timeline})
        await _route_after_funnel(lead.id, phone, lead_repo)
        return

    if step == WhatsAppFunnelStep.AWAITING_CALL_CONFIRM:
        await lead_repo.update(lead.id, {"whatsapp_funnel_step": None})
        if key == "yes, call me":
            await service.activity_repo.log(
                event_type=ActivityEventType.WHATSAPP_RECEIVED, lead_id=lead.id,
                input_summary="Call requested via WhatsApp funnel", output_summary="Flagged for callback",
            )
            _safe_send_text(phone, "Great — someone from our team will call you shortly!")
        else:
            _safe_send_text(phone, "Sounds good — we'll follow up here on WhatsApp.")
        return


async def _route_after_funnel(lead_id: str, phone: str, lead_repo: LeadRepository) -> None:
    """Score the lead deterministically now that vertical + timeline are
    known, then route by the same bands the rest of the system already uses.
    """
    from app.utils.lead_scoring import compute_lead_score

    lead = await lead_repo.get(lead_id)
    score, priority = compute_lead_score(lead)
    from app.schemas.lead import suggested_vertical_for_challenge

    vertical = suggested_vertical_for_challenge(lead.interest.growth_challenge) if lead.interest.growth_challenge else None

    updates: dict = {
        "qualification": {
            "is_qualified": priority != LeadPriority.LOW,
            "priority": priority.value,
            "recommended_vertical": (vertical.value if vertical else "marketing"),
            "icp_match_score": score,
            "qualification_notes": "Scored from WhatsApp qualification funnel (vertical + timeline taps).",
            "confidence_score": 1.0,
            "confidence_notes": "Deterministic — no LLM inference needed for button-driven answers.",
        },
        "priority": priority.value,
        "assigned_vertical": vertical.value if vertical else None,
    }

    # The funnel deliberately never asks about budget (25 of the scorer's 100
    # points), which caps its realistic max around ~60 — HIGH (>=70) would be
    # structurally unreachable through button taps alone. "Immediate" timeline
    # is itself a strong enough signal to offer a call at MEDIUM too; budget
    # gets vetted on the call, not guessed at in a chat menu.
    wants_call = priority == LeadPriority.HIGH or (
        priority == LeadPriority.MEDIUM and lead.interest.timeline == "immediate"
    )

    if wants_call:
        updates["whatsapp_funnel_step"] = WhatsAppFunnelStep.AWAITING_CALL_CONFIRM.value
        synced = await lead_repo.update(lead_id, updates)
        await _send_call_offer(phone)
    elif priority in (LeadPriority.HIGH, LeadPriority.MEDIUM):
        updates["whatsapp_funnel_step"] = None
        synced = await lead_repo.update(lead_id, updates)
        # Warm: a substantive follow-up goes through the same
        # draft -> CEO-approval -> send flow email uses (Phase 4.2), instead
        # of sending directly — nothing client-facing skips human review.
        await _queue_warm_followup(synced, phone)
    else:
        updates["whatsapp_funnel_step"] = None
        updates["status"] = "disqualified"
        synced = await lead_repo.update(lead_id, updates)
        _safe_send_text(phone, "Thanks for your interest! Feel free to reach out again if your needs change.")

    # The button-tap funnel updates the lead directly via the repository
    # (deterministic, no LLM), which bypasses LeadService's normal
    # qualify-then-sync hook — so Twenty CRM sync has to be triggered
    # explicitly here, or funnel-qualified leads never mirror into Twenty.
    if synced:
        from app.services.twenty_sync_service import sync_lead as sync_lead_to_twenty
        await sync_lead_to_twenty(synced, lead_repo=lead_repo)


async def _handle_free_text(lead: Lead, text: str, service: LeadService, lead_repo: LeadRepository) -> None:
    """Free text at any point — clears any active funnel and hands the
    message to the existing LLM qualification path. Always sends *something*
    back — a silent qualification (the original bug here) leaves the user
    thinking the bot never got their message at all.
    """
    if lead.whatsapp_funnel_step is not None:
        await lead_repo.update(lead.id, {"whatsapp_funnel_step": None})

    existing_description = lead.business_info.description or ""
    combined = f"{existing_description}\n{text}".strip() if existing_description else text
    await lead_repo.update(lead.id, {"business_info.description": combined[:500]})

    refreshed = await lead_repo.get(lead.id)
    qualified = await service.requalify(refreshed)

    phone = lead.contact_info.whatsapp_number or lead.contact_info.phone
    priority = qualified.qualification.priority if qualified.qualification else None
    if priority in (LeadPriority.HIGH, LeadPriority.MEDIUM):
        await _queue_warm_followup(qualified, phone)
    else:
        _safe_send_text(phone, "Thanks for your interest! Feel free to reach out again if your needs change.")


async def _queue_warm_followup(lead: Lead, phone: str) -> None:
    """Draft a substantive follow-up and put it into the same CEO-approval
    queue email drafts use (Phase 4.2) — a warm WhatsApp lead never gets a
    client-facing message sent without human review, matching the email path.
    """
    from app.database.repositories import WhatsAppDraftRepository
    from app.schemas.whatsapp_draft import WhatsAppDraft
    from app.services.approval_service import ApprovalService
    from app.utils.response_time import record_first_draft_response_time

    vertical = lead.assigned_vertical or "your goals"
    body = (
        f"Hi{' ' + lead.contact_info.full_name if lead.contact_info.full_name else ''}! "
        f"Thanks for sharing more about what you're looking to grow with {vertical}. "
        "Our team has reviewed your details and would love to put together next steps "
        "tailored to you — we'll be in touch shortly with more."
    )
    draft_repo = WhatsAppDraftRepository()
    draft = await draft_repo.create(
        WhatsAppDraft(
            lead_id=lead.id, to_number=phone, purpose="warm_funnel_followup", body=body,
        )
    )
    await ApprovalService().submit_whatsapp_message(draft.id)
    await record_first_draft_response_time(lead)
