"""Pydantic data models — the single source of truth for all data shapes."""

from app.schemas.common import (
    AppBaseModel,
    ConfidenceMixin,
    MongoBaseModel,
    ServiceVertical,
    utcnow,
)
from app.schemas.lead import (
    AnnualRevenue,
    BusinessInfo,
    CampaignDetails,
    ContactInfo,
    GrowthChallenge,
    Lead,
    LeadCreate,
    LeadInterest,
    LeadPriority,
    LeadQualificationResult,
    LeadSource,
    LeadStatus,
    LeadSubmission,
    WebsiteLeadForm,
    suggested_vertical_for_challenge,
)
from app.schemas.research import (
    BrandingDetails,
    CompanyOverview,
    Competitor,
    MarketingDetails,
    ResearchReport,
    ResearchSource,
    StrategicDetails,
    TechnologyDetails,
)
from app.schemas.proposal import (
    DeliveryTimeline,
    LegalClauses,
    PricingPackage,
    Proposal,
    ProposalAIContent,
    ProposalSection,
    ProposalSections,
    ProposalStatus,
)
from app.schemas.communication import (
    CommunicationAIContent,
    CommunicationDraft,
    CommunicationStatus,
    EmailSection,
    EmailSignature,
    EmailType,
)
from app.schemas.approval import (
    ActivityEventType,
    ActivityLog,
    ApprovalRequest,
    ApprovalStatus,
)

__all__ = [
    # common
    "AppBaseModel", "ConfidenceMixin", "MongoBaseModel", "ServiceVertical", "utcnow",
    # lead
    "Lead", "LeadCreate", "LeadSubmission", "WebsiteLeadForm",
    "LeadQualificationResult", "ContactInfo", "BusinessInfo", "LeadInterest",
    "CampaignDetails", "LeadSource", "LeadStatus", "LeadPriority", "AnnualRevenue",
    "GrowthChallenge", "suggested_vertical_for_challenge",
    # research
    "ResearchReport", "CompanyOverview", "Competitor", "ResearchSource",
    "BrandingDetails", "MarketingDetails", "StrategicDetails", "TechnologyDetails",
    # proposal
    "Proposal", "ProposalAIContent", "ProposalSection", "ProposalSections",
    "PricingPackage", "LegalClauses", "DeliveryTimeline", "ProposalStatus",
    # communication
    "CommunicationDraft", "CommunicationAIContent", "EmailSection", "EmailSignature",
    "EmailType", "CommunicationStatus",
    # approval / audit
    "ApprovalRequest", "ApprovalStatus", "ActivityLog", "ActivityEventType",
]
