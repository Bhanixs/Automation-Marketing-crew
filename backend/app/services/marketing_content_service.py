"""
Marketing content service (Phase 7.1) — drafts outbound content.

The agent writes headline+body+hashtags; this service persists the draft
(status DRAFT — never auto-published) and writes an audit entry. Publishing
is a separate, later step (Phase 7.2, Mixpost) gated behind an explicit
``approve`` call here first — same "no auto-send" principle as email/WhatsApp.
"""

from __future__ import annotations

import asyncio
from typing import Optional

from app.agents.marketing_content_agent import MarketingContentAgent
from app.core.config import settings
from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging_config import get_logger
from app.database.repositories import ActivityLogRepository, MarketingContentRepository
from app.schemas.approval import ActivityEventType
from app.schemas.common import ServiceVertical, utcnow
from app.schemas.marketing_content import (
    ContentPlatform,
    ContentPurpose,
    MarketingContentAIContent,
    MarketingContentDraft,
    MarketingContentStatus,
)
from app.utils import postiz_client

logger = get_logger(__name__)


class MarketingContentService:
    def __init__(
        self,
        content_repo: Optional[MarketingContentRepository] = None,
        activity_repo: Optional[ActivityLogRepository] = None,
    ) -> None:
        self.content_repo = content_repo or MarketingContentRepository()
        self.activity_repo = activity_repo or ActivityLogRepository()
        self.agent = MarketingContentAgent()

    async def generate(
        self,
        *,
        platform: ContentPlatform,
        purpose: ContentPurpose,
        vertical: ServiceVertical,
        topic_hint: Optional[str] = None,
    ) -> MarketingContentDraft:
        """Generate and persist a content draft."""
        content: MarketingContentAIContent = await asyncio.to_thread(
            self.agent.draft, platform, purpose, vertical, topic_hint
        )

        draft = MarketingContentDraft(
            platform=platform,
            purpose=purpose,
            vertical=vertical,
            topic_hint=topic_hint,
            headline=content.headline,
            body=content.body,
            hashtags=content.hashtags,
            suggested_cta=content.suggested_cta,
            status=MarketingContentStatus.DRAFT,
            confidence_score=content.confidence_score,
            confidence_notes=content.confidence_notes,
            generated_at=utcnow(),
        )
        saved = await self.content_repo.create(draft)

        await self.activity_repo.log(
            event_type=ActivityEventType.MARKETING_CONTENT_DRAFTED,
            agent_name=self.agent.name,
            input_summary=f"{platform}/{purpose} for {vertical}",
            output_summary=(
                f"headline='{saved.headline}', confidence={saved.confidence_score}"
            ),
        )
        return saved

    async def get(self, draft_id: str) -> MarketingContentDraft:
        draft = await self.content_repo.get(draft_id)
        if draft is None:
            raise NotFoundError(f"Marketing content draft '{draft_id}' not found.")
        return draft

    async def list_drafts(
        self, *, status: Optional[MarketingContentStatus] = None, limit: int = 50
    ) -> list[MarketingContentDraft]:
        if status is not None:
            return await self.content_repo.list_by_status(status, limit=limit)
        return await self.content_repo.list(limit=limit)

    async def approve(self, draft_id: str, *, actioned_by: str) -> MarketingContentDraft:
        draft = await self.get(draft_id)
        if draft.status != MarketingContentStatus.DRAFT.value:
            raise ValidationError(
                f"Only DRAFT content can be approved (current status: '{draft.status}')."
            )
        updated = await self.content_repo.update_status(
            draft_id, MarketingContentStatus.APPROVED,
            approved_by=actioned_by, approved_at=utcnow(),
        )
        await self.activity_repo.log(
            event_type=ActivityEventType.MARKETING_CONTENT_APPROVED,
            input_summary=f"Content '{draft.headline}'",
            output_summary=f"Approved by {actioned_by}",
        )
        approved = updated or draft

        # Phase 7.2: publish immediately via Postiz (already deployed
        # self-hosted — see docs/IMPLEMENTATION_PLAN.md Phase 7.2), same
        # "approve = the human decision, publish = the mechanical
        # follow-through" split used for email/WhatsApp sends. If Postiz
        # isn't configured or the call fails, the draft simply stays
        # APPROVED (not published) - never fatal, and never silently
        # retried without a human noticing (see logged warning in
        # postiz_client on failure).
        published = await self._publish_via_postiz(approved)
        return published or approved

    async def _publish_via_postiz(
        self, draft: MarketingContentDraft
    ) -> Optional[MarketingContentDraft]:
        if not postiz_client.is_configured() or not postiz_client.supports_platform(draft.platform):
            return None

        body = draft.headline + "\n\n" + draft.body
        if draft.hashtags:
            body += "\n\n" + " ".join(f"#{tag}" for tag in draft.hashtags)

        post_id = await postiz_client.publish_now(
            integration_id=settings.POSTIZ_LINKEDIN_INTEGRATION_ID,
            platform=draft.platform,
            body=body,
        )
        if post_id is None:
            return None

        updated = await self.content_repo.update_status(
            draft.id, MarketingContentStatus.PUBLISHED,
            published_at=utcnow(), external_post_id=post_id,
        )
        await self.activity_repo.log(
            event_type=ActivityEventType.MARKETING_CONTENT_PUBLISHED,
            input_summary=f"Content '{draft.headline}'",
            output_summary=f"Published via Postiz, post id {post_id}",
        )
        return updated

    async def reject(
        self, draft_id: str, *, actioned_by: str, reason: str
    ) -> MarketingContentDraft:
        draft = await self.get(draft_id)
        if draft.status != MarketingContentStatus.DRAFT.value:
            raise ValidationError(
                f"Only DRAFT content can be rejected (current status: '{draft.status}')."
            )
        updated = await self.content_repo.update_status(
            draft_id, MarketingContentStatus.REJECTED, rejection_reason=reason,
        )
        await self.activity_repo.log(
            event_type=ActivityEventType.MARKETING_CONTENT_REJECTED,
            input_summary=f"Content '{draft.headline}'",
            output_summary=f"Rejected by {actioned_by}: {reason}",
        )
        return updated or draft
