"""
Bulk lead import — parses an uploaded .xlsx into LeadCreate rows.

Expected header row (case-insensitive, order doesn't matter):
  full_name*, company_name*, email, phone, description,
  annual_revenue, growth_challenge, lead_source

Only full_name and company_name are required; everything else is optional.
Unknown headers are ignored so users can keep extra notes columns.
"""

from __future__ import annotations

import io
from typing import Any

from openpyxl import load_workbook

from app.core.exceptions import ValidationError
from app.schemas.lead import BusinessInfo, ContactInfo, LeadCreate, LeadInterest, LeadSource

_REQUIRED = {"full_name", "company_name"}
_KNOWN_HEADERS = {
    "full_name", "email", "phone", "company_name", "description",
    "annual_revenue", "growth_challenge", "lead_source",
}


def parse_leads_workbook(content: bytes) -> tuple[list[LeadCreate], list[dict[str, Any]]]:
    """Parse workbook bytes into (valid LeadCreate rows, per-row errors).

    Each error entry is `{"row": <1-based row number>, "error": <message>}`.
    """
    try:
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001 - surface any parse failure clearly
        raise ValidationError(f"Could not read the uploaded file as .xlsx: {exc}") from exc

    ws = wb.active
    rows = ws.iter_rows(values_only=True)
    try:
        header_row = next(rows)
    except StopIteration:
        raise ValidationError("The uploaded file is empty.")

    headers = [str(h).strip().lower() if h else "" for h in header_row]
    missing = _REQUIRED - set(headers)
    if missing:
        raise ValidationError(
            f"Missing required column(s): {', '.join(sorted(missing))}. "
            f"Expected headers: {', '.join(sorted(_KNOWN_HEADERS))}."
        )

    leads: list[LeadCreate] = []
    errors: list[dict[str, Any]] = []

    for row_num, values in enumerate(rows, start=2):
        if values is None or all(v in (None, "") for v in values):
            continue  # skip blank rows

        record = {
            headers[i]: (str(values[i]).strip() if values[i] is not None else "")
            for i in range(min(len(headers), len(values)))
            if headers[i] in _KNOWN_HEADERS
        }

        if not record.get("full_name") or not record.get("company_name"):
            errors.append({"row": row_num, "error": "Missing full_name or company_name."})
            continue

        try:
            leads.append(LeadCreate(
                contact_info=ContactInfo(
                    full_name=record["full_name"],
                    email=record.get("email") or None,
                    phone=record.get("phone") or None,
                    preferred_contact_method="whatsapp",
                ),
                business_info=BusinessInfo(
                    company_name=record["company_name"],
                    description=record.get("description") or None,
                    annual_revenue=record.get("annual_revenue") or None,
                ),
                lead_source=record.get("lead_source") or LeadSource.MANUAL,
                interest=LeadInterest(growth_challenge=record.get("growth_challenge") or None),
            ))
        except Exception as exc:  # noqa: BLE001 - validation errors vary by field
            errors.append({"row": row_num, "error": str(exc)})

    return leads, errors
