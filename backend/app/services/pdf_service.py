"""
PDF service — builds a full per-lead report (.pdf) for documentation.

One document per lead covering: lead info, qualification, research report,
proposal (all sections + pricing + legal clauses), the email draft, and the
approval status of each. Uses fpdf2 (pure-Python, no compiler).

Notes:
  * Text is sanitized to Latin-1 (fpdf2's core fonts) so stray unicode from the
    LLM (smart quotes, dashes, the rupee sign) can't crash generation.
  * Every multi_cell passes new_x=LMARGIN / new_y=NEXT so the cursor returns to
    the left margin after each block (otherwise fpdf2 leaves it at the right
    edge and the next block has no width -> "Not enough horizontal space").
"""

from __future__ import annotations

from datetime import datetime

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from app.core.config import settings
from app.core.exceptions import NotFoundError
from app.database.repositories import (
    ApprovalRepository,
    CommunicationRepository,
    LeadRepository,
    ProposalRepository,
    ResearchRepository,
)

_REPLACEMENTS = {
    "‘": "'", "’": "'", "“": '"', "”": '"',
    "–": "-", "—": "-", "…": "...", "₹": "Rs.",
}


def _safe(value) -> str:
    """Make any value safe for fpdf2's Latin-1 core fonts."""
    if value is None:
        return "-"
    text = str(value)
    for bad, good in _REPLACEMENTS.items():
        text = text.replace(bad, good)
    return text.encode("latin-1", "replace").decode("latin-1")


class _Report(FPDF):
    def header(self) -> None:
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(120, 120, 120)
        self.cell(0, 6, _safe(f"{settings.COMPANY_NAME} - Lead Report"),
                  new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(0, 0, 0)
        self.ln(2)

    def footer(self) -> None:
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(120, 120, 120)
        self.cell(0, 10, _safe(f"{settings.COMPANY_NAME} | {settings.COMPANY_LOCATION} | "
                               f"{settings.COMPANY_WEBSITE}   -   Page {self.page_no()}"),
                  align="C")


class PDFService:
    def __init__(self) -> None:
        self.lead_repo = LeadRepository()
        self.research_repo = ResearchRepository()
        self.proposal_repo = ProposalRepository()
        self.comm_repo = CommunicationRepository()
        self.approval_repo = ApprovalRepository()

    async def lead_report(self, lead_id: str) -> bytes:
        lead = await self.lead_repo.get(lead_id)
        if lead is None:
            raise NotFoundError(f"Lead '{lead_id}' not found.")

        research = await self.research_repo.get_latest_for_lead(lead_id)
        proposals = await self.proposal_repo.list_for_lead(lead_id, limit=1)
        proposal = proposals[0] if proposals else None
        comms = await self.comm_repo.list_for_lead(lead_id, limit=1)
        comm = comms[0] if comms else None
        prop_appr = (await self.approval_repo.get_for_reference("proposal", proposal.id)
                     if proposal else None)
        comm_appr = (await self.approval_repo.get_for_reference("communication_draft", comm.id)
                     if comm else None)

        pdf = _Report()
        pdf.set_auto_page_break(auto=True, margin=18)
        pdf.add_page()

        self._title(pdf, lead.business_info.company_name)
        self._lead_section(pdf, lead)
        self._qualification_section(pdf, lead)
        self._research_section(pdf, research)
        self._proposal_section(pdf, proposal, prop_appr)
        self._communication_section(pdf, comm, comm_appr)

        return bytes(pdf.output())

    # --- low-level writers (all reset cursor to left margin) -------------
    def _p(self, pdf, text, *, size=10, style="", line_h=5, fill=False) -> None:
        pdf.set_font("Helvetica", style, size)
        pdf.multi_cell(0, line_h, _safe(text), new_x=XPos.LMARGIN, new_y=YPos.NEXT, fill=fill)

    def _field(self, pdf, label, value) -> None:
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_x(pdf.l_margin)
        pdf.write(5, _safe(f"{label}: "))
        pdf.set_font("Helvetica", "", 10)
        pdf.write(5, _safe(value))
        pdf.ln(6)

    def _bullets(self, pdf, items) -> None:
        for item in items or []:
            self._p(pdf, f"  - {item}")

    # --- formatting helpers ---------------------------------------------
    def _title(self, pdf, company: str) -> None:
        self._p(pdf, company, size=18, style="B", line_h=9)
        pdf.set_text_color(120, 120, 120)
        self._p(pdf, f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}",
                size=9, style="I")
        pdf.set_text_color(0, 0, 0)
        pdf.ln(2)

    def _h2(self, pdf, text: str) -> None:
        pdf.ln(2)
        pdf.set_fill_color(30, 41, 59)
        pdf.set_text_color(255, 255, 255)
        self._p(pdf, text, size=13, style="B", line_h=8, fill=True)
        pdf.set_text_color(0, 0, 0)
        pdf.ln(1)

    # --- content sections ------------------------------------------------
    def _lead_section(self, pdf, lead) -> None:
        b, c, i = lead.business_info, lead.contact_info, lead.interest
        self._h2(pdf, "Lead Information")
        self._field(pdf, "Contact", c.full_name)
        self._field(pdf, "Email", c.email)
        self._field(pdf, "Phone", c.phone)
        self._field(pdf, "Company", b.company_name)
        self._field(pdf, "Description", b.description)
        self._field(pdf, "Annual Revenue", b.annual_revenue)
        self._field(pdf, "Growth Challenge", i.growth_challenge if i else None)
        self._field(pdf, "Source", lead.lead_source)
        self._field(pdf, "Status", lead.status)
        self._field(pdf, "Priority", lead.priority)
        self._field(pdf, "Vertical", lead.assigned_vertical)

    def _qualification_section(self, pdf, lead) -> None:
        q = lead.qualification
        self._h2(pdf, "1. Qualification (Lead Intelligence Agent)")
        if not q:
            self._p(pdf, "Not qualified yet.")
            return
        self._field(pdf, "Qualified", "Yes" if q.is_qualified else "No")
        self._field(pdf, "Priority", q.priority)
        self._field(pdf, "Recommended Vertical", q.recommended_vertical)
        self._field(pdf, "ICP Match Score", q.icp_match_score)
        self._field(pdf, "Confidence", q.confidence_score)
        self._p(pdf, f"Notes: {q.qualification_notes}")

    def _research_section(self, pdf, research) -> None:
        self._h2(pdf, "2. Research Report (Research Agent)")
        if not research:
            self._p(pdf, "No research report generated.")
            return
        self._field(pdf, "Confidence", research.confidence_score)
        self._p(pdf, f"Executive Summary: {research.executive_summary}")
        if research.competitors:
            self._p(pdf, "Competitors:", style="B")
            self._bullets(pdf, [c.name for c in research.competitors])
        if research.key_insights:
            self._p(pdf, "Key Insights:", style="B")
            self._bullets(pdf, research.key_insights)
        if research.recommendations:
            self._p(pdf, "Recommendations:", style="B")
            self._bullets(pdf, research.recommendations)
        if research.sources:
            self._p(pdf, "Sources:", style="B")
            self._bullets(pdf, [s.url for s in research.sources])

    def _proposal_section(self, pdf, proposal, approval) -> None:
        self._h2(pdf, "3. Proposal (Proposal Agent)")
        if not proposal:
            self._p(pdf, "No proposal generated.")
            return
        p = proposal.pricing_package
        self._field(pdf, "Proposal No.", proposal.proposal_number)
        self._field(pdf, "Status", proposal.status)
        self._field(pdf, "Approval", approval.status if approval else "not submitted")
        self._field(pdf, "Package", p.package_name)
        self._field(pdf, "Price (excl GST)", f"Rs.{p.price_inr_excl_gst:,.0f}")
        self._field(pdf, "GST", f"{p.gst_percentage:.0f}% = Rs.{p.gst_amount:,.0f}")
        self._field(pdf, "Total (incl GST)", f"Rs.{p.price_inr_incl_gst:,.0f}")
        self._field(pdf, "Timeline", proposal.delivery_timeline)
        if proposal.roi_metrics:
            self._p(pdf, "ROI Metrics:", style="B")
            self._bullets(pdf, proposal.roi_metrics)
        pdf.ln(1)
        for section in proposal.sections.model_dump().values():
            self._p(pdf, section.get("section_title", ""), size=11, style="B", line_h=6)
            self._p(pdf, section.get("content", ""))
        self._p(pdf, "Legal Clauses", size=11, style="B", line_h=6)
        for value in proposal.legal_clauses.model_dump().values():
            if value:
                self._p(pdf, value)

    def _communication_section(self, pdf, comm, approval) -> None:
        self._h2(pdf, "4. Communication / Email Draft (Communication Agent)")
        if not comm:
            self._p(pdf, "No email draft generated.")
            return
        self._field(pdf, "Type", comm.email_type)
        self._field(pdf, "Status", comm.status)
        self._field(pdf, "Approval", approval.status if approval else "not submitted")
        self._field(pdf, "Subject", comm.subject_line)
        pdf.ln(1)
        self._p(pdf, comm.greeting)
        for section in comm.body_sections:
            self._p(pdf, section.content)
        self._p(pdf, comm.call_to_action)
        sig = comm.signature
        self._p(pdf, f"{sig.name}")
        self._p(pdf, f"{sig.title}, {sig.company}")
        self._p(pdf, f"{sig.location}")
        self._p(pdf, f"{sig.website}")
