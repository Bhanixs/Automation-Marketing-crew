"""
Research API endpoints.

  POST /leads/{lead_id}/research   — generate a research report (optionally for a
                                     specific vertical), runs the Research Agent
  GET  /leads/{lead_id}/research   — fetch the latest research report for a lead
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Query, status

from app.core.exceptions import NotFoundError
from app.schemas.common import ServiceVertical
from app.services.research_service import ResearchService

router = APIRouter()


@router.post("/{lead_id}/research", status_code=status.HTTP_201_CREATED,
             summary="Generate a company research report for a lead")
async def generate_research(
    lead_id: str,
    vertical: Optional[ServiceVertical] = Query(
        default=None, description="Override the vertical (defaults to the lead's)."
    ),
) -> dict:
    service = ResearchService()
    report = await service.generate_for_lead(lead_id, vertical)
    return report.model_dump(mode="json")


@router.get("/{lead_id}/research", summary="Get the latest research report for a lead")
async def get_latest_research(lead_id: str) -> dict:
    service = ResearchService()
    report = await service.get_latest(lead_id)
    if report is None:
        raise NotFoundError(f"No research report found for lead '{lead_id}'.")
    return report.model_dump(mode="json")
