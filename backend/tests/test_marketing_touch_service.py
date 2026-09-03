"""
Phase 7.3: MarketingTouchService. Mocks both repositories — no real DB.
"""

from __future__ import annotations

from unittest.mock import AsyncMock

from app.schemas.common import ServiceVertical
from app.schemas.lead import (
    BusinessInfo,
    ContactInfo,
    Lead,
    LeadInterest,
    LeadPriority,
    LeadQualificationResult,
    LeadSource,
)
from app.schemas.marketing_content import EngagementEventType
from app.services.marketing_touch_service import MarketingTouchService


def _lead(**overrides) -> Lead:
    defaults = dict(
        id="lead1",
        contact_info=ContactInfo(full_name="Test Contact"),
        business_info=BusinessInfo(company_name="Test Co"),
        lead_source=LeadSource.WEBSITE_FORM,
        interest=LeadInterest(),
        marketing_touch_count=0,
        qualification=LeadQualificationResult(
            is_qualified=True, priority=LeadPriority.MEDIUM,
            recommended_vertical=ServiceVertical.MARKETING, icp_match_score=0.5,
            confidence_score=0.8, confidence_notes="test", qualification_notes="test",
        ),
    )
    defaults.update(overrides)
    return Lead(**defaults)


async def test_record_touch_without_lead_id_does_not_touch_lead_repo():
    touch_repo, lead_repo = AsyncMock(), AsyncMock()
    touch_repo.create.side_effect = lambda t: t

    service = MarketingTouchService(touch_repo=touch_repo, lead_repo=lead_repo)
    result = await service.record_touch(
        content_id="content1", prospect_identifier="anon-visitor-1",
        event_type=EngagementEventType.CLICK,
    )

    assert result.lead_id is None
    touch_repo.create.assert_awaited_once()
    lead_repo.get.assert_not_called()


async def test_record_touch_with_lead_id_increments_count_and_rescoring():
    touch_repo, lead_repo = AsyncMock(), AsyncMock()
    touch_repo.create.side_effect = lambda t: t
    lead_repo.get.return_value = _lead(marketing_touch_count=0)

    service = MarketingTouchService(touch_repo=touch_repo, lead_repo=lead_repo)
    result = await service.record_touch(
        content_id="content1", prospect_identifier="jane@example.com",
        event_type=EngagementEventType.CLICK, lead_id="lead1",
    )

    assert result.lead_id == "lead1"
    lead_repo.get.assert_awaited_once_with("lead1")
    lead_repo.update.assert_awaited_once()
    args, _ = lead_repo.update.call_args
    assert args[0] == "lead1"
    assert args[1]["marketing_touch_count"] == 1
    assert "qualification.icp_match_score" in args[1]


async def test_record_touch_with_unknown_lead_id_skips_rescoring_gracefully():
    touch_repo, lead_repo = AsyncMock(), AsyncMock()
    touch_repo.create.side_effect = lambda t: t
    lead_repo.get.return_value = None

    service = MarketingTouchService(touch_repo=touch_repo, lead_repo=lead_repo)
    result = await service.record_touch(
        content_id="content1", prospect_identifier="jane@example.com",
        event_type=EngagementEventType.CLICK, lead_id="missing-lead",
    )

    assert result.lead_id == "missing-lead"
    lead_repo.update.assert_not_called()
