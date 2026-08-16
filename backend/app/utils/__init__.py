"""Shared utilities: pricing packages, legal clauses, lead scoring, validators."""

from app.utils.lead_scoring import compute_lead_score
from app.utils.legal_clauses import build_legal_clauses
from app.utils.pricing_packages import (
    PackageCatalogEntry,
    all_packages,
    build_pricing_package,
    get_package_by_key,
    get_package_by_name,
    get_packages_for_vertical,
)
from app.utils.validators import (
    clamp,
    format_proposal_number,
    normalize_indian_phone,
    truncate,
)

__all__ = [
    # pricing
    "PackageCatalogEntry", "all_packages", "build_pricing_package",
    "get_package_by_key", "get_package_by_name", "get_packages_for_vertical",
    # legal
    "build_legal_clauses",
    # lead scoring
    "compute_lead_score",
    # validators
    "clamp", "format_proposal_number", "normalize_indian_phone", "truncate",
]
