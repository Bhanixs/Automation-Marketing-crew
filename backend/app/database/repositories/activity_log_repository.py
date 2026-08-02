"""Repository for the activity_logs collection (audit trail)."""

from __future__ import annotations

from typing import Optional

from app.database import collections as col
from app.database.repositories.base import BaseRepository
from app.schemas.approval import ActivityEventType, ActivityLog


class ActivityLogRepository(BaseRepository[ActivityLog]):
    model = ActivityLog
    collection_name = col.ACTIVITY_LOGS

    async def log(
        self,
        *,
        event_type: ActivityEventType,
        input_summary: str,
        output_summary: str,
        lead_id: Optional[str] = None,
        agent_name: Optional[str] = None,
        status: str = "success",
        error_message: Optional[str] = None,
        duration_ms: Optional[int] = None,
        tokens_used: Optional[int] = None,
        estimated_cost_usd: Optional[float] = None,
    ) -> ActivityLog:
        """Convenience helper to build and persist an audit entry."""
        entry = ActivityLog(
            lead_id=lead_id,
            event_type=event_type,
            agent_name=agent_name,
            input_summary=input_summary,
            output_summary=output_summary,
            status=status,  # type: ignore[arg-type]
            error_message=error_message,
            duration_ms=duration_ms,
            tokens_used=tokens_used,
            estimated_cost_usd=estimated_cost_usd,
        )
        return await self.create(entry)

    async def list_for_lead(self, lead_id: str, *, limit: int = 100) -> list[ActivityLog]:
        return await self.list({"lead_id": lead_id}, limit=limit, sort_by="timestamp")
