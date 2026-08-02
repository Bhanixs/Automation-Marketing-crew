"""Repository for the approval_requests collection (CEO approval queue)."""

from __future__ import annotations

from app.database import collections as col
from app.database.repositories.base import BaseRepository
from app.schemas.approval import ApprovalRequest, ApprovalStatus


class ApprovalRepository(BaseRepository[ApprovalRequest]):
    model = ApprovalRequest
    collection_name = col.APPROVAL_REQUESTS

    async def list_pending(self, *, limit: int = 100) -> list[ApprovalRequest]:
        """Pending approvals, soonest SLA deadline first (most urgent on top)."""
        return await self.list(
            {"status": ApprovalStatus.PENDING.value},
            limit=limit,
            sort_by="sla_deadline",
            descending=False,
        )

    async def get_for_reference(
        self, reference_type: str, reference_id: str
    ) -> ApprovalRequest | None:
        doc = await self.collection.find_one(
            {"reference_type": reference_type, "reference_id": reference_id}
        )
        return self._to_model(doc) if doc else None
