"""
Communication (email) schemas — output of the Communication Agent.

Email types span all four verticals (from the requirements doc). Drafts are
NEVER sent automatically; they enter the CEO approval queue. The structure
(subject, greeting, body sections, single CTA, signature) enforces Cravent's
brand voice and lets the UI render/edit consistently.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List, Literal, Optional

from pydantic import Field

from app.schemas.common import (
    AppBaseModel,
    ConfidenceMixin,
    MongoBaseModel,
    ServiceVertical,
    utcnow,
)


class EmailType(str, Enum):
    # Cross-vertical
    LEAD_FOLLOW_UP = "lead_follow_up"
    MEETING_CONFIRMATION = "meeting_confirmation"
    # Branding
    BRAND_DISCOVERY_QUESTIONNAIRE = "brand_discovery_questionnaire"
    BRAND_AUDIT_REPORT_DELIVERY = "brand_audit_report_delivery"
    BRAND_IDENTITY_PROPOSAL = "brand_identity_proposal"
    # Marketing
    MARKETING_PROPOSAL_DELIVERY = "marketing_proposal_delivery"
    CAMPAIGN_LAUNCH_CONFIRMATION = "campaign_launch_confirmation"
    WEEKLY_PERFORMANCE_REPORT = "weekly_performance_report"
    # Strategic
    STRATEGIC_PARTNERSHIP_PROPOSAL = "strategic_partnership_proposal"
    MARKET_ENTRY_STRATEGY_REPORT = "market_entry_strategy_report"
    GROWTH_MILESTONE_CELEBRATION = "growth_milestone_celebration"
    # Technology
    AI_INTEGRATION_ASSESSMENT = "ai_integration_assessment"
    CRM_SYSTEM_SETUP = "crm_system_setup"


class CommunicationStatus(str, Enum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    SENT = "sent"


class EmailSection(AppBaseModel):
    section_type: Literal[
        "intro", "value_proposition", "deliverables_list", "next_steps", "cta"
    ]
    content: str


class EmailSignature(AppBaseModel):
    name: str
    title: str = "Founder & CEO"
    company: str = "Cravent"
    location: str = "Puducherry, India"
    whatsapp: Optional[str] = None
    website: str = "www.cravent.in"


# --- AI output ------------------------------------------------------------
class CommunicationAIContent(AppBaseModel, ConfidenceMixin):
    """What the Communication Agent generates."""

    subject_line: str
    greeting: str
    body_sections: List[EmailSection]
    call_to_action: str
    tone_used: Literal["formal", "warm_professional", "ongoing_conversation"]


# --- Persisted document ---------------------------------------------------
class CommunicationDraft(MongoBaseModel, ConfidenceMixin):
    """Assembled, persisted email draft document."""

    lead_id: str
    proposal_id: Optional[str] = None
    email_type: EmailType
    vertical: ServiceVertical

    subject_line: str
    greeting: str
    body_sections: List[EmailSection]
    call_to_action: str
    signature: EmailSignature
    tone_used: Literal["formal", "warm_professional", "ongoing_conversation"]

    status: CommunicationStatus = CommunicationStatus.DRAFT
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None

    generated_at: datetime = Field(default_factory=utcnow)
