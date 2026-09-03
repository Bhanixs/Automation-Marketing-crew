"""
Approval and audit schemas.

``ApprovalRequest`` powers the CEO approval queue — nothing client-facing is
sent without an approval action. SLA hours/deadline come from the requirements
(e.g. standard proposals within 2h). ``ActivityLog`` is the immutable audit
trail: one entry per agent run or approval action, for compliance and cost
tracking.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal, Optional

from pydantic import Field

from app.schemas.common import AppBaseModel, MongoBaseModel, utcnow


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EDITED_AND_APPROVED = "edited_and_approved"


class ApprovalRequest(MongoBaseModel):
    """An item in the CEO approval queue."""

    reference_type: Literal["proposal", "communication_draft", "whatsapp_draft"]
    reference_id: str
    lead_id: str
    lead_name: str
    company_name: str
    vertical: str
    summary: str = Field(description="One-line summary shown in the queue.")

    status: ApprovalStatus = ApprovalStatus.PENDING
    sla_hours: int = Field(description="Allowed turnaround time in hours.")
    sla_deadline: datetime

    actioned_at: Optional[datetime] = None
    actioned_by: Optional[str] = None
    action_notes: Optional[str] = None
    # When the CEO edits before approving, the final content is stored here.
    edited_content: Optional[dict] = None


class ActivityEventType(str, Enum):
    LEAD_CREATED = "lead_created"
    LEAD_QUALIFIED = "lead_qualified"
    LEAD_DISQUALIFIED = "lead_disqualified"
    RESEARCH_GENERATED = "research_generated"
    PROPOSAL_DRAFTED = "proposal_drafted"
    COMMUNICATION_DRAFTED = "communication_drafted"
    EMAIL_SENT = "email_sent"
    WHATSAPP_DRAFTED = "whatsapp_drafted"
    WHATSAPP_SENT = "whatsapp_sent"
    APPROVAL_REQUESTED = "approval_requested"
    APPROVED = "approved"
    REJECTED = "rejected"
    STATUS_CHANGED = "status_changed"
    WHATSAPP_RECEIVED = "whatsapp_received"
    MARKETING_CONTENT_DRAFTED = "marketing_content_drafted"
    MARKETING_CONTENT_APPROVED = "marketing_content_approved"
    MARKETING_CONTENT_REJECTED = "marketing_content_rejected"
    MARKETING_CONTENT_PUBLISHED = "marketing_content_published"
    ERROR = "error"


class ActivityLog(MongoBaseModel):
    """Immutable audit-trail entry."""

    lead_id: Optional[str] = None
    event_type: ActivityEventType
    agent_name: Optional[str] = None
    input_summary: str
    output_summary: str
    status: Literal["success", "failure", "partial"] = "success"
    error_message: Optional[str] = None
    duration_ms: Optional[int] = None
    tokens_used: Optional[int] = None
    estimated_cost_usd: Optional[float] = None
    timestamp: datetime = Field(default_factory=utcnow)
