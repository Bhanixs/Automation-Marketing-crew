"""Repository for the marketing_content_drafts collection."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from app.database import collections as col
from app.database.repositories.base import BaseRepository
from app.schemas.marketing_content import MarketingContentDraft, MarketingContentStatus


class MarketingContentRepository(BaseRepository[MarketingContentDraft]):
    model = MarketingContentDraft
    collection_name = col.MARKETING_CONTENT_DRAFTS

    async def update_status(
        self,
        draft_id: str,
        status: MarketingContentStatus,
        *,
        approved_by: Optional[str] = None,
        approved_at: Optional[datetime] = None,
        rejection_reason: Optional[str] = None,
        published_at: Optional[datetime] = None,
        external_post_id: Optional[str] = None,
    ) -> Optional[MarketingContentDraft]:
        fields: dict = {
            "status": status.value if isinstance(status, MarketingContentStatus) else status
        }
        if approved_by is not None:
            fields["approved_by"] = approved_by
        if approved_at is not None:
            fields["approved_at"] = approved_at
        if rejection_reason is not None:
            fields["rejection_reason"] = rejection_reason
        if published_at is not None:
            fields["published_at"] = published_at
        if external_post_id is not None:
            fields["external_post_id"] = external_post_id
        return await self.update(draft_id, fields)

    async def list_by_status(
        self, status: MarketingContentStatus, *, limit: int = 50
    ) -> list[MarketingContentDraft]:
        value = status.value if isinstance(status, MarketingContentStatus) else status
        return await self.list({"status": value}, limit=limit)
