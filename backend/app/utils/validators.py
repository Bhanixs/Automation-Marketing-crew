"""
Small, reusable input/format helpers used across services.

Kept deliberately dependency-free and pure so they are trivial to unit test and
safe to call from anywhere (agents, services, repositories).
"""

from __future__ import annotations

import re
from datetime import datetime, timezone


def normalize_indian_phone(raw: str) -> str:
    """Normalize an Indian phone number to '+91XXXXXXXXXX' best-effort.

    Strips spaces, dashes, and parentheses. If the result is a bare 10-digit
    number it is prefixed with +91. Numbers that already start with '+' or a
    country code are preserved (only separators removed). Non-numeric input is
    returned stripped.
    """
    if not raw:
        return raw
    cleaned = re.sub(r"[\s\-()]", "", raw.strip())
    if cleaned.startswith("+"):
        return cleaned
    digits = re.sub(r"\D", "", cleaned)
    if len(digits) == 10:
        return f"+91{digits}"
    if len(digits) == 12 and digits.startswith("91"):
        return f"+{digits}"
    return cleaned


def format_proposal_number(sequence: int, when: datetime | None = None) -> str:
    """Build a proposal number like 'CRV-2026-0007'.

    The sequence (a monotonically increasing counter, supplied by the proposal
    repository) is zero-padded to 4 digits.
    """
    year = (when or datetime.now(timezone.utc)).year
    return f"CRV-{year}-{sequence:04d}"


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    """Clamp a number into the [low, high] range."""
    return max(low, min(high, value))


def truncate(text: str, max_len: int = 200) -> str:
    """Truncate text for compact log/summary fields, adding an ellipsis."""
    if text is None:
        return ""
    text = text.strip()
    return text if len(text) <= max_len else text[: max_len - 1].rstrip() + "…"
