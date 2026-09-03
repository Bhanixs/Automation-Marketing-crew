"""
Admin config panel API — pricing, legal clauses, and agent prompt content.

Every route here requires the ``admin`` role (see core/auth.py). A save
writes to the ``config_overrides`` collection and immediately reloads the
in-memory config cache, so the change takes effect on the very next
agent/proposal call — no redeploy needed.

  GET  /admin/pricing                          — full catalog (defaults + overrides)
  PUT  /admin/pricing/{key}                     — set an override
  POST /admin/pricing/{key}/revert              — undo the last edit

  GET  /admin/legal-clauses                     — mandatory + all vertical clauses
  PUT  /admin/legal-clauses/mandatory           — set mandatory-clause overrides
  PUT  /admin/legal-clauses/vertical/{vertical} — set a vertical's industry clause
  POST /admin/legal-clauses/{key}/revert        — undo the last edit (key = "mandatory" or "vertical:<v>")

  GET  /admin/prompts                           — every agent's current + default backstory
  PUT  /admin/prompts/{agent_name}               — set an agent's backstory override
  POST /admin/prompts/{agent_name}/revert        — undo the last edit

  GET  /admin/marketing-strategy                 — ICP, content-pillar ratios, cadence, MQL/SQL thresholds
  PUT  /admin/marketing-strategy                 — set a marketing-strategy override
  POST /admin/marketing-strategy/revert          — undo the last edit
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.auth import CurrentUser, require_admin
from app.core.config_cache import get_config_cache
from app.core.exceptions import NotFoundError, ValidationError
from app.database.repositories import ConfigOverrideRepository
from app.prompts.communication_prompts import COMMUNICATION_BACKSTORY
from app.prompts.lead_qualification_prompts import QUALIFICATION_BACKSTORY
from app.prompts.proposal_prompts import PROPOSAL_BACKSTORY
from app.prompts.research_prompts import RESEARCH_BACKSTORY
from app.schemas.common import ServiceVertical
from app.schemas.config_override import ConfigOverrideType
from app.utils.legal_clauses import mandatory_clause_defaults, vertical_clause_default
from app.utils.marketing_strategy import (
    LinkedInEngagementCaptureMode,
    get_default_marketing_strategy,
    get_marketing_strategy,
)
from app.utils.pricing_packages import all_packages, get_default_package_by_key

router = APIRouter(dependencies=[Depends(require_admin)])

_AGENT_DEFAULTS = {
    "lead_intelligence_agent": QUALIFICATION_BACKSTORY,
    "research_agent": RESEARCH_BACKSTORY,
    "proposal_agent": PROPOSAL_BACKSTORY,
    "communication_agent": COMMUNICATION_BACKSTORY,
}


async def _reload_cache() -> None:
    await get_config_cache().reload()


# --- Pricing ---------------------------------------------------------------
class PricingOverrideBody(BaseModel):
    name: Optional[str] = None
    price_min_inr: Optional[float] = Field(default=None, ge=0)
    price_max_inr: Optional[float] = Field(default=None, ge=0)
    deliverables: Optional[list[str]] = None


@router.get("/pricing", summary="Full pricing catalog (current values, override-applied)")
async def list_pricing() -> dict:
    return {"items": [p.model_dump(mode="json") for p in all_packages()]}


@router.put("/pricing/{key}", summary="Override a pricing package")
async def update_pricing(
    key: str, body: PricingOverrideBody, user: CurrentUser = Depends(require_admin)
) -> dict:
    if get_default_package_by_key(key) is None:
        raise NotFoundError(f"No pricing package with key '{key}'.")
    patch = {k: v for k, v in body.model_dump().items() if v is not None}
    if not patch:
        raise ValidationError("Provide at least one field to override.")
    if (
        "price_min_inr" in patch and "price_max_inr" in patch
        and patch["price_min_inr"] > patch["price_max_inr"]
    ):
        raise ValidationError("price_min_inr cannot exceed price_max_inr.")

    await ConfigOverrideRepository().set_override(
        ConfigOverrideType.PRICING_PACKAGE, key, patch, updated_by=user.display_name
    )
    await _reload_cache()
    return {"key": key, "current": _current_package(key)}


def _current_package(key: str) -> dict:
    from app.utils.pricing_packages import get_package_by_key
    entry = get_package_by_key(key)
    return entry.model_dump(mode="json") if entry else {}


@router.post("/pricing/{key}/revert", summary="Undo the last edit to a pricing package")
async def revert_pricing(key: str) -> dict:
    reverted = await ConfigOverrideRepository().revert_last(ConfigOverrideType.PRICING_PACKAGE, key)
    if reverted is None:
        raise NotFoundError(f"No edit history for pricing package '{key}'.")
    await _reload_cache()
    return {"key": key, "current": _current_package(key)}


# --- Legal clauses -----------------------------------------------------------
class MandatoryClausesBody(BaseModel):
    validity_period: Optional[str] = None
    payment_terms: Optional[str] = None
    confidentiality: Optional[str] = None
    intellectual_property: Optional[str] = None
    termination_clause: Optional[str] = None
    limitation_of_liability: Optional[str] = None
    scope_changes: Optional[str] = None
    approval_process: Optional[str] = None


class VerticalClauseBody(BaseModel):
    industry_specific_clause: str


@router.get("/legal-clauses", summary="Mandatory + vertical-specific clauses (current values)")
async def list_legal_clauses() -> dict:
    from app.utils.legal_clauses import build_legal_clauses

    mandatory = build_legal_clauses(ServiceVertical.MARKETING).model_dump(
        mode="json", include=set(mandatory_clause_defaults().keys())
    )
    cache = get_config_cache()
    verticals = {}
    for v in ServiceVertical:
        override = cache.get(ConfigOverrideType.LEGAL_CLAUSE, f"vertical:{v.value}")
        verticals[v.value] = override.get("industry_specific_clause") or vertical_clause_default(v)
    return {"mandatory": mandatory, "vertical_clauses": verticals}


@router.put("/legal-clauses/mandatory", summary="Override mandatory clause text")
async def update_mandatory_clauses(
    body: MandatoryClausesBody, user: CurrentUser = Depends(require_admin)
) -> dict:
    patch = {k: v for k, v in body.model_dump().items() if v is not None and v.strip()}
    if not patch:
        raise ValidationError("Provide at least one clause to override.")
    await ConfigOverrideRepository().set_override(
        ConfigOverrideType.LEGAL_CLAUSE, "mandatory", patch, updated_by=user.display_name
    )
    await _reload_cache()
    return {"key": "mandatory", "current": get_config_cache().get(ConfigOverrideType.LEGAL_CLAUSE, "mandatory")}


@router.put("/legal-clauses/vertical/{vertical}", summary="Override a vertical's industry-specific clause")
async def update_vertical_clause(
    vertical: ServiceVertical, body: VerticalClauseBody, user: CurrentUser = Depends(require_admin)
) -> dict:
    key = f"vertical:{vertical.value}"
    await ConfigOverrideRepository().set_override(
        ConfigOverrideType.LEGAL_CLAUSE, key, body.model_dump(), updated_by=user.display_name
    )
    await _reload_cache()
    return {"key": key, "current": get_config_cache().get(ConfigOverrideType.LEGAL_CLAUSE, key)}


@router.post("/legal-clauses/{key}/revert", summary="Undo the last edit ('mandatory' or 'vertical:<v>')")
async def revert_legal_clause(key: str) -> dict:
    reverted = await ConfigOverrideRepository().revert_last(ConfigOverrideType.LEGAL_CLAUSE, key)
    if reverted is None:
        raise NotFoundError(f"No edit history for legal clause key '{key}'.")
    await _reload_cache()
    return {"key": key, "current": get_config_cache().get(ConfigOverrideType.LEGAL_CLAUSE, key)}


# --- Prompt backstory --------------------------------------------------------
class PromptBackstoryBody(BaseModel):
    backstory: str


@router.get("/prompts", summary="Every agent's current + default backstory")
async def list_prompts() -> dict:
    cache = get_config_cache()
    items = []
    for agent_name, default in _AGENT_DEFAULTS.items():
        override = cache.get(ConfigOverrideType.PROMPT_BLOCK, agent_name).get("backstory")
        items.append({
            "agent_name": agent_name,
            "default_backstory": default,
            "current_backstory": override or default,
            "is_overridden": bool(override),
        })
    return {"items": items}


@router.put("/prompts/{agent_name}", summary="Override an agent's backstory")
async def update_prompt(
    agent_name: str, body: PromptBackstoryBody, user: CurrentUser = Depends(require_admin)
) -> dict:
    if agent_name not in _AGENT_DEFAULTS:
        raise NotFoundError(f"Unknown agent '{agent_name}'.")
    if not body.backstory.strip():
        raise ValidationError("Backstory cannot be empty.")
    await ConfigOverrideRepository().set_override(
        ConfigOverrideType.PROMPT_BLOCK, agent_name,
        {"backstory": body.backstory}, updated_by=user.display_name,
    )
    await _reload_cache()
    return {"agent_name": agent_name, "current_backstory": body.backstory}


@router.post("/prompts/{agent_name}/revert", summary="Undo the last edit to an agent's backstory")
async def revert_prompt(agent_name: str) -> dict:
    if agent_name not in _AGENT_DEFAULTS:
        raise NotFoundError(f"Unknown agent '{agent_name}'.")
    reverted = await ConfigOverrideRepository().revert_last(ConfigOverrideType.PROMPT_BLOCK, agent_name)
    if reverted is None:
        raise NotFoundError(f"No edit history for agent '{agent_name}'.")
    await _reload_cache()
    current = get_config_cache().get(ConfigOverrideType.PROMPT_BLOCK, agent_name).get("backstory")
    return {"agent_name": agent_name, "current_backstory": current or _AGENT_DEFAULTS[agent_name]}


# --- Marketing strategy (Phase 7.0) ------------------------------------------
_MARKETING_STRATEGY_KEY = "default"


class MarketingStrategyBody(BaseModel):
    icp_definition: Optional[str] = None
    content_pillar_ratios: Optional[dict[str, float]] = None
    posting_cadence: Optional[dict[str, str]] = None
    mql_threshold: Optional[float] = Field(default=None, ge=0, le=100)
    fit_weight_max: Optional[float] = Field(default=None, ge=0)
    intent_weight_max: Optional[float] = Field(default=None, ge=0)
    scheduler_tool: Optional[str] = None
    analytics_tool: Optional[str] = None
    linkedin_engagement_capture_mode: Optional[LinkedInEngagementCaptureMode] = None
    linkedin_automation_risk_accepted: Optional[bool] = None


@router.get(
    "/marketing-strategy",
    summary="Current marketing strategy (ICP, content mix, cadence, MQL/SQL thresholds)",
)
async def get_marketing_strategy_route() -> dict:
    return {
        "current": get_marketing_strategy().model_dump(mode="json"),
        "default": get_default_marketing_strategy().model_dump(mode="json"),
    }


@router.put("/marketing-strategy", summary="Override the marketing strategy")
async def update_marketing_strategy(
    body: MarketingStrategyBody, user: CurrentUser = Depends(require_admin)
) -> dict:
    # mode="json" so the enum field is stored as its plain string value, same
    # convention as every other persisted field in this app.
    patch = {k: v for k, v in body.model_dump(mode="json").items() if v is not None}
    if not patch:
        raise ValidationError("Provide at least one field to override.")
    if "content_pillar_ratios" in patch:
        total = sum(patch["content_pillar_ratios"].values())
        if abs(total - 100.0) > 0.01:
            raise ValidationError(f"content_pillar_ratios must sum to 100 (got {total}).")

    await ConfigOverrideRepository().set_override(
        ConfigOverrideType.MARKETING_STRATEGY, _MARKETING_STRATEGY_KEY, patch,
        updated_by=user.display_name,
    )
    await _reload_cache()
    return {"current": get_marketing_strategy().model_dump(mode="json")}


@router.post("/marketing-strategy/revert", summary="Undo the last edit to the marketing strategy")
async def revert_marketing_strategy() -> dict:
    reverted = await ConfigOverrideRepository().revert_last(
        ConfigOverrideType.MARKETING_STRATEGY, _MARKETING_STRATEGY_KEY
    )
    if reverted is None:
        raise NotFoundError("No edit history for the marketing strategy.")
    await _reload_cache()
    return {"current": get_marketing_strategy().model_dump(mode="json")}
