"""
Dashboard service — read-only aggregations for the CEO dashboard.

Provides:
  * get_stats()        — totals + status/priority/vertical breakdowns across
                         leads, proposals, communications, and approvals.
  * get_lead_detail()  — one lead plus EVERY agent's output for it (qualification,
                         research, proposals, communications, approvals, and the
                         full activity timeline).
  * recent_activity()  — the latest audit-trail entries (activity feed).
"""

from __future__ import annotations

from typing import Any, Optional

from motor.motor_asyncio import AsyncIOMotorCollection

from app.database.repositories import (
    ActivityLogRepository,
    ApprovalRepository,
    CommunicationRepository,
    LeadRepository,
    ProposalRepository,
    ResearchRepository,
)
from app.schemas.lead import LeadStatus


async def _group_counts(
    collection: AsyncIOMotorCollection, field: str = "status"
) -> dict[str, int]:
    """Return {field_value: count} for a collection via one aggregation."""
    cursor = collection.aggregate(
        [{"$group": {"_id": f"${field}", "count": {"$sum": 1}}}]
    )
    return {(doc["_id"] or "unknown"): doc["count"] async for doc in cursor}


class DashboardService:
    def __init__(self) -> None:
        self.lead_repo = LeadRepository()
        self.research_repo = ResearchRepository()
        self.proposal_repo = ProposalRepository()
        self.comm_repo = CommunicationRepository()
        self.approval_repo = ApprovalRepository()
        self.activity_repo = ActivityLogRepository()

    async def get_stats(self) -> dict[str, Any]:
        leads_total = await self.lead_repo.count()
        proposals_total = await self.proposal_repo.count()
        comms_total = await self.comm_repo.count()
        approvals_total = await self.approval_repo.count()

        leads_by_status = await _group_counts(self.lead_repo.collection, "status")
        # Ensure every known status appears (zero-filled) for stable UI bars.
        for s in LeadStatus:
            leads_by_status.setdefault(s.value, 0)

        return {
            "leads": {
                "total": leads_total,
                "by_status": leads_by_status,
                "by_priority": await _group_counts(self.lead_repo.collection, "priority"),
                "by_vertical": await _group_counts(self.lead_repo.collection, "assigned_vertical"),
                "avg_response_time_seconds": await self._avg_response_time_seconds(),
            },
            "proposals": {
                "total": proposals_total,
                "by_status": await _group_counts(self.proposal_repo.collection, "status"),
            },
            "communications": {
                "total": comms_total,
                "by_status": await _group_counts(self.comm_repo.collection, "status"),
            },
            "approvals": {
                "total": approvals_total,
                "by_status": await _group_counts(self.approval_repo.collection, "status"),
                "pending": await self.approval_repo.count({"status": "pending"}),
            },
        }

    async def _avg_response_time_seconds(self) -> Optional[float]:
        """Average inbound-to-first-draft time across leads that have one.

        See app/utils/response_time.py — response_time_hours is only set once,
        on a lead's first drafted reply (any channel). Spec target is 90s.
        """
        cursor = self.lead_repo.collection.aggregate(
            [
                {"$match": {"response_time_hours": {"$ne": None}}},
                {"$group": {"_id": None, "avg_hours": {"$avg": "$response_time_hours"}}},
            ]
        )
        async for doc in cursor:
            return round(doc["avg_hours"] * 3600, 1)
        return None

    async def get_lead_detail(self, lead_id: str) -> Optional[dict[str, Any]]:
        lead = await self.lead_repo.get(lead_id)
        if lead is None:
            return None

        research = await self.research_repo.list_for_lead(lead_id, limit=10)
        proposals = await self.proposal_repo.list_for_lead(lead_id, limit=10)
        comms = await self.comm_repo.list_for_lead(lead_id, limit=10)
        approvals = await self.approval_repo.list(
            {"lead_id": lead_id}, limit=50, sort_by="created_at", descending=True
        )
        activity = await self.activity_repo.list_for_lead(lead_id, limit=100)

        dump = lambda items: [i.model_dump(mode="json") for i in items]  # noqa: E731
        return {
            "lead": lead.model_dump(mode="json"),
            "research_reports": dump(research),
            "proposals": dump(proposals),
            "communications": dump(comms),
            "approvals": dump(approvals),
            "activity": dump(activity),
        }

    async def recent_activity(self, *, limit: int = 50) -> list[dict[str, Any]]:
        items = await self.activity_repo.list(
            {}, limit=limit, sort_by="timestamp", descending=True
        )
        return [i.model_dump(mode="json") for i in items]
