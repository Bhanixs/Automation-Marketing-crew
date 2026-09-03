"""
Shared Cravent brand voice.

Single source so the Marketing Content Agent and Communication Agent prompts
can't drift from each other independently, as they previously did when each
kept its own copy of the voice description. Canonical definition, rationale,
and known gaps (visual identity, brand corpus) live in
docs/BRAND_GUIDELINES.md - update that first, then bring this file in line.
"""

from __future__ import annotations

BRAND_AGENCY_DESCRIPTION = (
    "Cravent, a digital marketing and growth agency in Puducherry, India"
)

BRAND_VOICE_TRAITS = (
    "Brand voice: professional but warm (not stiff), confident, "
    "partnership-focused, grounded in real work - never salesy or hypey. "
    "Lead with a real insight, a real question, or a real result, never "
    "generic advice. NO emojis."
)
