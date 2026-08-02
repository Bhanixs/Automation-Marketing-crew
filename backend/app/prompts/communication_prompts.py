"""
Prompts for the Communication Agent.

Encodes Cravent's brand voice and the per-email-type intent. The agent produces
the email body only (subject, greeting, body sections, one CTA, tone); the
service appends the signature deterministically from config. No pricing or legal
terms go in the email body — those live in the attached proposal. All dynamic
content is brace-free for safe CrewAI interpolation.
"""

from __future__ import annotations

from typing import Optional

from app.schemas.communication import EmailType
from app.schemas.lead import Lead

COMMUNICATION_ROLE = "Client Communication Specialist"

COMMUNICATION_GOAL = (
    "Draft a clear, warm, on-brand email for a Cravent client or prospect that "
    "fits the email type and prompts one clear next action."
)

COMMUNICATION_BACKSTORY = (
    "You write client emails for Cravent, a digital marketing and growth agency "
    "in Puducherry, India. Brand voice: professional but warm (not stiff). Use "
    "'Dear [Name],' for first/formal contact and 'Hi [Name],' for ongoing "
    "conversations. Short paragraphs (2-3 sentences); use bullet points for "
    "lists. NO emojis in emails. Confident, helpful, partnership-focused. One "
    "clear call-to-action per email. Never include pricing or legal terms in the "
    "body - refer the reader to the attached proposal instead. Do NOT write the "
    "signature; it is added automatically."
)

# Per-email-type intent + suggested tone.
_EMAIL_TYPE_GUIDANCE: dict[EmailType, str] = {
    EmailType.LEAD_FOLLOW_UP: (
        "Acknowledge their inquiry within 24 hours, show you understand their "
        "growth challenge, and propose a short discovery call. Tone: "
        "warm_professional. Max ~180 words."
    ),
    EmailType.MARKETING_PROPOSAL_DELIVERY: (
        "Reference the prior conversation, highlight 3 value points of the "
        "proposed marketing work, and ask them to review the attached proposal "
        "and book a call. Tone: warm_professional. Max ~280 words."
    ),
    EmailType.STRATEGIC_PARTNERSHIP_PROPOSAL: (
        "Frame a long-term growth partnership, reference the research insights, "
        "and invite a strategy call. Tone: warm_professional. Max ~280 words."
    ),
    EmailType.BRAND_DISCOVERY_QUESTIONNAIRE: (
        "Invite them to complete a short brand discovery questionnaire; build "
        "curiosity and set expectations. Tone: warm_professional."
    ),
    EmailType.BRAND_IDENTITY_PROPOSAL: (
        "Share that brand identity concepts are ready and invite review + a "
        "feedback call. Tone: warm_professional."
    ),
    EmailType.AI_INTEGRATION_ASSESSMENT: (
        "Offer an AI/automation assessment, tie it to their tech pain points, "
        "and propose a scoping call. Tone: warm_professional."
    ),
    EmailType.CRM_SYSTEM_SETUP: (
        "Summarize the lead-management/CRM setup you will provide and offer a "
        "short setup session. Tone: warm_professional."
    ),
    EmailType.MEETING_CONFIRMATION: (
        "Confirm a meeting succinctly with date/time placeholder and what to "
        "expect. Tone: ongoing_conversation. Keep it short."
    ),
    EmailType.WEEKLY_PERFORMANCE_REPORT: (
        "Share that the weekly performance report is ready, frame results "
        "positively, and note next actions. Tone: ongoing_conversation."
    ),
    EmailType.GROWTH_MILESTONE_CELEBRATION: (
        "Congratulate the client on a milestone and reinforce the partnership. "
        "Tone: warm_professional."
    ),
}

_DEFAULT_GUIDANCE = (
    "Write a helpful, on-brand email appropriate to the type, with one clear "
    "call-to-action. Tone: warm_professional."
)


def build_communication_task(
    lead: Lead,
    email_type: EmailType,
    vertical: str,
    extra_context: Optional[str] = None,
) -> tuple[str, str]:
    """Return (task_description, expected_output) for an email draft."""
    c = lead.contact_info
    b = lead.business_info
    guidance = _EMAIL_TYPE_GUIDANCE.get(EmailType(email_type), _DEFAULT_GUIDANCE)

    description = (
        f"Draft a '{email_type}' email for Cravent's {vertical} vertical.\n\n"
        "RECIPIENT\n"
        "---------\n"
        f"Name: {c.full_name}\n"
        f"Company: {b.company_name}\n"
        f"Business: {b.description or 'not provided'}\n"
        f"Stated growth challenge: "
        f"{lead.interest.growth_challenge if lead.interest else 'not provided'}\n\n"
        "EMAIL INTENT\n"
        "------------\n"
        f"{guidance}\n\n"
        + (f"ADDITIONAL CONTEXT\n------------------\n{extra_context}\n\n"
           if extra_context else "")
        + "INSTRUCTIONS\n"
        "------------\n"
        "1. subject_line: clear and specific, include the company name.\n"
        "2. greeting: 'Dear <Name>,' for first contact or 'Hi <Name>,' for "
        "ongoing.\n"
        "3. body_sections: 2-4 short sections (types: intro, value_proposition, "
        "deliverables_list, next_steps, cta).\n"
        "4. call_to_action: exactly one clear next step.\n"
        "5. Do NOT include pricing, totals, or legal terms - refer to the "
        "attached proposal if relevant.\n"
        "6. Do NOT write a signature.\n"
        "7. No emojis. Set tone_used appropriately.\n"
        "8. Provide confidence_score and confidence_notes."
    )

    expected_output = (
        "A JSON object matching the CommunicationAIContent schema: subject_line, "
        "greeting, body_sections[] (each section_type + content), call_to_action, "
        "tone_used (formal|warm_professional|ongoing_conversation), "
        "confidence_score (0-1), confidence_notes."
    )
    return description, expected_output
