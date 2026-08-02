"""Repository for the research_reports collection."""

from __future__ import annotations

from typing import Optional

from app.database import collections as col
from app.database.repositories.base import BaseRepository
from app.schemas.research import ResearchReport


class ResearchRepository(BaseRepository[ResearchReport]):
    model = ResearchReport
    collection_name = col.RESEARCH_REPORTS

    async def get_latest_for_lead(self, lead_id: str) -> Optional[ResearchReport]:
        """Return the most recent research report for a lead, if any."""
        results = await self.list(
            {"lead_id": lead_id}, limit=1, sort_by="generated_at", descending=True
        )
        return results[0] if results else None

    async def list_for_lead(self, lead_id: str, *, limit: int = 20) -> list[ResearchReport]:
        return await self.list({"lead_id": lead_id}, limit=limit, sort_by="generated_at")
