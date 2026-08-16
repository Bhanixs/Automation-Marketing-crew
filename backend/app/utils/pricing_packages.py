"""
Predefined pricing packages for all four verticals.

This is the authoritative catalog. The Proposal Agent SELECTS a package from
here by name — it never invents pricing (a hard requirement). Prices are stored
as INR ranges (min/max, excluding GST) exactly as defined in the requirements;
``build_pricing_package`` turns a catalog entry into a concrete
``PricingPackage`` (with GST computed) for a proposal, defaulting to the minimum
price unless the CEO/agent overrides within the range.
"""

from __future__ import annotations

from typing import List, Optional

from pydantic import Field

from app.core.config import settings
from app.core.config_cache import get_config_cache
from app.core.exceptions import ValidationError
from app.schemas.common import AppBaseModel, ServiceVertical
from app.schemas.config_override import ConfigOverrideType
from app.schemas.proposal import DeliveryTimeline, PricingPackage

# Admin-editable fields for a pricing package override (see admin panel).
_OVERRIDABLE_FIELDS = {"name", "price_min_inr", "price_max_inr", "deliverables"}


class PackageCatalogEntry(AppBaseModel):
    """A predefined package definition (price as a range, ex-GST)."""

    key: str
    name: str
    vertical: ServiceVertical
    price_min_inr: float = Field(ge=0)
    price_max_inr: float = Field(ge=0)
    deliverables: List[str]
    default_timeline: DeliveryTimeline
    is_recurring_monthly: bool = False
    notes: Optional[str] = None


# --- Catalog (verbatim from the requirements pricing tables) --------------
_CATALOG: list[PackageCatalogEntry] = [
    # VERTICAL 1: BRANDING
    PackageCatalogEntry(
        key="branding_brand_audit", name="Brand Audit",
        vertical=ServiceVertical.BRANDING,
        price_min_inr=25_000, price_max_inr=40_000,
        deliverables=["Brand analysis", "Positioning report", "3 recommendations"],
        default_timeline=DeliveryTimeline.DAYS_30,
    ),
    PackageCatalogEntry(
        key="branding_logo_identity", name="Logo & Identity",
        vertical=ServiceVertical.BRANDING,
        price_min_inr=50_000, price_max_inr=80_000,
        deliverables=["3 logo concepts", "Color palette", "Typography",
                      "Brand guidelines PDF"],
        default_timeline=DeliveryTimeline.DAYS_45,
    ),
    PackageCatalogEntry(
        key="branding_full_rebranding", name="Full Rebranding",
        vertical=ServiceVertical.BRANDING,
        price_min_inr=150_000, price_max_inr=300_000,
        deliverables=["Complete visual identity", "Brand voice",
                      "Website refresh", "Social media templates"],
        default_timeline=DeliveryTimeline.DAYS_60,
    ),

    # VERTICAL 2: MARKETING (monthly retainers)
    PackageCatalogEntry(
        key="marketing_starter", name="Starter",
        vertical=ServiceVertical.MARKETING,
        price_min_inr=25_000, price_max_inr=40_000,
        deliverables=["8 social media posts/month", "1 ad campaign",
                      "Monthly report"],
        default_timeline=DeliveryTimeline.DAYS_30, is_recurring_monthly=True,
    ),
    PackageCatalogEntry(
        key="marketing_growth", name="Growth",
        vertical=ServiceVertical.MARKETING,
        price_min_inr=50_000, price_max_inr=75_000,
        deliverables=["12 posts/month", "2 ad campaigns", "Email marketing",
                      "Bi-weekly report"],
        default_timeline=DeliveryTimeline.DAYS_30, is_recurring_monthly=True,
    ),
    PackageCatalogEntry(
        key="marketing_enterprise", name="Enterprise",
        vertical=ServiceVertical.MARKETING,
        price_min_inr=100_000, price_max_inr=100_000,
        deliverables=["20 posts/month", "4 ad campaigns",
                      "Full funnel management", "Weekly report"],
        default_timeline=DeliveryTimeline.DAYS_30, is_recurring_monthly=True,
        notes="Starting price; scales with scope (₹1,00,000+).",
    ),

    # VERTICAL 3: STRATEGIC SUPPORT
    PackageCatalogEntry(
        key="strategic_growth_audit", name="Growth Audit",
        vertical=ServiceVertical.STRATEGIC,
        price_min_inr=40_000, price_max_inr=60_000,
        deliverables=["Business analysis", "Growth roadmap",
                      "5 actionable recommendations"],
        default_timeline=DeliveryTimeline.DAYS_30,
    ),
    PackageCatalogEntry(
        key="strategic_partnership_engagement", name="Partnership Engagement",
        vertical=ServiceVertical.STRATEGIC,
        price_min_inr=100_000, price_max_inr=200_000,
        deliverables=["Monthly strategy sessions", "Competitor analysis",
                      "Performance reviews"],
        default_timeline=DeliveryTimeline.DAYS_30, is_recurring_monthly=True,
    ),
    PackageCatalogEntry(
        key="strategic_market_entry", name="Market Entry Strategy",
        vertical=ServiceVertical.STRATEGIC,
        price_min_inr=150_000, price_max_inr=300_000,
        deliverables=["Market research", "Positioning strategy", "Launch plan"],
        default_timeline=DeliveryTimeline.DAYS_60,
    ),

    # VERTICAL 4: TECHNOLOGY
    PackageCatalogEntry(
        key="technology_ai_assessment", name="AI Integration Assessment",
        vertical=ServiceVertical.TECHNOLOGY,
        price_min_inr=30_000, price_max_inr=50_000,
        deliverables=["Tech audit", "Automation opportunities",
                      "Tool recommendations"],
        default_timeline=DeliveryTimeline.DAYS_30,
    ),
    PackageCatalogEntry(
        key="technology_crm_setup", name="CRM/Lead System Setup",
        vertical=ServiceVertical.TECHNOLOGY,
        price_min_inr=40_000, price_max_inr=70_000,
        deliverables=["CRM/Sheets template", "Workflow setup",
                      "Training session"],
        default_timeline=DeliveryTimeline.DAYS_45,
    ),
    PackageCatalogEntry(
        key="technology_full_stack", name="Full Tech Stack Implementation",
        vertical=ServiceVertical.TECHNOLOGY,
        price_min_inr=150_000, price_max_inr=150_000,
        deliverables=["Website", "CRM", "Email", "Automation",
                      "AI agent setup"],
        default_timeline=DeliveryTimeline.DAYS_60,
        notes="Starting price; scales with scope (₹1,50,000+).",
    ),
]

# Fast lookup by key (source of truth for hardcoded defaults).
_BY_KEY = {e.key: e for e in _CATALOG}


def _with_override(entry: PackageCatalogEntry) -> PackageCatalogEntry:
    """Merge any admin override for this key onto the hardcoded default."""
    patch = get_config_cache().get(ConfigOverrideType.PRICING_PACKAGE, entry.key)
    if not patch:
        return entry
    safe_patch = {k: v for k, v in patch.items() if k in _OVERRIDABLE_FIELDS}
    return entry.model_copy(update=safe_patch) if safe_patch else entry


def all_packages() -> list[PackageCatalogEntry]:
    """Return every catalog entry, with admin overrides applied."""
    return [_with_override(e) for e in _CATALOG]


def get_packages_for_vertical(vertical: ServiceVertical | str) -> list[PackageCatalogEntry]:
    """Return all packages for a vertical (accepts enum or value string)."""
    value = vertical.value if isinstance(vertical, ServiceVertical) else str(vertical)
    return [_with_override(e) for e in _CATALOG if e.vertical == value]


def get_package_by_name(name: str) -> Optional[PackageCatalogEntry]:
    """Look up a package by display name (case-insensitive).

    Matches against the *current* (override-applied) name, so a renamed
    package is still findable by its new name — and also by its original
    name, so in-flight references don't break mid-edit.
    """
    target = name.strip().lower()
    for entry in _CATALOG:
        current = _with_override(entry)
        if entry.name.lower() == target or current.name.lower() == target:
            return current
    return None


def get_package_by_key(key: str) -> Optional[PackageCatalogEntry]:
    """Look up a package by its stable key, with admin overrides applied."""
    entry = _BY_KEY.get(key)
    return _with_override(entry) if entry else None


def get_default_package_by_key(key: str) -> Optional[PackageCatalogEntry]:
    """The hardcoded default entry (no admin override applied) — admin panel read."""
    return _BY_KEY.get(key)


def build_pricing_package(
    entry: PackageCatalogEntry,
    *,
    base_price_inr: Optional[float] = None,
    gst_percentage: Optional[float] = None,
) -> PricingPackage:
    """Turn a catalog entry into a concrete PricingPackage with GST computed.

    Args:
        entry: The selected catalog entry.
        base_price_inr: Ex-GST price to quote. Defaults to the package minimum.
            Must fall within [price_min_inr, price_max_inr].
        gst_percentage: Override GST %; defaults to the configured rate (18%).

    Raises:
        ValidationError: if base_price_inr is outside the allowed range.
    """
    base = entry.price_min_inr if base_price_inr is None else float(base_price_inr)
    if not (entry.price_min_inr <= base <= max(entry.price_max_inr, entry.price_min_inr)):
        raise ValidationError(
            f"Price {base} is outside the allowed range for '{entry.name}' "
            f"({entry.price_min_inr}-{entry.price_max_inr})."
        )

    gst_pct = settings.DEFAULT_GST_PERCENTAGE if gst_percentage is None else gst_percentage
    gst_amount = round(base * gst_pct / 100.0, 2)
    total = round(base + gst_amount, 2)

    return PricingPackage(
        package_name=entry.name,
        vertical=entry.vertical,
        price_inr_excl_gst=base,
        gst_percentage=gst_pct,
        gst_amount=gst_amount,
        price_inr_incl_gst=total,
        deliverables=entry.deliverables,
        timeline=entry.default_timeline,
        is_recurring_monthly=entry.is_recurring_monthly,
        notes=entry.notes,
    )
