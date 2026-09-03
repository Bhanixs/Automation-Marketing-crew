"""
Lead schemas.

The PRIMARY Phase-1 lead source is the Cravent website form, which collects
exactly 7 fields. ``WebsiteLeadForm`` mirrors that form one-to-one and is the
source of truth for capture. ``LeadCreate`` is the normalized API input, and
``Lead`` is the persisted document covering the full lifecycle + the Lead
Intelligence Agent's qualification output.

The form's "Biggest Growth Challenge" maps almost directly onto Cravent's four
service verticals, giving the qualification agent a strong vertical signal.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal, Optional

from pydantic import EmailStr, Field

from app.schemas.common import (
    AppBaseModel,
    ConfidenceMixin,
    MongoBaseModel,
    ServiceVertical,
)


# --- Enumerations ---------------------------------------------------------
class LeadSource(str, Enum):
    """Phase-1 supported lead sources (+ common extras)."""

    WEBSITE_FORM = "website_form"
    LINKEDIN = "linkedin"
    WHATSAPP = "whatsapp"
    INSTAGRAM = "instagram"
    EMAIL = "email"
    REFERRAL = "referral"
    GOOGLE_ADS = "google_ads"
    META_ADS = "meta_ads"
    SOCIAL_MEDIA = "social_media"
    MANUAL = "manual"


class LeadStatus(str, Enum):
    """Lead status workflow from the requirements doc."""

    NEW = "new"
    CONTACTED = "contacted"
    IN_DISCUSSION = "in_discussion"
    PROPOSAL_SENT = "proposal_sent"
    NEGOTIATION = "negotiation"
    CLOSED_WON = "closed_won"
    CLOSED_LOST = "closed_lost"
    ON_HOLD = "on_hold"
    NURTURE = "nurture"
    DISQUALIFIED = "disqualified"


class LeadPriority(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class WhatsAppFunnelStep(str, Enum):
    """Where a lead is in the WhatsApp qualification funnel (Phase 4.4).

    Cleared (set to None) the moment free text arrives instead of a button
    tap, or once routing has happened — a lead never re-enters the funnel.
    """

    AWAITING_VERTICAL = "awaiting_vertical"
    AWAITING_TIMELINE = "awaiting_timeline"
    AWAITING_CALL_CONFIRM = "awaiting_call_confirm"


class AnnualRevenue(str, Enum):
    """Annual revenue ranges, matching the website form options exactly."""

    UNDER_10L = "<10L"
    TEN_TO_50L = "10L-50L"
    FIFTY_L_TO_5CR = "50L-5cr"
    ABOVE_5CR = ">5cr"


class GrowthChallenge(str, Enum):
    """'Biggest Growth Challenge' options from the website form."""

    BRANDING_POSITIONING = "branding_positioning"
    MARKETING_SEO_SOCIAL = "marketing_seo_social"
    BUSINESS_STRATEGY_PITCH = "business_strategy_pitch"
    WEBSITE_CRM_ECOM_TECH = "website_crm_ecom_tech"
    SCALING_OPERATIONS = "scaling_operations"
    OTHER = "other"


# Maps a growth challenge to the most relevant service vertical. OTHER and
# SCALING are ambiguous; SCALING leans strategic, OTHER is left to the agent.
_CHALLENGE_VERTICAL: dict[GrowthChallenge, Optional[ServiceVertical]] = {
    GrowthChallenge.BRANDING_POSITIONING: ServiceVertical.BRANDING,
    GrowthChallenge.MARKETING_SEO_SOCIAL: ServiceVertical.MARKETING,
    GrowthChallenge.BUSINESS_STRATEGY_PITCH: ServiceVertical.STRATEGIC,
    GrowthChallenge.WEBSITE_CRM_ECOM_TECH: ServiceVertical.TECHNOLOGY,
    GrowthChallenge.SCALING_OPERATIONS: ServiceVertical.STRATEGIC,
    GrowthChallenge.OTHER: None,
}


def suggested_vertical_for_challenge(
    challenge: "GrowthChallenge | str",
) -> Optional[ServiceVertical]:
    """Return the suggested vertical for a growth challenge (None if ambiguous)."""
    return _CHALLENGE_VERTICAL.get(GrowthChallenge(challenge))


# --- Sub-documents --------------------------------------------------------
class ContactInfo(AppBaseModel):
    full_name: str
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    whatsapp_number: Optional[str] = None
    preferred_contact_method: Literal["whatsapp", "call", "email"] = "whatsapp"
    best_time_to_contact: Optional[str] = None


class BusinessInfo(AppBaseModel):
    company_name: str  # "Business / Product Name" from the form
    description: Optional[str] = None  # "Description about Product or Business"
    annual_revenue: Optional[AnnualRevenue] = None
    industry: Optional[str] = None
    location_city: Optional[str] = None
    location_country: str = "India"
    company_size: Optional[Literal["startup", "smb", "enterprise"]] = None
    website_url: Optional[str] = None


class LeadInterest(AppBaseModel):
    growth_challenge: Optional[GrowthChallenge] = None
    service_interested_in: Optional[str] = None
    budget_range: Optional[str] = None
    timeline: Optional[Literal["immediate", "3_months", "6_months_plus"]] = None
    specific_requirements: Optional[str] = None


class CampaignDetails(AppBaseModel):
    campaign_name: Optional[str] = None
    ad_set: Optional[str] = None
    creative_used: Optional[str] = None
    date_captured: Optional[datetime] = None


# --- Website form (exact 7 fields, source of truth) -----------------------
class WebsiteLeadForm(AppBaseModel):
    """One-to-one mapping of the public website lead form."""

    name: str = Field(description="Field 1: Full name")
    email: EmailStr = Field(description="Field 2: Email")
    mobile_number: str = Field(description="Field 3: Mobile number (+91 ...)")
    business_name: str = Field(description="Field 4: Business / Product name")
    description: str = Field(description="Field 5: About the product/business")
    annual_revenue: AnnualRevenue = Field(description="Field 6: Annual revenue")
    growth_challenge: GrowthChallenge = Field(description="Field 7: Growth challenge")

    def to_lead_create(self) -> "LeadCreate":
        """Normalize the raw form into the internal LeadCreate model."""
        return LeadCreate(
            contact_info=ContactInfo(
                full_name=self.name,
                email=self.email,
                phone=self.mobile_number,
                whatsapp_number=self.mobile_number,
                preferred_contact_method="whatsapp",
            ),
            business_info=BusinessInfo(
                company_name=self.business_name,
                description=self.description,
                annual_revenue=self.annual_revenue,
            ),
            lead_source=LeadSource.WEBSITE_FORM,
            interest=LeadInterest(growth_challenge=self.growth_challenge),
        )


# --- Raw submission record (documentation) --------------------------------
class LeadSubmission(MongoBaseModel):
    """Immutable record of a website form submission — the exact 7 fields.

    Stored in its own collection (`lead_submissions`) for documentation. The
    agents never touch this; they work on the derived Lead. `linked_lead_id`
    connects this raw record to the working Lead created from it.
    """

    name: str
    email: EmailStr
    mobile_number: str
    business_name: str
    description: str
    annual_revenue: AnnualRevenue
    growth_challenge: GrowthChallenge
    source: LeadSource = LeadSource.WEBSITE_FORM
    linked_lead_id: Optional[str] = None


# --- Normalized API input -------------------------------------------------
class LeadCreate(AppBaseModel):
    """Normalized payload used internally to create a Lead."""

    contact_info: ContactInfo
    business_info: BusinessInfo
    lead_source: LeadSource
    interest: LeadInterest = Field(default_factory=LeadInterest)
    campaign_details: Optional[CampaignDetails] = None
    internal_notes: Optional[str] = None


# --- Persisted document ---------------------------------------------------
class Lead(MongoBaseModel):
    """Stored lead document covering the full lifecycle."""

    contact_info: ContactInfo
    business_info: BusinessInfo
    lead_source: LeadSource
    interest: LeadInterest = Field(default_factory=LeadInterest)
    campaign_details: Optional[CampaignDetails] = None

    status: LeadStatus = LeadStatus.NEW
    priority: Optional[LeadPriority] = None
    assigned_vertical: Optional[ServiceVertical] = None
    assigned_agent: Optional[str] = None
    internal_notes: Optional[str] = None

    # Conversion / responsiveness tracking.
    first_contact_date: Optional[datetime] = None
    response_time_hours: Optional[float] = None
    follow_up_count: int = 0
    conversion_date: Optional[datetime] = None

    # Latest qualification result (denormalized for quick reads).
    qualification: Optional["LeadQualificationResult"] = None

    # Twenty CRM sync (Phase 3b) — set after first successful sync, then
    # reused so repeat syncs update the same records instead of duplicating.
    twenty_company_id: Optional[str] = None
    twenty_person_id: Optional[str] = None
    twenty_opportunity_id: Optional[str] = None

    # WhatsApp qualification funnel (Phase 4.4). None once the funnel is
    # done/skipped — a lead with no active step is treated as an ordinary
    # follow-up message (logged only), never re-entering the funnel.
    whatsapp_funnel_step: Optional["WhatsAppFunnelStep"] = None

    # Marketing engagement capture (Phase 7.3) — a denormalized count of
    # MarketingTouch records matched to this lead (website/landing clicks
    # only; see utils/marketing_strategy.py for why LinkedIn engagement isn't
    # a source here). Kept on the Lead itself, not queried at score time, so
    # compute_lead_score stays a pure function of already-loaded fields.
    marketing_touch_count: int = 0


# --- AI output ------------------------------------------------------------
class LeadQualificationResult(AppBaseModel, ConfidenceMixin):
    """Structured output of the Lead Intelligence Agent."""

    is_qualified: bool
    priority: LeadPriority
    recommended_vertical: ServiceVertical
    icp_match_score: float = Field(
        ge=0.0, le=1.0, description="How well the lead matches Cravent's ICP."
    )
    qualification_notes: str = Field(
        description="Reasoning for the qualification decision."
    )
    disqualification_reason: Optional[str] = Field(
        default=None,
        description="Required when is_qualified is false; otherwise null.",
    )


# Resolve the forward reference used in Lead.qualification.
Lead.model_rebuild()
