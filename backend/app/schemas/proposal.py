"""
Proposal schemas.

Captures every mandatory element required by the Cravent proposal spec:
client/company info, unique number+date, scope, deliverables, timeline, pricing
breakdown with GST, ROI metrics, WhatsApp response guarantee, next steps, and a
full Terms & Conditions (legal clauses).

Separation of concerns:
  * ``PricingPackage``  — predefined pricing (selected, never invented by the LLM).
  * ``LegalClauses``    — injected programmatically by the service, NOT generated
                          by the LLM (compliance guarantee).
  * ``ProposalAIContent`` — the narrative the Proposal Agent actually writes.
  * ``Proposal``        — the assembled, persisted document.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import Field

from app.schemas.common import (
    AppBaseModel,
    ConfidenceMixin,
    MongoBaseModel,
    ServiceVertical,
    utcnow,
)


class DeliveryTimeline(str, Enum):
    DAYS_30 = "30_days"
    DAYS_45 = "45_days"
    DAYS_60 = "60_days"


class ProposalStatus(str, Enum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    SENT = "sent"


# --- Pricing --------------------------------------------------------------
class PricingPackage(AppBaseModel):
    """A predefined package. The agent selects one; it never invents pricing."""

    package_name: str
    vertical: ServiceVertical
    price_inr_excl_gst: float = Field(ge=0)
    gst_percentage: float = Field(default=18.0, ge=0, le=100)
    gst_amount: float = Field(ge=0)
    price_inr_incl_gst: float = Field(ge=0)
    deliverables: List[str]
    timeline: DeliveryTimeline
    is_recurring_monthly: bool = False
    notes: Optional[str] = None


# --- Legal (injected programmatically, not LLM-generated) -----------------
class LegalClauses(AppBaseModel):
    validity_period: str
    payment_terms: str
    confidentiality: str
    intellectual_property: str
    termination_clause: str
    limitation_of_liability: str
    scope_changes: str
    approval_process: str
    gst_information: str
    business_registration: str = "Cravent is a registered business in Puducherry, India."
    # Vertical-specific clause (e.g. ad-spend billing for Marketing).
    industry_specific_clause: Optional[str] = None


# --- Narrative sections ---------------------------------------------------
class ProposalSection(AppBaseModel):
    section_title: str
    content: str


class ProposalSections(AppBaseModel):
    """The 13 mandatory narrative sections of a Cravent proposal."""

    client_information: ProposalSection
    company_information: ProposalSection
    executive_summary: ProposalSection
    project_background: ProposalSection
    project_objectives: ProposalSection
    scope_of_work: ProposalSection
    deliverables: ProposalSection
    timeline: ProposalSection
    pricing_breakdown: ProposalSection
    roi_metrics: ProposalSection
    whatsapp_response_guarantee: ProposalSection
    next_steps: ProposalSection
    terms_and_conditions: ProposalSection


# --- AI output ------------------------------------------------------------
class ProposalAIContent(AppBaseModel, ConfidenceMixin):
    """What the Proposal Agent generates (narrative + package selection)."""

    selected_package_name: str = Field(
        description="Name of the chosen predefined package (must match exactly)."
    )
    delivery_timeline: DeliveryTimeline
    sections: ProposalSections
    roi_metrics: List[str] = Field(
        default_factory=list,
        description="Concrete ROI targets, e.g. '3x organic traffic in 90 days'.",
    )


# --- Persisted document ---------------------------------------------------
class Proposal(MongoBaseModel, ConfidenceMixin):
    """Assembled, persisted proposal document."""

    lead_id: str
    research_report_id: Optional[str] = None
    proposal_number: str
    proposal_date: datetime = Field(default_factory=utcnow)
    vertical: ServiceVertical

    sections: ProposalSections
    pricing_package: PricingPackage
    legal_clauses: LegalClauses
    delivery_timeline: DeliveryTimeline
    roi_metrics: List[str] = Field(default_factory=list)

    mandatory_clauses_included: bool = True

    status: ProposalStatus = ProposalStatus.DRAFT
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None

    generated_at: datetime = Field(default_factory=utcnow)
