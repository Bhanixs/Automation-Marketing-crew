"""
Phase 5.1 — gated real-LLM + real-Tavily pipeline test.

Unlike test_pipeline_integration.py (which stubs all four agents so the
suite is fast/free/deterministic), this exercises the REAL CrewAI + LiteLLM
call path against the already-configured provider (Groq, per LLM_PROVIDER in
.env — no new/local model needed) and a REAL Tavily web search. It costs real
API calls and real seconds, so it does not run on every commit: opt in with

    RUN_REAL_LLM_TESTS=1 pytest tests/test_pipeline_real_llm.py -q

Run at least once before Phase 6 sign-off (per QA Gate 5), and periodically
whenever the agent prompts change, with the output reviewed by hand for
quality — a passing assertion here only proves "didn't crash and returned
well-formed data," not "the copy is good."
"""

from __future__ import annotations

import os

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
from app.schemas.lead import LeadCreate

pytestmark = [
    pytest.mark.skipif(not settings.MONGODB_URI, reason="MONGODB_URI not configured"),
    pytest.mark.skipif(
        os.environ.get("RUN_REAL_LLM_TESTS") != "1",
        reason="Real-LLM test costs real API calls; opt in with RUN_REAL_LLM_TESTS=1",
    ),
]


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
                       "description": "D2C coffee brand looking to grow Instagram and "
                       "Google Ads presence ahead of a festive-season push",
                       "annual_revenue": "50L-5cr"},
        lead_source="website_form",
        interest={"growth_challenge": "marketing_seo_social"},
    )


async def _cleanup(result: dict) -> None:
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


async def test_full_pipeline_with_real_llm_and_tavily(mongo):
    """No stubbing at all: real Groq qualification, real Tavily research,
    real proposal + email drafting. Prints generated copy for manual review
    (pytest -s to see it) rather than asserting on exact wording, since LLM
    output is non-deterministic by nature.
    """
    from app.services.pipeline_service import PipelineService

    svc = PipelineService()
    svc._delay = 0
    result = await svc.run(_sample_payload())

    try:
        assert result["status"] == "completed"
        assert result["lead_id"]

        # Structural checks only — content quality is a manual review, not
        # something a fixed assertion can meaningfully judge.
        if result["qualified"]:
            assert result["research_report_id"]
            assert result["proposal_id"]
            assert result["communication_id"]

            proposal = await ProposalRepository().get(result["proposal_id"])
            print("\n--- Proposal executive summary ---")
            print(proposal.sections.executive_summary.content)
            assert proposal.pricing_package.price_inr_incl_gst > 0
            assert proposal.legal_clauses.industry_specific_clause

            draft = await CommunicationRepository().get(result["communication_id"])
            print("\n--- Email subject line ---")
            print(draft.subject_line)
            assert draft.subject_line
        else:
            lead = await LeadRepository().get(result["lead_id"])
            print("\n--- Disqualification reason ---")
            print(lead.qualification.disqualification_reason if lead.qualification else None)
    finally:
        await _cleanup(result)
