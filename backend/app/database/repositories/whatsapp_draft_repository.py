"""Repository for the whatsapp_drafts collection."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from app.database import collections as col
from app.database.repositories.base import BaseRepository
from app.schemas.whatsapp_draft import WhatsAppDraft, WhatsAppMessageStatus


class WhatsAppDraftRepository(BaseRepository[WhatsAppDraft]):
    model = WhatsAppDraft
    collection_name = col.WHATSAPP_DRAFTS

    async def update_status(
        self,
        draft_id: str,
        status: WhatsAppMessageStatus,
        *,
        approved_by: Optional[str] = None,
        approved_at: Optional[datetime] = None,
        rejection_reason: Optional[str] = None,
    ) -> Optional[WhatsAppDraft]:
        fields: dict = {
            "status": status.value if isinstance(status, WhatsAppMessageStatus) else status
        }
        if approved_by is not None:
            fields["approved_by"] = approved_by
        if approved_at is not None:
            fields["approved_at"] = approved_at
        if rejection_reason is not None:
            fields["rejection_reason"] = rejection_reason
        return await self.update(draft_id, fields)

    async def list_for_lead(self, lead_id: str, *, limit: int = 20) -> list[WhatsAppDraft]:
        return await self.list({"lead_id": lead_id}, limit=limit)
