"""
Admin-editable config overrides (pricing, legal clauses, prompt content).

A ``ConfigOverride`` is a small, keyed patch on top of the hardcoded defaults
in ``utils/pricing_packages.py``, ``utils/legal_clauses.py``, and the
``prompts/*.py`` modules — it is never a full replacement. If nothing is
overridden for a given key, the system behaves exactly as it did before this
existed (empty DB = pure hardcoded behavior). This means there is no seed
migration step: an admin only ever needs to touch the specific fields they
want to change.

Every save keeps the previous value in ``history`` (bounded to the last 10)
so a bad edit is a one-click revert, not a support ticket. There's no
separate draft/publish step in this v1 — a save takes effect on the next
agent/pricing call — but the history array means nothing is ever silently
lost.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import Field

from app.schemas.common import MongoBaseModel


class ConfigOverrideType(str, Enum):
    PRICING_PACKAGE = "pricing_package"
    LEGAL_CLAUSE = "legal_clause"
    PROMPT_BLOCK = "prompt_block"
    MARKETING_STRATEGY = "marketing_strategy"


class ConfigOverrideHistoryEntry(MongoBaseModel):
    value: dict[str, Any]
    replaced_by: Optional[str] = None  # who made the change that superseded this


class ConfigOverride(MongoBaseModel):
    """One admin-editable override, keyed by (type, key)."""

    type: ConfigOverrideType
    key: str = Field(description="e.g. 'branding_brand_audit', 'mandatory', 'communication'")
    value: dict[str, Any] = Field(
        description="Partial patch merged onto the hardcoded default for this key."
    )
    updated_by: Optional[str] = None
    history: list[ConfigOverrideHistoryEntry] = Field(default_factory=list)
