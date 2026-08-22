"""
Response-time instrumentation: inbound lead -> first draft ready.

Spec target is <90s from an inbound message to a drafted reply. Nothing in
the system measured this before (`Lead.response_time_hours` existed on the
schema but nothing ever wrote to it) — this module is the single place that
computes and records it, called once from each draft-creation path (email,
WhatsApp funnel warm follow-up, WhatsApp free-text follow-up) so the metric
means the same thing regardless of channel.

Only the *first* draft counts as "response time" — re-drafts / follow-ups on
an already-contacted lead don't overwrite it, matching the spec's intent
("how fast did we first respond") rather than "how fast was the latest draft."
"""

from __future__ import annotations

from datetime import datetime, timezone

from app.core.logging_config import get_logger
from app.database.repositories import ActivityLogRepository, LeadRepository
from app.schemas.approval import ActivityEventType
from app.schemas.lead import Lead

logger = get_logger(__name__)

_TARGET_SECONDS = 90


async def record_first_draft_response_time(
    lead: Lead,
    *,
    lead_repo: LeadRepository | None = None,
    activity_repo: ActivityLogRepository | None = None,
    now: datetime | None = None,
) -> None:
    """Record elapsed time from lead creation to this (first) draft, if not
    already recorded. Never raises — a metrics write must not break drafting.
    """
    if lead.response_time_hours is not None:
        return  # already recorded for this lead's first response

    lead_repo = lead_repo or LeadRepository()
    activity_repo = activity_repo or ActivityLogRepository()

    try:
        created_at = lead.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        moment = now or datetime.now(timezone.utc)
        elapsed_seconds = (moment - created_at).total_seconds()
        elapsed_hours = elapsed_seconds / 3600

        await lead_repo.update(lead.id, {"response_time_hours": elapsed_hours})
        await activity_repo.log(
            event_type=ActivityEventType.COMMUNICATION_DRAFTED,
            lead_id=lead.id,
            input_summary="First-response time recorded",
            output_summary=(
                f"{elapsed_seconds:.1f}s "
                f"({'within' if elapsed_seconds <= _TARGET_SECONDS else 'OVER'} "
                f"the {_TARGET_SECONDS}s target)"
            ),
        )
    except Exception as exc:  # noqa: BLE001 - metrics must never break drafting
        logger.warning("Failed to record response time for lead %s: %s", lead.id, exc)
