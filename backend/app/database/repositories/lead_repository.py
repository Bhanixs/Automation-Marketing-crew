"""Repository for the leads collection."""

from __future__ import annotations

from typing import Optional

from app.database import collections as col
from app.database.repositories.base import BaseRepository
from app.schemas.lead import Lead, LeadQualificationResult, LeadStatus


class LeadRepository(BaseRepository[Lead]):
    model = Lead
    collection_name = col.LEADS

    async def update_status(self, lead_id: str, status: LeadStatus) -> Optional[Lead]:
        """Update only the lead's status."""
        value = status.value if isinstance(status, LeadStatus) else status
        return await self.update(lead_id, {"status": value})

    async def set_qualification(
        self, lead_id: str, qualification: LeadQualificationResult
    ) -> Optional[Lead]:
        """Persist the qualification result + derived priority/vertical."""
        return await self.update(
            lead_id,
            {
                "qualification": qualification.model_dump(by_alias=True),
                "priority": qualification.priority,
                "assigned_vertical": qualification.recommended_vertical,
                "status": (
                    LeadStatus.DISQUALIFIED.value
                    if not qualification.is_qualified
                    else LeadStatus.NEW.value
                ),
            },
        )

    async def list_by_status(self, status: LeadStatus, *, limit: int = 50) -> list[Lead]:
        value = status.value if isinstance(status, LeadStatus) else status
        return await self.list({"status": value}, limit=limit)
