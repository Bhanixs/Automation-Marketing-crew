"""
Phase 5.2 — Excel bulk-import edge cases. Pure unit tests against
``parse_leads_workbook``, no DB/network — mirrors the no-mocking-needed style
of test_lead_scoring.py / test_utils.py since this module has no external deps.
"""

from __future__ import annotations

import io

import pytest
from openpyxl import Workbook

from app.core.exceptions import ValidationError
from app.services.import_service import parse_leads_workbook

_HEADERS = ["full_name", "company_name", "email", "phone", "description",
            "annual_revenue", "growth_challenge", "lead_source"]


def _workbook_bytes(rows: list[list], headers: list[str] = _HEADERS) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.append(headers)
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_parses_valid_rows():
    content = _workbook_bytes([
        ["Priya Sharma", "Priya's Bakery", "priya@bakery.com", "+919000000001",
         "D2C bakery", "10L-50L", "marketing_seo_social", "website_form"],
    ])
    leads, errors = parse_leads_workbook(content)
    assert len(leads) == 1
    assert errors == []
    assert leads[0].contact_info.full_name == "Priya Sharma"
    assert leads[0].business_info.company_name == "Priya's Bakery"


def test_unknown_headers_are_ignored():
    content = _workbook_bytes(
        [["Priya Sharma", "Priya's Bakery", "internal note here"]],
        headers=["full_name", "company_name", "internal_notes"],
    )
    leads, errors = parse_leads_workbook(content)
    assert len(leads) == 1
    assert errors == []


def test_blank_rows_are_skipped():
    content = _workbook_bytes([
        ["Priya Sharma", "Priya's Bakery", None, None, None, None, None, None],
        [None, None, None, None, None, None, None, None],
        ["", "", "", "", "", "", "", ""],
    ])
    leads, errors = parse_leads_workbook(content)
    assert len(leads) == 1
    assert errors == []


def test_row_missing_required_field_becomes_a_per_row_error_not_a_hard_failure():
    content = _workbook_bytes([
        ["Priya Sharma", "Priya's Bakery"],
        ["", "Missing Name Co"],
        ["No Company Name", ""],
    ])
    leads, errors = parse_leads_workbook(content)
    assert len(leads) == 1
    assert len(errors) == 2
    assert all("Missing full_name or company_name" in e["error"] for e in errors)
    assert {e["row"] for e in errors} == {3, 4}  # 1-based, header is row 1


def test_missing_required_column_raises_validation_error():
    content = _workbook_bytes(
        [["Priya's Bakery"]], headers=["company_name"],
    )
    with pytest.raises(ValidationError, match="Missing required column"):
        parse_leads_workbook(content)


def test_empty_file_raises_validation_error():
    wb = Workbook()
    buf = io.BytesIO()
    wb.save(buf)
    with pytest.raises(ValidationError, match="empty"):
        parse_leads_workbook(buf.getvalue())


def test_malformed_bytes_raise_validation_error_not_a_crash():
    """Not a real .xlsx at all (e.g. a renamed .csv or corrupted upload) —
    must surface a clear ValidationError, never an unhandled exception.
    """
    with pytest.raises(ValidationError, match="Could not read the uploaded file"):
        parse_leads_workbook(b"this is not a real xlsx file, just plain text")


def test_headers_are_case_insensitive_and_order_independent():
    content = _workbook_bytes(
        [["Priya's Bakery", "Priya Sharma"]],
        headers=["COMPANY_NAME", "Full_Name"],
    )
    leads, errors = parse_leads_workbook(content)
    assert len(leads) == 1
    assert errors == []
    assert leads[0].contact_info.full_name == "Priya Sharma"


def test_over_50_rows_parses_fine_but_api_layer_rejects_the_batch():
    """parse_leads_workbook itself has no row cap (parsing is cheap) — the
    50-row limit is enforced one layer up in api/leads.py's import_leads(),
    since each row triggers a live LLM qualification call. This test locks
    that constant so a future refactor can't silently change the limit
    without a test noticing.
    """
    from app.api.leads import _MAX_IMPORT_ROWS

    assert _MAX_IMPORT_ROWS == 50

    content = _workbook_bytes([
        [f"Lead {i}", f"Company {i}"] for i in range(51)
    ])
    leads, errors = parse_leads_workbook(content)
    assert len(leads) == 51  # parsing succeeds; the API layer is what rejects >50
    assert errors == []


def test_extra_trailing_columns_beyond_header_length_do_not_crash():
    """A row with more cells than the header row (e.g. a stray value typed
    past the last column) must not raise an IndexError.
    """
    wb = Workbook()
    ws = wb.active
    ws.append(["full_name", "company_name"])
    ws.append(["Priya Sharma", "Priya's Bakery", "stray extra value"])
    buf = io.BytesIO()
    wb.save(buf)
    leads, errors = parse_leads_workbook(buf.getvalue())
    assert len(leads) == 1
    assert errors == []
