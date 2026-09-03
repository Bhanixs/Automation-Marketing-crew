"""Repository layer: one repository per MongoDB collection."""

from app.database.repositories.activity_log_repository import ActivityLogRepository
from app.database.repositories.approval_repository import ApprovalRepository
from app.database.repositories.communication_repository import CommunicationRepository
from app.database.repositories.config_override_repository import ConfigOverrideRepository
from app.database.repositories.lead_repository import LeadRepository
from app.database.repositories.lead_submission_repository import LeadSubmissionRepository
from app.database.repositories.marketing_content_repository import MarketingContentRepository
from app.database.repositories.marketing_touch_repository import MarketingTouchRepository
from app.database.repositories.proposal_repository import ProposalRepository
from app.database.repositories.research_repository import ResearchRepository
from app.database.repositories.whatsapp_draft_repository import WhatsAppDraftRepository

__all__ = [
    "LeadSubmissionRepository",
    "LeadRepository",
    "ResearchRepository",
    "ProposalRepository",
    "CommunicationRepository",
    "WhatsAppDraftRepository",
    "ApprovalRepository",
    "ActivityLogRepository",
    "ConfigOverrideRepository",
    "MarketingContentRepository",
    "MarketingTouchRepository",
]
