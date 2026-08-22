"""
Phase 6.3: response-time instrumentation (inbound lead -> first draft ready).

Mocks the repositories — no real DB, no real send. Verifies the metric is
computed correctly and only recorded once per lead.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest

from app.schemas.lead import BusinessInfo, ContactInfo, Lead, LeadSource
from app.utils.response_time import record_first_draft_response_time


def _lead(**overrides) -> Lead:
    defaults = dict(
        id="lead123",
        contact_info=ContactInfo(full_name="Priya Sharma", phone="+918073946496"),
        business_info=BusinessInfo(company_name="Priya's Bakery"),
        lead_source=LeadSource.WHATSAPP,
        created_at=datetime.now(timezone.utc) - timedelta(seconds=42),
    )
    defaults.update(overrides)
    return Lead(**defaults)


@pytest.mark.asyncio
async def test_records_elapsed_hours_on_first_draft():
    lead = _lead()
    lead_repo = AsyncMock()
    activity_repo = AsyncMock()

    await record_first_draft_response_time(lead, lead_repo=lead_repo, activity_repo=activity_repo)

    lead_repo.update.assert_awaited_once()
    args, kwargs = lead_repo.update.call_args
    assert args[0] == "lead123"
    elapsed_hours = args[1]["response_time_hours"]
    assert 0 < elapsed_hours < 1  # 42s in, comfortably under an hour
    activity_repo.log.assert_awaited_once()


@pytest.mark.asyncio
async def test_does_not_overwrite_already_recorded_response_time():
    lead = _lead(response_time_hours=0.5)
    lead_repo = AsyncMock()
    activity_repo = AsyncMock()

    await record_first_draft_response_time(lead, lead_repo=lead_repo, activity_repo=activity_repo)

    lead_repo.update.assert_not_awaited()
    activity_repo.log.assert_not_awaited()


@pytest.mark.asyncio
async def test_never_raises_on_repo_failure():
    lead = _lead()
    lead_repo = AsyncMock()
    lead_repo.update.side_effect = RuntimeError("db down")
    activity_repo = AsyncMock()

    # Must not raise -- a metrics write failing must never break drafting.
    await record_first_draft_response_time(lead, lead_repo=lead_repo, activity_repo=activity_repo)
