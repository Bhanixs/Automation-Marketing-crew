"""
STEP 3 verification tests — Pydantic schemas.

No API keys or database required. Confirms every model instantiates from
representative data, validation rules fire, and Mongo alias / enum handling work.
Run with:  pytest -q tests/test_schemas.py
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError as PydanticValidationError

from app.schemas import (
    ActivityEventType,
    ActivityLog,
    AnnualRevenue,
    ApprovalRequest,
    GrowthChallenge,
    WebsiteLeadForm,
    suggested_vertical_for_challenge,
    CommunicationAIContent,
    CommunicationDraft,
    CompanyOverview,
    DeliveryTimeline,
    EmailSection,
    EmailSignature,
    EmailType,
    Lead,
    LeadCreate,
    LeadPriority,
    LeadQualificationResult,
    LeadStatus,
    LegalClauses,
    PricingPackage,
    Proposal,
    ProposalSection,
    ProposalSections,
    ResearchReport,
    ServiceVertical,
)
from app.schemas.common import utcnow


# --- Lead -----------------------------------------------------------------
def test_lead_create_minimal():
    lead = LeadCreate(
        contact_info={"full_name": "Asha Rao", "email": "asha@acme.in"},
        business_info={"company_name": "Acme Labs", "industry": "SaaS"},
        lead_source="linkedin",
    )
    assert lead.contact_info.full_name == "Asha Rao"
    assert lead.lead_source == "linkedin"  # enum stored as value


def test_website_form_maps_to_lead_create():
    form = WebsiteLeadForm(
        name="Asha Rao",
        email="asha@acme.in",
        mobile_number="+91 90000 00000",
        business_name="Acme Labs",
        description="DTC skincare brand selling on Instagram.",
        annual_revenue=AnnualRevenue.TEN_TO_50L,
        growth_challenge=GrowthChallenge.MARKETING_SEO_SOCIAL,
    )
    lead_create = form.to_lead_create()
    assert lead_create.lead_source == "website_form"
    assert lead_create.contact_info.whatsapp_number == "+91 90000 00000"
    assert lead_create.business_info.annual_revenue == "10L-50L"
    assert lead_create.interest.growth_challenge == "marketing_seo_social"


def test_growth_challenge_maps_to_vertical():
    assert suggested_vertical_for_challenge(GrowthChallenge.BRANDING_POSITIONING) == "branding"
    assert suggested_vertical_for_challenge(GrowthChallenge.WEBSITE_CRM_ECOM_TECH) == "technology"
    assert suggested_vertical_for_challenge(GrowthChallenge.OTHER) is None


def test_lead_defaults_to_new_status():
    lead = Lead(
        contact_info={"full_name": "X"},
        business_info={"company_name": "Y"},
        lead_source="whatsapp",
    )
    assert lead.status == LeadStatus.NEW.value
    assert lead.follow_up_count == 0


def test_lead_mongo_alias_roundtrip():
    lead = Lead.model_validate({
        "_id": "abc123",
        "contact_info": {"full_name": "X"},
        "business_info": {"company_name": "Y"},
        "lead_source": "email",
    })
    assert lead.id == "abc123"
    dumped = lead.model_dump(by_alias=True)
    assert dumped["_id"] == "abc123"


def test_qualification_result_score_bounds():
    with pytest.raises(PydanticValidationError):
        LeadQualificationResult(
            is_qualified=True,
            priority=LeadPriority.HIGH,
            recommended_vertical=ServiceVertical.MARKETING,
            icp_match_score=1.5,  # out of range
            qualification_notes="n/a",
            confidence_score=0.9,
            confidence_notes="ok",
        )


# --- Research -------------------------------------------------------------
def test_research_report_minimal():
    report = ResearchReport(
        lead_id="lead1",
        vertical=ServiceVertical.MARKETING,
        executive_summary="Strong DTC brand with weak SEO.",
        company_overview=CompanyOverview(company_name="Acme Labs"),
        confidence_score=0.7,
        confidence_notes="3 sources verified.",
    )
    assert report.vertical == "marketing"
    assert report.competitors == []


# --- Proposal -------------------------------------------------------------
def _sections() -> ProposalSections:
    s = lambda t: ProposalSection(section_title=t, content="...")  # noqa: E731
    return ProposalSections(
        client_information=s("Client"), company_information=s("Company"),
        executive_summary=s("Summary"), project_background=s("Background"),
        project_objectives=s("Objectives"), scope_of_work=s("Scope"),
        deliverables=s("Deliverables"), timeline=s("Timeline"),
        pricing_breakdown=s("Pricing"), roi_metrics=s("ROI"),
        whatsapp_response_guarantee=s("WhatsApp"), next_steps=s("Next"),
        terms_and_conditions=s("T&C"),
    )


def test_proposal_full_document():
    pkg = PricingPackage(
        package_name="Growth", vertical=ServiceVertical.MARKETING,
        price_inr_excl_gst=50000, gst_percentage=18, gst_amount=9000,
        price_inr_incl_gst=59000, deliverables=["12 posts/mo"],
        timeline=DeliveryTimeline.DAYS_30, is_recurring_monthly=True,
    )
    clauses = LegalClauses(
        validity_period="30 days", payment_terms="50/50",
        confidentiality="...", intellectual_property="...",
        termination_clause="...", limitation_of_liability="...",
        scope_changes="...", approval_process="...", gst_information="GST: ...",
    )
    proposal = Proposal(
        lead_id="lead1", proposal_number="CRV-2026-0001",
        vertical=ServiceVertical.MARKETING, sections=_sections(),
        pricing_package=pkg, legal_clauses=clauses,
        delivery_timeline=DeliveryTimeline.DAYS_30,
        confidence_score=0.8, confidence_notes="matches needs",
    )
    assert proposal.status == "draft"
    assert proposal.pricing_package.price_inr_incl_gst == 59000
    assert proposal.mandatory_clauses_included is True


# --- Communication --------------------------------------------------------
def test_communication_draft():
    draft = CommunicationDraft(
        lead_id="lead1", email_type=EmailType.LEAD_FOLLOW_UP,
        vertical=ServiceVertical.MARKETING,
        subject_line="Acme Labs - Following Up",
        greeting="Dear Asha,",
        body_sections=[EmailSection(section_type="intro", content="Thanks for...")],
        call_to_action="Shall we schedule a 30-min call?",
        signature=EmailSignature(name="Vigneshwar"),
        tone_used="warm_professional",
        confidence_score=0.85, confidence_notes="on-brand",
    )
    assert draft.signature.company == "Cravent"
    assert draft.status == "draft"


def test_communication_ai_content():
    content = CommunicationAIContent(
        subject_line="Hi", greeting="Hi Asha,",
        body_sections=[EmailSection(section_type="cta", content="Let's talk")],
        call_to_action="Reply to book a call",
        tone_used="ongoing_conversation",
        confidence_score=0.9, confidence_notes="ok",
    )
    assert content.tone_used == "ongoing_conversation"


# --- Approval & Audit -----------------------------------------------------
def test_approval_request():
    req = ApprovalRequest(
        reference_type="proposal", reference_id="prop1", lead_id="lead1",
        lead_name="Asha Rao", company_name="Acme Labs", vertical="marketing",
        summary="Growth package proposal for Acme Labs",
        sla_hours=2, sla_deadline=utcnow(),
    )
    assert req.status == "pending"


def test_activity_log():
    log = ActivityLog(
        lead_id="lead1", event_type=ActivityEventType.LEAD_QUALIFIED,
        agent_name="lead_intelligence_agent",
        input_summary="Acme Labs lead", output_summary="HIGH priority, marketing",
    )
    assert log.status == "success"
    assert log.event_type == "lead_qualified"
