"""
Prompts for the Lead Intelligence Agent.

Kept out of the agent class so prompt wording can evolve independently. The task
description embeds the lead data as plain 'key: value' lines (NOT JSON) so there
are no curly braces for CrewAI's input interpolation to choke on.
"""

from __future__ import annotations

from typing import Optional

from app.schemas.common import ServiceVertical
from app.schemas.lead import Lead

# Agent persona ------------------------------------------------------------
QUALIFICATION_ROLE = "B2B Lead Qualification Specialist"

QUALIFICATION_GOAL = (
    "Evaluate each inbound lead against Cravent's Ideal Customer Profile and "
    "return an accurate, structured qualification decision with reasoning."
)

QUALIFICATION_BACKSTORY = (
    "You are a senior lead qualification specialist at Cravent, a digital "
    "marketing and business-growth agency based in Puducherry, India. You are "
    "precise, commercially minded, and never invent facts.\n\n"
    "Cravent's Ideal Customer Profile (ICP):\n"
    "- Company types: startups, SMBs, and growing enterprises.\n"
    "- Industries: Technology/SaaS, E-commerce, Healthcare, Education, Real "
    "Estate, Professional Services, Retail/Consumer brands.\n"
    "- Geography: India primarily; international is acceptable.\n"
    "- Decision makers: founders, CEOs, marketing managers, business owners.\n"
    "- Budget signal: typically able to invest at least Rs.25,000 in a project.\n\n"
    "Cravent's four service verticals: BRANDING, MARKETING, STRATEGIC, "
    "TECHNOLOGY.\n\n"
    "Disqualify a lead when it is clearly a student/job seeker, an irrelevant "
    "industry, spam, or shows no genuine business need or budget capacity."
)


def _format_lead(lead: Lead) -> str:
    """Render the lead as brace-free 'key: value' lines for the prompt."""
    c = lead.contact_info
    b = lead.business_info
    i = lead.interest
    lines = [
        f"Contact name: {c.full_name}",
        f"Email: {c.email or 'not provided'}",
        f"Phone: {c.phone or 'not provided'}",
        f"Company / product: {b.company_name}",
        f"Business description: {b.description or 'not provided'}",
        f"Annual revenue: {b.annual_revenue or 'not provided'}",
        f"Industry: {b.industry or 'not stated'}",
        f"Location: {b.location_city or 'not stated'}, {b.location_country}",
        f"Lead source: {lead.lead_source}",
        f"Stated growth challenge: {i.growth_challenge or 'not provided'}",
        f"Service interest: {i.service_interested_in or 'not stated'}",
        f"Budget range: {i.budget_range or 'not stated'}",
        f"Timeline: {i.timeline or 'not stated'}",
    ]
    return "\n".join(lines)


def build_qualification_task(
    lead: Lead, suggested_vertical: Optional[ServiceVertical]
) -> tuple[str, str]:
    """Return (task_description, expected_output) for the qualification task."""
    hint = (
        f"The lead's stated growth challenge maps to the '{suggested_vertical}' "
        f"vertical; weigh this strongly but use judgement."
        if suggested_vertical
        else "The growth challenge is ambiguous; infer the best-fit vertical."
    )

    description = (
        "Qualify the following inbound lead for Cravent.\n\n"
        "LEAD DETAILS\n"
        "------------\n"
        f"{_format_lead(lead)}\n\n"
        "INSTRUCTIONS\n"
        "------------\n"
        "1. Score how well this lead matches Cravent's ICP from 0.0 to 1.0.\n"
        "2. Decide is_qualified (true/false). If false, give a concise "
        "disqualification_reason.\n"
        "3. Assign priority: HIGH (decision-maker + clear need + budget signal), "
        "MEDIUM (interested but vague), or LOW (early stage / weak signal).\n"
        f"4. Recommend the best service vertical. {hint}\n"
        "5. Base every judgement ONLY on the details above. Do not invent "
        "information. Note missing information in qualification_notes.\n"
        "6. Always provide confidence_score and confidence_notes."
    )

    expected_output = (
        "A JSON object matching the LeadQualificationResult schema with fields: "
        "is_qualified (bool), priority (high|medium|low), recommended_vertical "
        "(branding|marketing|strategic|technology), icp_match_score (0-1), "
        "qualification_notes (string), disqualification_reason (string or null), "
        "confidence_score (0-1), confidence_notes (string)."
    )
    return description, expected_output
