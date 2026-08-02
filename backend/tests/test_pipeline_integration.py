"""
STEP 12 verification tests — end-to-end integration (mocked LLM + web search).

These exercise the real services, repositories, and MongoDB, but stub the four
agents' LLM calls and Tavily so the suite is fast, deterministic, and free to
run. Scenarios:

  1. Full pipeline for a qualified lead -> all docs created + 2 approvals queued.
  2. A disqualified lead stops after qualification (no proposal).
  3. Reject path: a submitted proposal can be rejected (status cascades).

Requires MONGODB_URI. Each test cleans up the documents it creates.
"""

from __future__ import annotations

import pytest
import pytest_asyncio

from app.core.config import settings
from app.database.connection import close_mongo_connection, connect_to_mongo
from app.database.repositories import (
    ApprovalRepository,
    CommunicationRepository,
    LeadRepository,
    ProposalRepository,
    ResearchRepository,
)
from app.schemas.common import ServiceVertical
from app.schemas.communication import CommunicationAIContent, EmailSection
from app.schemas.lead import (
    LeadCreate,
    LeadPriority,
    LeadQualificationResult,
    LeadStatus,
)
from app.schemas.proposal import (
    DeliveryTimeline,
    ProposalAIContent,
    ProposalSection,
    ProposalSections,
    ProposalStatus,
)
from app.schemas.research import CompanyOverview, ResearchReport

pytestmark = pytest.mark.skipif(
    not settings.MONGODB_URI, reason="MONGODB_URI not configured"
)


# --- canned agent outputs -------------------------------------------------
def _qualification(is_qualified: bool = True) -> LeadQualificationResult:
    return LeadQualificationResult(
        is_qualified=is_qualified,
        priority=LeadPriority.MEDIUM,
        recommended_vertical=ServiceVertical.MARKETING,
        icp_match_score=0.6,
        qualification_notes="stubbed",
        disqualification_reason=None if is_qualified else "student inquiry",
        confidence_score=0.8,
        confidence_notes="stub",
    )


def _proposal_sections() -> ProposalSections:
    s = lambda t: ProposalSection(section_title=t, content="stub")  # noqa: E731
    return ProposalSections(
        client_information=s("Client"), company_information=s("Company"),
        executive_summary=s("Summary"), project_background=s("Background"),
        project_objectives=s("Objectives"), scope_of_work=s("Scope"),
        deliverables=s("Deliverables"), timeline=s("Timeline"),
        pricing_breakdown=s("Pricing"), roi_metrics=s("ROI"),
        whatsapp_response_guarantee=s("WhatsApp"), next_steps=s("Next"),
        terms_and_conditions=s("T&C"),
    )


@pytest.fixture
def stub_agents(monkeypatch):
    """Replace all four agents' LLM calls + Tavily with deterministic stubs."""
    from app.agents.communication_agent import CommunicationAgent
    from app.agents.lead_intelligence_agent import LeadIntelligenceAgent
    from app.agents.proposal_agent import ProposalAgent
    from app.agents.research_agent import ResearchAgent

    monkeypatch.setattr(
        LeadIntelligenceAgent, "qualify",
        lambda self, lead: _qualification(True),
    )
    monkeypatch.setattr(
        ResearchAgent, "synthesize",
        lambda self, lead, vertical, ctx: ResearchReport(
            lead_id="", vertical=vertical,
            executive_summary="stub summary",
            company_overview=CompanyOverview(company_name=lead.business_info.company_name),
            confidence_score=0.7, confidence_notes="stub",
        ),
    )
    monkeypatch.setattr(
        ProposalAgent, "draft",
        lambda self, lead, vertical, summary, packages: ProposalAIContent(
            selected_package_name="Growth",
            delivery_timeline=DeliveryTimeline.DAYS_30,
            sections=_proposal_sections(),
            roi_metrics=["3x traffic in 90 days"],
            confidence_score=0.8, confidence_notes="stub",
        ),
    )
    monkeypatch.setattr(
        CommunicationAgent, "draft",
        lambda self, lead, email_type, vertical, extra=None: CommunicationAIContent(
            subject_line=f"Proposal for {lead.business_info.company_name}",
            greeting="Dear Test,",
            body_sections=[EmailSection(section_type="intro", content="stub")],
            call_to_action="Book a call",
            tone_used="warm_professional",
            confidence_score=0.9, confidence_notes="stub",
        ),
    )
    # No real web search.
    monkeypatch.setattr(
        "app.services.research_service.multi_search",
        lambda queries, per_query=2: [],
    )


@pytest_asyncio.fixture
async def mongo():
    await connect_to_mongo()
    yield
    await close_mongo_connection()


def _sample_payload() -> LeadCreate:
    return LeadCreate(
        contact_info={"full_name": "Test Buyer", "email": "buyer@example.com",
                      "phone": "+919000000000"},
        business_info={"company_name": "Test Coffee Co",
                       "description": "D2C coffee brand", "annual_revenue": "50L-5cr"},
        lead_source="website_form",
        interest={"growth_challenge": "marketing_seo_social"},
    )


async def _cleanup(result: dict) -> None:
    """Delete every document a pipeline run created."""
    if result.get("lead_id"):
        await LeadRepository().delete(result["lead_id"])
    if result.get("research_report_id"):
        await ResearchRepository().delete(result["research_report_id"])
    if result.get("proposal_id"):
        await ProposalRepository().delete(result["proposal_id"])
    if result.get("communication_id"):
        await CommunicationRepository().delete(result["communication_id"])
    for a in result.get("approvals", []):
        await ApprovalRepository().delete(a["approval_id"])


# --- 1. Full pipeline (qualified) ----------------------------------------
async def test_full_pipeline_completes(mongo, stub_agents):
    from app.services.pipeline_service import PipelineService

    svc = PipelineService()
    svc._delay = 0  # no inter-stage delay in tests
    result = await svc.run(_sample_payload())

    try:
        assert result["status"] == "completed"
        assert result["qualified"] is True
        assert result["lead_id"]
        assert result["research_report_id"]
        assert result["proposal_id"]
        assert result["communication_id"]
        assert len(result["approvals"]) == 2
        assert all(s["status"] == "success" for s in result["stages"])

        # The proposal must have authoritative pricing + injected clauses.
        proposal = await ProposalRepository().get(result["proposal_id"])
        assert proposal.pricing_package.price_inr_incl_gst == 59000  # Growth + 18%
        assert proposal.mandatory_clauses_included is True
        assert proposal.legal_clauses.industry_specific_clause  # marketing clause
        assert proposal.status == ProposalStatus.PENDING_APPROVAL.value
    finally:
        await _cleanup(result)


# --- 2. Disqualified lead stops early ------------------------------------
async def test_pipeline_stops_when_disqualified(mongo, monkeypatch):
    from app.agents.lead_intelligence_agent import LeadIntelligenceAgent
    from app.services.pipeline_service import PipelineService

    monkeypatch.setattr(
        LeadIntelligenceAgent, "qualify", lambda self, lead: _qualification(False)
    )

    svc = PipelineService()
    svc._delay = 0
    result = await svc.run(_sample_payload())

    try:
        assert result["status"] == "stopped_disqualified"
        assert result["qualified"] is False
        assert result["proposal_id"] is None
        assert result["communication_id"] is None
        lead = await LeadRepository().get(result["lead_id"])
        assert lead.status == LeadStatus.DISQUALIFIED.value
    finally:
        await _cleanup(result)


# --- 3. Reject path -------------------------------------------------------
async def test_proposal_reject_cascade(mongo, stub_agents):
    from app.services.approval_service import ApprovalService
    from app.services.lead_service import LeadService
    from app.services.proposal_service import ProposalService

    lead = await LeadService().create_and_qualify(_sample_payload())
    proposal = await ProposalService().generate_for_lead(lead.id)
    approval = await ApprovalService().submit_proposal(proposal.id)

    rejected = await ApprovalService().reject(
        approval.id, actioned_by="Vigneshwar", reason="Pricing too high"
    )

    try:
        assert rejected.status == "rejected"
        refreshed = await ProposalRepository().get(proposal.id)
        assert refreshed.status == ProposalStatus.REJECTED.value
        assert refreshed.rejection_reason == "Pricing too high"
    finally:
        await LeadRepository().delete(lead.id)
        await ProposalRepository().delete(proposal.id)
        await ApprovalRepository().delete(approval.id)
