"""
WhatsApp outbound message draft schema (Phase 4.2).

Mirrors ``CommunicationDraft``'s approval lifecycle: a substantive outbound
WhatsApp reply is never sent directly, it goes through the same CEO approval
queue email drafts use. Deliberately a much smaller model than the email
draft (single `body` string, no sections/signature) since WhatsApp replies
are short, conversational messages, not structured documents.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import Field

from app.schemas.common import MongoBaseModel, utcnow


class WhatsAppMessageStatus(str, Enum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    SENT = "sent"


class WhatsAppDraft(MongoBaseModel):
    """Assembled, persisted outbound WhatsApp reply draft."""

    lead_id: str
    to_number: str
    purpose: str = Field(description="Short label, e.g. 'warm_funnel_followup'.")
    body: str

    status: WhatsAppMessageStatus = WhatsAppMessageStatus.DRAFT
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None

    generated_at: datetime = Field(default_factory=utcnow)
