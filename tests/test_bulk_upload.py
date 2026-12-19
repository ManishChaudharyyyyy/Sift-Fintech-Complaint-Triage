from io import BytesIO

import pandas as pd

from src.bulk_upload import build_workbook, clean_rows, detect_complaint_column, read_upload


def test_detects_named_complaint_column():
    rows = [{"Issue narrative": "Money debited without permission", "Category": "UPI"}]
    assert detect_complaint_column(rows, ["Issue narrative", "Category"]) == "Issue narrative"


def test_uses_longest_text_column_when_header_is_unknown():
    rows = [{"A": "short", "B": "This is the longer customer complaint description."}]
    assert detect_complaint_column(rows, ["A", "B"]) == "B"


def test_csv_is_read_and_rows_keep_source_number():
    parsed = read_upload("complaints.csv", b"message,category\nunauthorized UPI debit,upi\nneed support,other\n")
    assert parsed.suggested_column == "message"
    assert parsed.rows[0]["_row_number"] == 2


def test_clean_rows_drops_short_duplicates_and_too_long_values():
    rows = [
        {"_row_number": 2, "complaint": "  unauthorized debit  "},
        {"_row_number": 3, "complaint": "unauthorized debit"},
        {"_row_number": 4, "complaint": "x"},
        {"_row_number": 5, "complaint": "a" * 2001},
    ]
    accepted, skipped = clean_rows(rows, "complaint")
    assert accepted == [{"row_number": 2, "text": "unauthorized debit", "original": {"complaint": "  unauthorized debit  "}}]
    assert skipped == {"duplicate": 1, "too_short": 1, "too_long": 1}


def test_workbook_contains_results_review_and_summary(tmp_path):
    destination = tmp_path / "results.xlsx"
    results = [{"row_number": 2, "text": "unauthorized debit", "severity": "Critical", "confidence": 0.99, "reason": "Flagged Critical.", "trigger_terms": ["unauthorized"], "needs_review": True, "route_to": "Fraud", "sla": "1 hours"}]
    build_workbook(results, {"processed": 1, "Critical": 1}, destination)
    workbook = pd.ExcelFile(destination)
    assert workbook.sheet_names == ["Triage results", "Needs review", "Summary"]
