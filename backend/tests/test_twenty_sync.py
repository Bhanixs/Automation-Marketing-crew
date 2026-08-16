"""
Twenty CRM sync-service tests. Mocks utils/twenty_client.py entirely — no
real network calls, no API keys needed. Verifies the sync logic itself:
create-once-then-reuse-ids, stage updates on repeat syncs, and (critically)
that Twenty failures never propagate to the caller.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.schemas.lead import BusinessInfo, ContactInfo, Lead, LeadSource, LeadStatus
from app.services.twenty_sync_service import sync_lead


def _lead(**overrides) -> Lead:
    defaults = dict(
        id="lead123",
        contact_info=ContactInfo(full_name="Karthik Reddy", email="k@wakefit.co", phone="+919123456789"),
        business_info=BusinessInfo(company_name="Wakefit"),
        lead_source=LeadSource.WEBSITE_FORM,
        status=LeadStatus.NEW,
    )
    defaults.update(overrides)
    return Lead(**defaults)


@pytest.fixture(autouse=True)
def configured():
    with patch("app.services.twenty_sync_service.twenty_client.is_configured", return_value=True):
        yield


async def test_first_sync_creates_company_person_opportunity_and_persists_ids():
    repo = AsyncMock()
    with (
        patch("app.services.twenty_sync_service.twenty_client.create_company", new=AsyncMock(return_value="co1")),
        patch("app.services.twenty_sync_service.twenty_client.create_person", new=AsyncMock(return_value="pe1")),
        patch("app.services.twenty_sync_service.twenty_client.create_opportunity", new=AsyncMock(return_value="op1")),
    ):
        await sync_lead(_lead(), lead_repo=repo)

    repo.update.assert_awaited_once()
    call_args = repo.update.call_args[0]
    assert call_args[0] == "lead123"
    assert call_args[1] == {"twenty_company_id": "co1", "twenty_person_id": "pe1", "twenty_opportunity_id": "op1"}


async def test_repeat_sync_updates_stage_not_recreates():
    lead = _lead(
        status=LeadStatus.NEGOTIATION,
        twenty_company_id="co1", twenty_person_id="pe1", twenty_opportunity_id="op1",
    )
    repo = AsyncMock()
    with (
        patch("app.services.twenty_sync_service.twenty_client.create_company", new=AsyncMock()) as create_co,
        patch("app.services.twenty_sync_service.twenty_client.create_opportunity", new=AsyncMock()) as create_opp,
        patch("app.services.twenty_sync_service.twenty_client.update_opportunity", new=AsyncMock(return_value=True)) as update_opp,
    ):
        await sync_lead(lead, lead_repo=repo)

    create_co.assert_not_awaited()
    create_opp.assert_not_awaited()
    update_opp.assert_awaited_once_with("op1", {"stage": "NEGOTIATION"})
    repo.update.assert_not_awaited()  # nothing new to persist


async def test_sync_never_raises_when_twenty_client_errors():
    repo = AsyncMock()
    with patch(
        "app.services.twenty_sync_service.twenty_client.create_company",
        new=AsyncMock(side_effect=RuntimeError("boom")),
    ):
        await sync_lead(_lead(), lead_repo=repo)  # must not raise


async def test_sync_is_noop_when_not_configured():
    repo = AsyncMock()
    with (
        patch("app.services.twenty_sync_service.twenty_client.is_configured", return_value=False),
        patch("app.services.twenty_sync_service.twenty_client.create_company", new=AsyncMock()) as create_co,
    ):
        await sync_lead(_lead(), lead_repo=repo)

    create_co.assert_not_awaited()
    repo.update.assert_not_awaited()
