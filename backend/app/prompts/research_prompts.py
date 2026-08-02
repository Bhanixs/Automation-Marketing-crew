"""
Prompts for the Research Agent.

The agent SYNTHESIZES a structured report from search results that the service
has already gathered (two-phase design). The task therefore forbids inventing
facts and requires every claim to be grounded in the provided results, with the
matching vertical block filled in. All dynamic text is brace-free so CrewAI's
input interpolation does not choke.
"""

from __future__ import annotations

from app.schemas.common import ServiceVertical
from app.schemas.lead import Lead

RESEARCH_ROLE = "Company & Market Intelligence Researcher"

RESEARCH_GOAL = (
    "Produce an accurate, well-sourced company research report for a Cravent "
    "prospect, focused on the relevant service vertical, using ONLY the search "
    "results provided."
)

RESEARCH_BACKSTORY = (
    "You are a meticulous B2B market researcher for Cravent, a digital "
    "marketing and growth agency in Puducherry, India. You never fabricate "
    "facts. If the provided sources do not contain a piece of information, you "
    "leave that field empty and say so. Every factual claim you make can be "
    "traced to one of the provided source URLs. You write concise, decision-"
    "useful insights, not fluff."
)

# Vertical-specific focus areas (what the report should emphasize).
_VERTICAL_FOCUS: dict[ServiceVertical, str] = {
    ServiceVertical.BRANDING: (
        "current brand positioning, visual identity, brand voice, and brand "
        "pain points; fill the branding_details block."
    ),
    ServiceVertical.MARKETING: (
        "marketing channels, lead-generation methods, content strategy, social "
        "following, and marketing pain points; fill the marketing_details block."
    ),
    ServiceVertical.STRATEGIC: (
        "business model, revenue/growth signals, strategic goals, partnerships, "
        "recent developments, and challenges; fill the strategic_details block."
    ),
    ServiceVertical.TECHNOLOGY: (
        "website platform, CRM, automation/AI usage, technical pain points, and "
        "integration needs; fill the technology_details block."
    ),
}


def vertical_search_queries(lead: Lead, vertical: ServiceVertical) -> list[str]:
    """Build the list of Tavily queries for a lead + vertical."""
    company = lead.business_info.company_name
    location = lead.business_info.location_city or "India"
    queries = [
        f"{company} company overview",
        f"{company} {location} business",
        f"{company} competitors",
    ]
    vertical_query = {
        ServiceVertical.BRANDING: f"{company} brand identity positioning",
        ServiceVertical.MARKETING: f"{company} marketing social media channels",
        ServiceVertical.STRATEGIC: f"{company} revenue growth funding news",
        ServiceVertical.TECHNOLOGY: f"{company} website technology stack",
    }[vertical]
    queries.append(vertical_query)
    return queries


def build_research_task(
    lead: Lead, vertical: ServiceVertical, search_context: str
) -> tuple[str, str]:
    """Return (task_description, expected_output) for the research synthesis."""
    b = lead.business_info
    focus = _VERTICAL_FOCUS[vertical]

    description = (
        f"Produce a company research report for Cravent's {vertical} vertical.\n\n"
        "PROSPECT\n"
        "--------\n"
        f"Company / product: {b.company_name}\n"
        f"Business description: {b.description or 'not provided'}\n"
        f"Annual revenue: {b.annual_revenue or 'not provided'}\n"
        f"Location: {b.location_city or 'not stated'}, {b.location_country}\n\n"
        "SEARCH RESULTS (your ONLY source of facts)\n"
        "------------------------------------------\n"
        f"{search_context}\n\n"
        "INSTRUCTIONS\n"
        "------------\n"
        f"1. Focus on: {focus}\n"
        "2. Write a 3-4 sentence executive_summary.\n"
        "3. Fill company_overview from the sources (leave unknown fields null).\n"
        "4. Identify 3-5 likely competitors from the results (name + any details "
        "found).\n"
        "5. Provide exactly 3-5 key_insights that are ACTIONABLE for Cravent's "
        "pitch to this prospect.\n"
        "6. Provide 3-5 recommendations.\n"
        "7. Populate the 'sources' list using ONLY the URLs shown above, each "
        "with what it provided and a trust_level 1-5.\n"
        "8. Do NOT invent any fact, URL, number, or competitor not supported by "
        "the search results. If little was found, set a LOW confidence_score and "
        "explain in confidence_notes.\n"
        f"9. The report 'vertical' field must be '{vertical}'."
    )

    expected_output = (
        "A JSON object matching the ResearchReport schema: executive_summary, "
        "company_overview, the matching vertical details block, competitors[], "
        "key_insights[] (3-5), recommendations[] (3-5), sources[] (each with "
        "url, source_type, trust_level 1-5, key_data_extracted), "
        "confidence_score (0-1), confidence_notes."
    )
    return description, expected_output
