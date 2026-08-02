"""
Dashboard API — read-only aggregations consumed by the CEO dashboard UI.

  GET /dashboard/stats              — totals + breakdowns
  GET /dashboard/leads              — lead list (newest first, optional status)
  GET /dashboard/leads/{lead_id}    — one lead + all agent outputs
  GET /dashboard/activity           — recent audit-trail feed
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Query, Response

from app.core.exceptions import NotFoundError
from app.schemas.lead import LeadSource, LeadStatus
from app.services.dashboard_service import DashboardService
from app.services.export_service import ExportService
from app.services.lead_service import LeadService
from app.services.pdf_service import PDFService

router = APIRouter()

_XLSX_MEDIA = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("/stats", summary="Aggregate counts for the dashboard")
async def stats() -> dict:
    return await DashboardService().get_stats()


@router.get("/leads", summary="Lead list for the dashboard (newest first)")
async def leads(
    status_filter: Optional[LeadStatus] = Query(default=None, alias="status"),
    source: Optional[LeadSource] = Query(
        default=None, description="Filter by lead source, e.g. website_form."
    ),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict:
    items = await LeadService().list(status=status_filter, source=source, limit=limit)
    return {
        "count": len(items),
        "items": [lead.model_dump(mode="json") for lead in items],
    }


@router.get("/leads/{lead_id}", summary="Full lead detail (all agent outputs)")
async def lead_detail(lead_id: str) -> dict:
    detail = await DashboardService().get_lead_detail(lead_id)
    if detail is None:
        raise NotFoundError(f"Lead '{lead_id}' not found.")
    return detail


@router.get("/leads/{lead_id}/pdf", summary="Download a full lead report (.pdf)")
async def lead_pdf(lead_id: str) -> Response:
    data = await PDFService().lead_report(lead_id)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="lead_{lead_id}.pdf"'},
    )


@router.get("/activity", summary="Recent activity feed")
async def activity(limit: int = Query(default=50, ge=1, le=200)) -> dict:
    items = await DashboardService().recent_activity(limit=limit)
    return {"count": len(items), "items": items}


@router.get("/export", summary="Export the full per-lead report as .xlsx")
async def export_leads(
    status_filter: Optional[LeadStatus] = Query(default=None, alias="status"),
    source: Optional[LeadSource] = Query(default=None),
    limit: int = Query(default=500, ge=1, le=5000),
) -> Response:
    data = await ExportService().leads_workbook(
        status=status_filter, source=source, limit=limit
    )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
    filename = f"cravent_leads_{stamp}.xlsx"
    return Response(
        content=data,
        media_type=_XLSX_MEDIA,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/submissions", summary="Raw website form submissions (documentation)")
async def submissions(limit: int = Query(default=100, ge=1, le=500)) -> dict:
    from app.database.repositories import LeadSubmissionRepository

    items = await LeadSubmissionRepository().list(limit=limit)
    return {
        "count": len(items),
        "items": [s.model_dump(mode="json") for s in items],
    }
