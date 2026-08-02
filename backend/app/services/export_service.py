"""
Export service — builds an .xlsx report for documentation.

Produces one row per lead, flattening the key details from across all
collections (lead + qualification + research + proposal + communication +
approval status) into a single sheet. Returns the workbook as bytes so the API
can stream it as a file download.

Uses openpyxl (pure-Python, no compiler needed).
"""

from __future__ import annotations

import io
from datetime import datetime
from typing import Optional

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.database.repositories import (
    ApprovalRepository,
    CommunicationRepository,
    LeadRepository,
    ProposalRepository,
    ResearchRepository,
)
from app.schemas.lead import LeadSource, LeadStatus
from app.utils.validators import truncate

# Column headers, in order. Keep in sync with _row().
_HEADERS = [
    "Lead ID", "Created", "Company", "Contact Name", "Email", "Phone",
    "Source", "Annual Revenue", "Growth Challenge", "Location", "Lead Status",
    "Qualified?", "Priority", "Vertical", "ICP Score", "Qual. Confidence",
    "Qualification Notes",
    "Research Done?", "Research Confidence", "Competitors", "Sources",
    "Research Summary",
    "Proposal No.", "Package", "Price (incl GST)", "Proposal Status",
    "Proposal Approval",
    "Email Subject", "Email Status", "Email Approval",
    "Last Updated",
]


def _fmt_dt(value: Optional[datetime]) -> str:
    return value.strftime("%Y-%m-%d %H:%M") if value else ""


def _yn(flag: bool) -> str:
    return "Yes" if flag else "No"


class ExportService:
    def __init__(self) -> None:
        self.lead_repo = LeadRepository()
        self.research_repo = ResearchRepository()
        self.proposal_repo = ProposalRepository()
        self.comm_repo = CommunicationRepository()
        self.approval_repo = ApprovalRepository()

    async def leads_workbook(
        self,
        *,
        status: Optional[LeadStatus] = None,
        source: Optional[LeadSource] = None,
        limit: int = 500,
    ) -> bytes:
        """Build the full per-lead Excel report and return it as bytes."""
        filter_: dict = {}
        if status is not None:
            filter_["status"] = status.value if isinstance(status, LeadStatus) else status
        if source is not None:
            filter_["lead_source"] = source.value if isinstance(source, LeadSource) else source

        leads = await self.lead_repo.list(filter_ or None, limit=limit)

        wb = Workbook()
        ws = wb.active
        ws.title = "Leads"
        ws.append(_HEADERS)

        for lead in leads:
            ws.append(await self._row(lead))

        self._style(ws)
        buffer = io.BytesIO()
        wb.save(buffer)
        return buffer.getvalue()

    # --- per-lead row ----------------------------------------------------
    async def _row(self, lead) -> list:
        q = lead.qualification

        research = await self.research_repo.get_latest_for_lead(lead.id)

        proposals = await self.proposal_repo.list_for_lead(lead.id, limit=1)
        proposal = proposals[0] if proposals else None
        prop_approval = (
            await self.approval_repo.get_for_reference("proposal", proposal.id)
            if proposal else None
        )

        comms = await self.comm_repo.list_for_lead(lead.id, limit=1)
        comm = comms[0] if comms else None
        comm_approval = (
            await self.approval_repo.get_for_reference("communication_draft", comm.id)
            if comm else None
        )

        b, c, i = lead.business_info, lead.contact_info, lead.interest
        location = ", ".join(p for p in [b.location_city, b.location_country] if p)

        return [
            lead.id,
            _fmt_dt(lead.created_at),
            b.company_name,
            c.full_name,
            c.email or "",
            c.phone or "",
            lead.lead_source,
            b.annual_revenue or "",
            (i.growth_challenge if i else "") or "",
            location,
            lead.status,
            _yn(bool(q and q.is_qualified)),
            (q.priority if q else "") or "",
            lead.assigned_vertical or "",
            q.icp_match_score if q else "",
            q.confidence_score if q else "",
            truncate(q.qualification_notes, 200) if q else "",
            _yn(research is not None),
            research.confidence_score if research else "",
            len(research.competitors) if research else 0,
            len(research.sources) if research else 0,
            truncate(research.executive_summary, 300) if research else "",
            proposal.proposal_number if proposal else "",
            proposal.pricing_package.package_name if proposal else "",
            proposal.pricing_package.price_inr_incl_gst if proposal else "",
            proposal.status if proposal else "",
            prop_approval.status if prop_approval else ("not submitted" if proposal else ""),
            comm.subject_line if comm else "",
            comm.status if comm else "",
            comm_approval.status if comm_approval else ("not submitted" if comm else ""),
            _fmt_dt(lead.updated_at),
        ]

    # --- styling ---------------------------------------------------------
    @staticmethod
    def _style(ws) -> None:
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill("solid", fgColor="1E293B")  # slate-900
        for col_idx, _ in enumerate(_HEADERS, start=1):
            cell = ws.cell(row=1, column=col_idx)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(vertical="center")
            # Reasonable, capped column widths.
            ws.column_dimensions[get_column_letter(col_idx)].width = 22
        ws.freeze_panes = "A2"  # keep header visible while scrolling
