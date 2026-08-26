"""
MongoDB index definitions.

``ensure_indexes()`` is called once at startup. Creating indexes is idempotent —
MongoDB ignores an index that already exists — so this is safe to run on every
boot. Indexes are chosen to match the query patterns of later steps (filter by
status/vertical, look up children by lead_id, sort approval queue by SLA).
"""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING, IndexModel

from app.core.logging_config import get_logger
from app.database import collections as col

logger = get_logger(__name__)

# Per-collection index plans.
_INDEX_PLAN: dict[str, list[IndexModel]] = {
    col.LEAD_SUBMISSIONS: [
        IndexModel([("created_at", DESCENDING)], name="idx_created_desc"),
        IndexModel([("email", ASCENDING)], name="idx_email"),
        IndexModel([("linked_lead_id", ASCENDING)], name="idx_linked_lead"),
    ],
    col.LEADS: [
        IndexModel([("status", ASCENDING)], name="idx_status"),
        IndexModel([("priority", ASCENDING)], name="idx_priority"),
        IndexModel([("assigned_vertical", ASCENDING)], name="idx_vertical"),
        IndexModel([("lead_source", ASCENDING)], name="idx_source"),
        IndexModel([("created_at", DESCENDING)], name="idx_created_desc"),
        IndexModel([("business_info.company_name", ASCENDING)], name="idx_company"),
    ],
    col.RESEARCH_REPORTS: [
        IndexModel([("lead_id", ASCENDING)], name="idx_lead"),
        IndexModel([("generated_at", DESCENDING)], name="idx_generated_desc"),
    ],
    col.PROPOSALS: [
        IndexModel([("lead_id", ASCENDING)], name="idx_lead"),
        IndexModel([("status", ASCENDING)], name="idx_status"),
        IndexModel([("proposal_number", ASCENDING)], name="idx_proposal_number", unique=True),
    ],
    col.COMMUNICATION_DRAFTS: [
        IndexModel([("lead_id", ASCENDING)], name="idx_lead"),
        IndexModel([("status", ASCENDING)], name="idx_status"),
    ],
    col.WHATSAPP_DRAFTS: [
        IndexModel([("lead_id", ASCENDING)], name="idx_lead"),
        IndexModel([("status", ASCENDING)], name="idx_status"),
    ],
    col.APPROVAL_REQUESTS: [
        IndexModel([("status", ASCENDING)], name="idx_status"),
        IndexModel([("sla_deadline", ASCENDING)], name="idx_sla"),
        IndexModel([("reference_type", ASCENDING), ("reference_id", ASCENDING)],
                   name="idx_reference"),
        IndexModel([("lead_id", ASCENDING)], name="idx_lead"),
    ],
    col.ACTIVITY_LOGS: [
        IndexModel([("lead_id", ASCENDING)], name="idx_lead"),
        IndexModel([("event_type", ASCENDING)], name="idx_event"),
        IndexModel([("timestamp", DESCENDING)], name="idx_timestamp_desc"),
    ],
    col.CONFIG_OVERRIDES: [
        IndexModel([("type", ASCENDING), ("key", ASCENDING)],
                   name="idx_type_key", unique=True),
    ],
    col.MARKETING_CONTENT_DRAFTS: [
        IndexModel([("status", ASCENDING)], name="idx_status"),
        IndexModel([("platform", ASCENDING)], name="idx_platform"),
        IndexModel([("created_at", DESCENDING)], name="idx_created_desc"),
    ],
    col.MARKETING_TOUCHES: [
        IndexModel([("content_id", ASCENDING)], name="idx_content"),
        IndexModel([("lead_id", ASCENDING)], name="idx_lead"),
        IndexModel([("occurred_at", DESCENDING)], name="idx_occurred_desc"),
    ],
}


async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    """Create all configured indexes (idempotent)."""
    for collection_name, index_models in _INDEX_PLAN.items():
        if not index_models:
            continue
        await db[collection_name].create_indexes(index_models)
    logger.info("Ensured indexes on %d collections.", len(_INDEX_PLAN))
