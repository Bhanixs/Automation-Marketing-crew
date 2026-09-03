"""Repository for the marketing_touches collection (Phase 7.3)."""

from __future__ import annotations

from app.database import collections as col
from app.database.repositories.base import BaseRepository
from app.schemas.marketing_content import MarketingTouch


class MarketingTouchRepository(BaseRepository[MarketingTouch]):
    model = MarketingTouch
    collection_name = col.MARKETING_TOUCHES

    async def list_for_lead(self, lead_id: str, *, limit: int = 100) -> list[MarketingTouch]:
        return await self.list({"lead_id": lead_id}, limit=limit)
