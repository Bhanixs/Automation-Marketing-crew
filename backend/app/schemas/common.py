"""
Shared schema building blocks.

Every model in the system inherits from one of these bases so behavior is
consistent:

  * ``AppBaseModel``    — base config for all models (enum values, alias support).
  * ``MongoBaseModel``  — adds ``id`` (mapped to Mongo's ``_id``) + timestamps,
                          for documents that are persisted.
  * ``ConfidenceMixin`` — ``confidence_score`` + ``confidence_notes`` required on
                          every AI-generated output (spec requirement so the CEO
                          knows how much to trust a draft).

Cross-domain enums (the four service verticals) live here because Lead,
Research, Proposal, and Communication all reference them.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


def utcnow() -> datetime:
    """Timezone-aware UTC timestamp (avoids naive-datetime pitfalls)."""
    return datetime.now(timezone.utc)


class ServiceVertical(str, Enum):
    """Cravent's four service verticals."""

    BRANDING = "branding"
    MARKETING = "marketing"
    STRATEGIC = "strategic"
    TECHNOLOGY = "technology"


class AppBaseModel(BaseModel):
    """Base config shared by every model in the application."""

    model_config = ConfigDict(
        populate_by_name=True,   # allow both field name and alias on input
        use_enum_values=True,    # store/serialize enums as their string values
        extra="ignore",          # tolerate unexpected keys from the LLM/DB
        str_strip_whitespace=True,
    )


class MongoBaseModel(AppBaseModel):
    """Base for persisted documents: string id (<-> Mongo _id) + timestamps."""

    id: Optional[str] = Field(default=None, alias="_id")
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class ConfidenceMixin(BaseModel):
    """Mixin for AI outputs — forces an explicit self-assessed confidence."""

    confidence_score: float = Field(
        ge=0.0, le=1.0,
        description="Model's self-assessed confidence in this output (0-1).",
    )
    confidence_notes: str = Field(
        description="Brief explanation of the confidence level / caveats.",
    )
