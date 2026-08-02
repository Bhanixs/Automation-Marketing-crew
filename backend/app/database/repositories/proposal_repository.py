"""Repository for the proposals collection."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from pymongo import ReturnDocument

from app.database import collections as col
from app.database.repositories.base import BaseRepository
from app.schemas.proposal import Proposal, ProposalStatus
from app.utils.validators import format_proposal_number

# Dedicated counters collection for atomic, gap-free sequence numbers.
_COUNTERS = "counters"


class ProposalRepository(BaseRepository[Proposal]):
    model = Proposal
    collection_name = col.PROPOSALS

    async def next_proposal_number(self) -> str:
        """Atomically generate the next proposal number (e.g. CRV-2026-0007).

        Uses a per-year counter incremented atomically so concurrent requests
        never collide (backed by the unique index on proposal_number).
        """
        year = datetime.now(timezone.utc).year
        doc = await self._db[_COUNTERS].find_one_and_update(
            {"_id": f"proposal_{year}"},
            {"$inc": {"seq": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return format_proposal_number(doc["seq"])

    async def update_status(
        self,
        proposal_id: str,
        status: ProposalStatus,
        *,
        approved_by: Optional[str] = None,
        approved_at: Optional[datetime] = None,
        rejection_reason: Optional[str] = None,
    ) -> Optional[Proposal]:
        fields: dict = {"status": status.value if isinstance(status, ProposalStatus) else status}
        if approved_by is not None:
            fields["approved_by"] = approved_by
        if approved_at is not None:
            fields["approved_at"] = approved_at
        if rejection_reason is not None:
            fields["rejection_reason"] = rejection_reason
        return await self.update(proposal_id, fields)

    async def list_for_lead(self, lead_id: str, *, limit: int = 20) -> list[Proposal]:
        return await self.list({"lead_id": lead_id}, limit=limit)
