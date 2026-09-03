"""
Prompts for the Marketing Content Agent (Phase 7.1).

Reuses Cravent's brand voice (same agency, same tone as the Communication
Agent) but for outbound, audience-facing content rather than a reply to one
lead. Platform + purpose together steer length/format; vertical steers which
service angle to write toward.
"""

from __future__ import annotations

from typing import Optional

from app.prompts.brand import BRAND_AGENCY_DESCRIPTION, BRAND_VOICE_TRAITS
from app.schemas.marketing_content import ContentPlatform, ContentPurpose
from app.utils.marketing_strategy import get_marketing_strategy

MARKETING_CONTENT_ROLE = "Content Marketing Specialist"

MARKETING_CONTENT_GOAL = (
    "Write a single, on-brand piece of outbound content for the given platform "
    "and vertical that earns genuine attention — never generic filler — and "
    "moves the reader one step closer to a discovery conversation."
)

MARKETING_CONTENT_BACKSTORY = (
    f"You write outbound content for {BRAND_AGENCY_DESCRIPTION}. "
    f"{BRAND_VOICE_TRAITS} Same voice as Cravent's client emails, just aimed "
    "at an audience instead of one person. NO generic '5 tips to grow your "
    "business' filler - write like someone who actually does this work for "
    "clients. Keep LinkedIn posts skimmable: short lines, no walls of text."
)

# Hook formulas as *inspiration for structure*, not fill-in-the-blank templates —
# the agent should write an original hook in this shape, never these exact words.
# Reference: common LinkedIn hook patterns that earn the "see more" click.
_LINKEDIN_HOOK_PATTERNS = (
    "\"I [did/tried/measured] X and here's what happened:\" | "
    "\"Most [audience] think X. They're wrong. Here's why:\" | "
    "\"[N] things I wish I knew before [doing X]:\" | "
    "\"Stop doing X. Do this instead:\" | "
    "\"The biggest mistake [audience] make with X:\""
)

_PLATFORM_GUIDANCE: dict[ContentPlatform, str] = {
    ContentPlatform.LINKEDIN: (
        "LinkedIn post. 80-200 words, short punchy lines (not paragraphs), "
        "a strong hook as the first line (it's the only part shown before "
        "'see more'). End with a question or clear CTA to drive comments. "
        f"Hook pattern reference (write an original hook in one of these "
        f"shapes, never reuse the exact wording): {_LINKEDIN_HOOK_PATTERNS}. "
        "Hashtags: 3-5 total, tiered — 2-3 niche/specific to the vertical, "
        "1-2 broader industry tags. No generic spam tags like #business."
    ),
    ContentPlatform.WEBSITE_BLOG: (
        "Website blog post. 400-700 words, a clear headline, 3-5 short "
        "sections. Written for SEO but never at the expense of reading well. "
        "No hashtags."
    ),
    ContentPlatform.SEO_LANDING: (
        "SEO landing page copy. 250-400 words, headline states the outcome "
        "clearly, body addresses the reader's specific problem and how "
        "Cravent solves it, ends with one clear CTA. No hashtags."
    ),
}

_PURPOSE_GUIDANCE: dict[ContentPurpose, str] = {
    ContentPurpose.THOUGHT_LEADERSHIP: (
        "Share a genuine point of view or observation about the vertical - "
        "something a founder in this space would nod along to, not generic "
        "advice."
    ),
    ContentPurpose.BEHIND_THE_SCENES: (
        "Show a real, unfiltered piece of how Cravent actually works - a "
        "process step, a lesson from a real project (anonymized if needed), "
        "a tool/workflow decision - humanize the agency, don't sell anything "
        "in this piece."
    ),
    ContentPurpose.CASE_STUDY: (
        "Frame around a real or representative result (use placeholder "
        "figures like '[X]%' if no specific figure is given in the topic "
        "hint) - problem, what was done, outcome."
    ),
    ContentPurpose.SERVICE_AWARENESS: (
        "Make clear what Cravent does in this vertical and for whom, without "
        "reading like an ad - anchor it in a specific problem the reader "
        "recognizes."
    ),
    ContentPurpose.ENGAGEMENT_BAIT: (
        "Ask a genuinely interesting, specific question relevant to the "
        "vertical that invites real answers in the comments - not a hollow "
        "'agree?' poll."
    ),
}


def build_marketing_content_task(
    platform: ContentPlatform,
    purpose: ContentPurpose,
    vertical: str,
    topic_hint: Optional[str] = None,
) -> tuple[str, str]:
    """Return (task_description, expected_output) for a content draft."""
    platform_guidance = _PLATFORM_GUIDANCE[ContentPlatform(platform)]
    purpose_guidance = _PURPOSE_GUIDANCE[ContentPurpose(purpose)]
    # Admin-panel-editable, not code — see utils/marketing_strategy.py and
    # docs/IMPLEMENTATION_PLAN.md Phase 7.0.
    icp_definition = get_marketing_strategy().icp_definition

    description = (
        f"Write a '{platform}' piece of content for Cravent's {vertical} "
        "vertical.\n\n"
        "TARGET AUDIENCE (ICP, set by the admin panel)\n"
        "----------------------------------------------\n"
        f"{icp_definition}\n\n"
        "PLATFORM FORMAT\n"
        "---------------\n"
        f"{platform_guidance}\n\n"
        "CONTENT PURPOSE\n"
        "---------------\n"
        f"{purpose_guidance}\n\n"
        + (f"TOPIC STEER\n-----------\n{topic_hint}\n\n" if topic_hint else "")
        + "INSTRUCTIONS\n"
        "------------\n"
        "1. headline: the hook/title (first line for LinkedIn, H1 for blog/landing).\n"
        "2. body: the full content per the platform format above.\n"
        "3. hashtags: only for LinkedIn, 3-5, no '#' spam; empty list otherwise.\n"
        "4. suggested_cta: one clear next step for the reader, or null if the "
        "platform format doesn't call for one.\n"
        "5. No emojis. No generic listicle filler.\n"
        "6. Provide confidence_score and confidence_notes."
    )

    expected_output = (
        "A JSON object matching the MarketingContentAIContent schema: headline, "
        "body, hashtags[] (empty list if not LinkedIn), suggested_cta "
        "(nullable), confidence_score (0-1), confidence_notes."
    )
    return description, expected_output
