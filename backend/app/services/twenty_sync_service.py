"""
One-way sync: Cravent leads -> Twenty CRM (Company + Person + Opportunity).

Called after lead creation/qualification and after every status change (see
lead_service.py). Twenty's Opportunity "stage" field was extended (via its
metadata API, one-time setup) to have the exact 10 Cravent LeadStatus values,
so the mapping is a direct 1:1 string match — no lossy translation.

This is a *sync*, not a *replacement*: Cravent's own MongoDB stays the system
the AI agents work against. Twenty only mirrors it for a nicer day-to-day UI.
If Twenty is unreachable, every function here degrades to a no-op (logged,
never raised) — see utils/twenty_client.py for that guarantee.
"""

from __future__ import annotations

from typing import Optional

from app.core.logging_config import get_logger
from app.database.repositories import LeadRepository
from app.schemas.lead import Lead
from app.utils import twenty_client

logger = get_logger(__name__)


def _split_name(full_name: str) -> tuple[str, str]:
    parts = full_name.strip().split(" ", 1)
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], parts[1]


async def sync_lead(lead: Lead, *, lead_repo: Optional[LeadRepository] = None) -> None:
    """Create/update this lead's mirror records in Twenty. Never raises."""
    if not twenty_client.is_configured():
        return

    try:
        repo = lead_repo or LeadRepository()
        updates: dict[str, str] = {}

        company_id = lead.twenty_company_id
        if company_id is None:
            company_payload: dict = {"name": lead.business_info.company_name}
            if lead.business_info.website_url:
                company_payload["domainName"] = {"primaryLinkUrl": lead.business_info.website_url}
            company_id = await twenty_client.create_company(company_payload)
            if company_id:
                updates["twenty_company_id"] = company_id

        person_id = lead.twenty_person_id
        if person_id is None and lead.contact_info.full_name:
            first, last = _split_name(lead.contact_info.full_name)
            person_payload: dict = {"name": {"firstName": first, "lastName": last}}
            if lead.contact_info.email:
                person_payload["emails"] = {"primaryEmail": lead.contact_info.email}
            if lead.contact_info.phone:
                person_payload["phones"] = {"primaryPhoneNumber": lead.contact_info.phone}
            if company_id:
                person_payload["companyId"] = company_id
            person_id = await twenty_client.create_person(person_payload)
            if person_id:
                updates["twenty_person_id"] = person_id

        stage = lead.status.value if hasattr(lead.status, "value") else str(lead.status)
        opportunity_id = lead.twenty_opportunity_id
        if opportunity_id is None:
            opp_payload: dict = {
                "name": f"{lead.business_info.company_name} — {lead.assigned_vertical or 'Cravent'}",
                "stage": stage.upper(),
            }
            if company_id:
                opp_payload["companyId"] = company_id
            if person_id:
                opp_payload["pointOfContactId"] = person_id
            opportunity_id = await twenty_client.create_opportunity(opp_payload)
            if opportunity_id:
                updates["twenty_opportunity_id"] = opportunity_id
        else:
            await twenty_client.update_opportunity(opportunity_id, {"stage": stage.upper()})

        if updates:
            await repo.update(lead.id, updates)

    except Exception as exc:  # noqa: BLE001 - sync must never break the caller
        logger.warning("Twenty sync failed for lead %s: %s", lead.id, exc)
