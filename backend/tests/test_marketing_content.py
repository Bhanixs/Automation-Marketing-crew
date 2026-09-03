"""
Phase 7.1: Marketing Content Agent + service. Mocks the agent and all
repositories — no real LLM call, no real DB.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.core.exceptions import NotFoundError, ValidationError
from app.schemas.marketing_content import (
    ContentPlatform,
    ContentPurpose,
    MarketingContentAIContent,
    MarketingContentDraft,
    MarketingContentStatus,
)
from app.schemas.common import ServiceVertical
from app.services.marketing_content_service import MarketingContentService


def _ai_content(**overrides) -> MarketingContentAIContent:
    defaults = dict(
        headline="Why most SEO advice is wrong for local service businesses",
        body="Most SEO guides are written for e-commerce, not local service "
             "businesses...",
        hashtags=["#SEO", "#LocalBusiness", "#Marketing"],
        suggested_cta="Book a free 20-minute audit call.",
        confidence_score=0.8,
        confidence_notes="Standard thought-leadership angle, no company-specific data.",
    )
    defaults.update(overrides)
    return MarketingContentAIContent(**defaults)


def _draft(**overrides) -> MarketingContentDraft:
    defaults = dict(
        id="draft1",
        platform=ContentPlatform.LINKEDIN,
        purpose=ContentPurpose.THOUGHT_LEADERSHIP,
        vertical=ServiceVertical.MARKETING,
        headline="Why most SEO advice is wrong for local service businesses",
        body="Most SEO guides...",
        hashtags=["#SEO"],
        status=MarketingContentStatus.DRAFT,
        confidence_score=0.8,
        confidence_notes="ok",
    )
    defaults.update(overrides)
    return MarketingContentDraft(**defaults)


async def test_generate_persists_draft_and_logs_activity():
    content_repo, activity_repo = AsyncMock(), AsyncMock()
    content_repo.create.side_effect = lambda draft: draft

    service = MarketingContentService(content_repo=content_repo, activity_repo=activity_repo)
    with patch.object(service.agent, "draft", return_value=_ai_content()):
        draft = await service.generate(
            platform=ContentPlatform.LINKEDIN,
            purpose=ContentPurpose.THOUGHT_LEADERSHIP,
            vertical=ServiceVertical.MARKETING,
        )

    assert draft.status == MarketingContentStatus.DRAFT.value
    assert draft.headline == _ai_content().headline
    content_repo.create.assert_awaited_once()
    activity_repo.log.assert_awaited_once()


async def test_approve_transitions_draft_to_approved():
    content_repo, activity_repo = AsyncMock(), AsyncMock()
    content_repo.get.return_value = _draft()
    content_repo.update_status.return_value = _draft(status=MarketingContentStatus.APPROVED)

    service = MarketingContentService(content_repo=content_repo, activity_repo=activity_repo)
    result = await service.approve("draft1", actioned_by="CEO")

    assert result.status == MarketingContentStatus.APPROVED.value
    content_repo.update_status.assert_awaited_once()
    args, kwargs = content_repo.update_status.call_args
    assert args[0] == "draft1"
    assert args[1] == MarketingContentStatus.APPROVED
    assert kwargs["approved_by"] == "CEO"


async def test_approve_publishes_via_postiz_when_configured():
    content_repo, activity_repo = AsyncMock(), AsyncMock()
    content_repo.get.return_value = _draft()
    content_repo.update_status.side_effect = [
        _draft(status=MarketingContentStatus.APPROVED),
        _draft(status=MarketingContentStatus.PUBLISHED, external_post_id="post123"),
    ]

    service = MarketingContentService(content_repo=content_repo, activity_repo=activity_repo)
    with patch("app.services.marketing_content_service.settings") as mock_settings, \
         patch("app.services.marketing_content_service.postiz_client") as mock_postiz:
        mock_settings.POSTIZ_LINKEDIN_INTEGRATION_ID = "integration-id"
        mock_postiz.is_configured.return_value = True
        mock_postiz.supports_platform.return_value = True
        mock_postiz.publish_now = AsyncMock(return_value="post123")

        result = await service.approve("draft1", actioned_by="CEO")

    assert result.status == MarketingContentStatus.PUBLISHED.value
    assert content_repo.update_status.await_count == 2
    mock_postiz.publish_now.assert_awaited_once()


async def test_approve_stays_approved_when_postiz_not_configured():
    content_repo, activity_repo = AsyncMock(), AsyncMock()
    content_repo.get.return_value = _draft()
    content_repo.update_status.return_value = _draft(status=MarketingContentStatus.APPROVED)

    service = MarketingContentService(content_repo=content_repo, activity_repo=activity_repo)
    with patch("app.services.marketing_content_service.postiz_client") as mock_postiz:
        mock_postiz.is_configured.return_value = False
        result = await service.approve("draft1", actioned_by="CEO")

    assert result.status == MarketingContentStatus.APPROVED.value
    assert content_repo.update_status.await_count == 1


async def test_approve_rejects_non_draft_status():
    content_repo, activity_repo = AsyncMock(), AsyncMock()
    content_repo.get.return_value = _draft(status=MarketingContentStatus.APPROVED)

    service = MarketingContentService(content_repo=content_repo, activity_repo=activity_repo)
    with pytest.raises(ValidationError):
        await service.approve("draft1", actioned_by="CEO")


async def test_reject_records_reason():
    content_repo, activity_repo = AsyncMock(), AsyncMock()
    content_repo.get.return_value = _draft()
    content_repo.update_status.return_value = _draft(
        status=MarketingContentStatus.REJECTED, rejection_reason="off-brand"
    )

    service = MarketingContentService(content_repo=content_repo, activity_repo=activity_repo)
    result = await service.reject("draft1", actioned_by="CEO", reason="off-brand")

    assert result.status == MarketingContentStatus.REJECTED.value
    content_repo.update_status.assert_awaited_once_with(
        "draft1", MarketingContentStatus.REJECTED, rejection_reason="off-brand"
    )


async def test_get_raises_not_found_for_missing_draft():
    content_repo, activity_repo = AsyncMock(), AsyncMock()
    content_repo.get.return_value = None

    service = MarketingContentService(content_repo=content_repo, activity_repo=activity_repo)
    with pytest.raises(NotFoundError):
        await service.get("missing")


async def test_list_drafts_by_status_uses_repository_filter():
    content_repo, activity_repo = AsyncMock(), AsyncMock()
    content_repo.list_by_status.return_value = [_draft()]

    service = MarketingContentService(content_repo=content_repo, activity_repo=activity_repo)
    results = await service.list_drafts(status=MarketingContentStatus.DRAFT)

    assert len(results) == 1
    content_repo.list_by_status.assert_awaited_once_with(
        MarketingContentStatus.DRAFT, limit=50
    )
