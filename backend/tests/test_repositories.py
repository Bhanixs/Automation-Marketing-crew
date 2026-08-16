"""
STEP 5 verification tests — database repositories (integration).

These hit the REAL MongoDB configured in .env. Each test cleans up after itself
(creates then deletes its documents). If MONGODB_URI is not set, the whole
module is skipped. Run with:  pytest -q tests/test_repositories.py
"""

from __future__ import annotations

import pytest
import pytest_asyncio

from app.core.config import settings
from app.database.connection import close_mongo_connection, connect_to_mongo
from app.database.repositories import (
    ActivityLogRepository,
    ConfigOverrideRepository,
    LeadRepository,
    ProposalRepository,
)
from app.schemas.approval import ActivityEventType
from app.schemas.common import ServiceVertical
from app.schemas.config_override import ConfigOverrideType
from app.schemas.lead import (
    Lead,
    LeadPriority,
    LeadQualificationResult,
    LeadStatus,
)

pytestmark = pytest.mark.skipif(
    not settings.MONGODB_URI, reason="MONGODB_URI not configured"
)


@pytest_asyncio.fixture
async def mongo():
    await connect_to_mongo()
    yield
    await close_mongo_connection()


async def test_lead_crud_roundtrip(mongo):
    repo = LeadRepository()
    lead = Lead(
        contact_info={"full_name": "Test User", "email": "test@example.com"},
        business_info={"company_name": "Test Co"},
        lead_source="website_form",
    )
    created = await repo.create(lead)
    assert created.id, "create should assign an id"

    try:
        fetched = await repo.get(created.id)
        assert fetched is not None
        assert fetched.business_info.company_name == "Test Co"
        assert fetched.status == LeadStatus.NEW.value

        # Apply a qualification result.
        qualification = LeadQualificationResult(
            is_qualified=True,
            priority=LeadPriority.HIGH,
            recommended_vertical=ServiceVertical.MARKETING,
            icp_match_score=0.82,
            qualification_notes="Strong ICP match.",
            confidence_score=0.9,
            confidence_notes="clear signals",
        )
        updated = await repo.set_qualification(created.id, qualification)
        assert updated is not None
        assert updated.priority == "high"
        assert updated.assigned_vertical == "marketing"

        # Status filter should include our lead.
        listed = await repo.list_by_status(LeadStatus.NEW, limit=100)
        assert any(item.id == created.id for item in listed)
    finally:
        assert await repo.delete(created.id) is True
        assert await repo.get(created.id) is None


async def test_proposal_number_is_unique_and_increments(mongo):
    repo = ProposalRepository()
    first = await repo.next_proposal_number()
    second = await repo.next_proposal_number()
    assert first.startswith("CRV-")
    assert first != second


async def test_activity_log_create_and_cleanup(mongo):
    repo = ActivityLogRepository()
    entry = await repo.log(
        event_type=ActivityEventType.LEAD_CREATED,
        input_summary="test input",
        output_summary="test output",
        lead_id="test-lead-id",
        agent_name="test_runner",
    )
    assert entry.id
    fetched = await repo.get(entry.id)
    assert fetched is not None and fetched.event_type == "lead_created"
    assert await repo.delete(entry.id) is True


async def test_config_override_set_and_revert(mongo):
    repo = ConfigOverrideRepository()
    key = "test_pricing_key_qa"

    try:
        # First save: no prior history.
        first = await repo.set_override(
            ConfigOverrideType.PRICING_PACKAGE, key,
            {"price_min_inr": 30000}, updated_by="qa_test",
        )
        assert first.value == {"price_min_inr": 30000}
        assert first.history == []

        # Second save: previous value moves into history.
        second = await repo.set_override(
            ConfigOverrideType.PRICING_PACKAGE, key,
            {"price_min_inr": 45000}, updated_by="qa_test",
        )
        assert second.value == {"price_min_inr": 45000}
        assert len(second.history) == 1

        fetched = await repo.get_by_key(ConfigOverrideType.PRICING_PACKAGE, key)
        assert fetched is not None and fetched.value == {"price_min_inr": 45000}

        # Revert: the historical value comes back, history shrinks.
        reverted = await repo.revert_last(ConfigOverrideType.PRICING_PACKAGE, key)
        assert reverted is not None
        assert reverted.value == {"price_min_inr": 30000}
        assert reverted.history == []
    finally:
        existing = await repo.get_by_key(ConfigOverrideType.PRICING_PACKAGE, key)
        if existing:
            assert await repo.delete(existing.id) is True


async def test_config_cache_reload_reads_real_saved_overrides(mongo):
    """Regression test: reload() previously crashed on override.type (a plain
    str, since AppBaseModel uses use_enum_values=True) because it called
    .value on it as if it were still an enum instance.
    """
    from app.core.config_cache import get_config_cache

    repo = ConfigOverrideRepository()
    key = "test_cache_reload_qa"
    await repo.set_override(
        ConfigOverrideType.LEGAL_CLAUSE, key,
        {"industry_specific_clause": "QA reload test clause."}, updated_by="qa_test",
    )
    try:
        cache = get_config_cache()
        await cache.reload()  # must not raise
        assert cache.get(ConfigOverrideType.LEGAL_CLAUSE, key) == {
            "industry_specific_clause": "QA reload test clause."
        }
    finally:
        existing = await repo.get_by_key(ConfigOverrideType.LEGAL_CLAUSE, key)
        if existing:
            assert await repo.delete(existing.id) is True
        await cache.reload()  # leave the process-wide cache clean for other tests
