"""Repository for the lead_submissions collection (raw website form records)."""

from __future__ import annotations

from app.database import collections as col
from app.database.repositories.base import BaseRepository
from app.schemas.lead import LeadSubmission


class LeadSubmissionRepository(BaseRepository[LeadSubmission]):
    model = LeadSubmission
    collection_name = col.LEAD_SUBMISSIONS

    async def link_lead(self, submission_id: str, lead_id: str) -> None:
        """Connect a raw submission to the working Lead derived from it."""
        await self.update(submission_id, {"linked_lead_id": lead_id})
