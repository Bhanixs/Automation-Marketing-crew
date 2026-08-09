"""
Lead API endpoints.

  POST /leads/website-form  — public website form (the 7-field form) + qualify
  POST /leads               — internal/manual lead creation + qualify
  GET  /leads/{lead_id}     — fetch a single lead
  GET  /leads               — list leads (optionally filtered by status)

Creating a lead runs AI qualification synchronously and returns the qualified
lead (per the chosen synchronous-but-async-ready execution model).
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, File, Query, UploadFile, status

from app.core.exceptions import NotFoundError, ValidationError
from app.schemas.lead import Lead, LeadCreate, LeadStatus, WebsiteLeadForm
from app.services.import_service import parse_leads_workbook
from app.services.lead_service import LeadService

router = APIRouter()

# Cap batch size so a single upload can't tie up the request for too long —
# each row runs a real (synchronous) AI qualification call.
_MAX_IMPORT_ROWS = 50


@router.post("/website-form", status_code=status.HTTP_201_CREATED,
             summary="Capture a lead from the public website form")
async def create_from_website_form(form: WebsiteLeadForm) -> dict:
    # Saves the raw 7-field submission to `lead_submissions` (documentation),
    # then creates + qualifies the working lead in `leads`.
    service = LeadService()
    lead = await service.capture_website_form(form)
    return lead.model_dump(mode="json")


@router.post("", status_code=status.HTTP_201_CREATED,
             summary="Create a lead manually (any source)")
async def create_lead(payload: LeadCreate) -> dict:
    service = LeadService()
    lead = await service.create_and_qualify(payload)
    return lead.model_dump(mode="json")


@router.post("/import", status_code=status.HTTP_201_CREATED,
             summary="Bulk-create leads from an uploaded .xlsx file")
async def import_leads(file: UploadFile = File(...)) -> dict:
    content = await file.read()
    leads, parse_errors = parse_leads_workbook(content)

    if len(leads) > _MAX_IMPORT_ROWS:
        raise ValidationError(
            f"Too many rows ({len(leads)}). Split uploads into batches of "
            f"{_MAX_IMPORT_ROWS} or fewer — each lead runs a live AI "
            f"qualification call."
        )

    service = LeadService()
    created = await service.bulk_create_and_qualify(leads)

    return {
        "created_count": len(created),
        "failed_count": len(parse_errors),
        "created": [lead.model_dump(mode="json") for lead in created],
        "errors": parse_errors,
    }


@router.get("/{lead_id}", summary="Get a single lead")
async def get_lead(lead_id: str) -> dict:
    service = LeadService()
    lead = await service.get(lead_id)
    if lead is None:
        raise NotFoundError(f"Lead '{lead_id}' not found.")
    return lead.model_dump(mode="json")


@router.get("", summary="List leads")
async def list_leads(
    status_filter: Optional[LeadStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict:
    service = LeadService()
    leads = await service.list(status=status_filter, limit=limit)
    return {
        "count": len(leads),
        "items": [lead.model_dump(mode="json") for lead in leads],
    }
