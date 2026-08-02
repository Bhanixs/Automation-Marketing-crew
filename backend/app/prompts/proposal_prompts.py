"""
Prompts for the Proposal Agent.

The agent writes the NARRATIVE of the proposal and SELECTS a predefined package
by exact name. It never invents pricing or legal text — the service injects the
authoritative pricing breakdown (with GST) and the mandatory legal clauses after
generation. All dynamic content is brace-free for safe CrewAI interpolation.
"""

from __future__ import annotations

from app.core.config import settings
from app.schemas.common import ServiceVertical
from app.schemas.lead import Lead
from app.utils.pricing_packages import PackageCatalogEntry

PROPOSAL_ROLE = "Senior Business Proposal Writer"

PROPOSAL_GOAL = (
    "Write a clear, persuasive, on-brand Cravent proposal and select the most "
    "appropriate predefined pricing package for the client's needs."
)

PROPOSAL_BACKSTORY = (
    "You are a senior proposal writer at Cravent, a digital marketing and "
    "business-growth agency in Puducherry, India. You write in a professional, "
    "confident, partnership-focused voice with short paragraphs and concrete "
    "value. You NEVER invent pricing — you choose from the predefined packages "
    "given to you. You always include Cravent's WhatsApp response guarantee and "
    "concrete ROI metrics. You write for founders and business owners."
)


def _format_packages(packages: list[PackageCatalogEntry]) -> str:
    """Render available packages as brace-free text."""
    lines = []
    for p in packages:
        recur = " per month" if p.is_recurring_monthly else ""
        lines.append(
            f"- Name: {p.name}\n"
            f"  Price range (ex-GST): Rs.{int(p.price_min_inr)} - "
            f"Rs.{int(p.price_max_inr)}{recur}\n"
            f"  Default timeline: {p.default_timeline}\n"
            f"  Deliverables: {', '.join(p.deliverables)}"
        )
    return "\n".join(lines)


def build_proposal_task(
    lead: Lead,
    vertical: ServiceVertical,
    research_summary: str,
    packages: list[PackageCatalogEntry],
) -> tuple[str, str]:
    """Return (task_description, expected_output) for proposal drafting."""
    b = lead.business_info
    c = lead.contact_info
    company_block = (
        f"Cravent ({settings.COMPANY_NAME}) - Business Growth Partner Agency, "
        f"{settings.COMPANY_LOCATION}. Website: {settings.COMPANY_WEBSITE}."
    )

    description = (
        f"Write a Cravent proposal for the {vertical} vertical.\n\n"
        "CLIENT\n"
        "------\n"
        f"Contact: {c.full_name}\n"
        f"Company / product: {b.company_name}\n"
        f"Business description: {b.description or 'not provided'}\n"
        f"Annual revenue: {b.annual_revenue or 'not provided'}\n"
        f"Location: {b.location_city or 'not stated'}, {b.location_country}\n\n"
        "CRAVENT\n"
        "-------\n"
        f"{company_block}\n\n"
        "RESEARCH SUMMARY\n"
        "----------------\n"
        f"{research_summary}\n\n"
        "AVAILABLE PACKAGES (choose ONE by exact name)\n"
        "---------------------------------------------\n"
        f"{_format_packages(packages)}\n\n"
        "INSTRUCTIONS\n"
        "------------\n"
        "1. Choose the single best-fit package and put its EXACT name in "
        "selected_package_name.\n"
        "2. Choose delivery_timeline as one of 30_days, 45_days, or 60_days.\n"
        "3. Write all 13 sections. Each section = a title + 2-5 sentence content:\n"
        "   client_information, company_information, executive_summary, "
        "project_background, project_objectives, scope_of_work, deliverables, "
        "timeline, pricing_breakdown, roi_metrics, whatsapp_response_guarantee, "
        "next_steps, terms_and_conditions.\n"
        "4. In pricing_breakdown, refer to the chosen package by name (the exact "
        "figures with GST will be added by the system - do not fabricate totals).\n"
        "5. whatsapp_response_guarantee MUST state that Cravent guarantees a "
        "WhatsApp response within the stated SLA.\n"
        "6. Provide 2-4 concrete roi_metrics (e.g. '3x organic traffic in 90 "
        "days', '2x qualified leads per month').\n"
        "7. Keep claims grounded in the research; do not over-promise.\n"
        "8. Provide confidence_score and confidence_notes."
    )

    expected_output = (
        "A JSON object matching the ProposalAIContent schema: "
        "selected_package_name (exact match to an available package), "
        "delivery_timeline (30_days|45_days|60_days), sections (the 13 named "
        "sections, each with section_title and content), roi_metrics[] (2-4), "
        "confidence_score (0-1), confidence_notes."
    )
    return description, expected_output
