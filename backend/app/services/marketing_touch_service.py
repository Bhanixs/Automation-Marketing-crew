"""
Marketing touch capture (Phase 7.3) — records a MarketingTouch and, when it's
matched to a known lead, feeds it back into the deterministic scorer
(utils/lead_scoring.py) as an added signal.

Scope note: anonymous-to-lead identity matching (resolving a bare LinkedIn
profile URL or an anonymous website click to a specific Lead) is NOT built —
that needs a real identifier bridge (a lead-magnet email capture, a
UTM-embedded lead id in outbound links) that doesn't exist yet. This service
only updates scoring when the caller already knows which Lead the touch
belongs to; touches without a lead_id are recorded for later analysis but
don't move any score.
"""

from __future__ import annotations

from typing import Optional

from app.core.logging_config import get_logger
from app.database.repositories import LeadRepository, MarketingTouchRepository
from app.schemas.common import utcnow
from app.schemas.marketing_content import EngagementEventType, MarketingTouch
from app.utils.lead_scoring import compute_lead_score

logger = get_logger(__name__)


class MarketingTouchService:
    def __init__(
        self,
        touch_repo: Optional[MarketingTouchRepository] = None,
        lead_repo: Optional[LeadRepository] = None,
    ) -> None:
        self.touch_repo = touch_repo or MarketingTouchRepository()
        self.lead_repo = lead_repo or LeadRepository()

    async def record_touch(
        self,
        *,
        content_id: str,
        prospect_identifier: str,
        event_type: EngagementEventType,
        lead_id: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> MarketingTouch:
        touch = MarketingTouch(
            content_id=content_id,
            lead_id=lead_id,
            prospect_identifier=prospect_identifier,
            event_type=event_type,
            occurred_at=utcnow(),
            notes=notes,
        )
        saved = await self.touch_repo.create(touch)

        if lead_id:
            await self._rescore_lead(lead_id)

        return saved

    async def _rescore_lead(self, lead_id: str) -> None:
        lead = await self.lead_repo.get(lead_id)
        if lead is None:
            logger.warning(
                "Marketing touch matched to unknown lead '%s' — skipping rescore.", lead_id
            )
            return

        lead.marketing_touch_count += 1
        score, priority = compute_lead_score(lead)

        fields: dict = {"marketing_touch_count": lead.marketing_touch_count, "priority": priority}
        if lead.qualification is not None:
            fields["qualification.icp_match_score"] = score
            fields["qualification.priority"] = priority
        await self.lead_repo.update(lead_id, fields)
