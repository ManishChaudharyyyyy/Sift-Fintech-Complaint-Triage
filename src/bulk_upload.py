"""Safe, in-memory batch complaint upload helpers for the Sift prototype."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any

import pandas as pd
import pdfplumber
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_ROWS = 5_000
MAX_COMPLAINT_LENGTH = 2_000
SUPPORTED_EXTENSIONS = {".csv", ".txt", ".pdf", ".xlsx", ".xls"}
TEXT_HEADERS = ("complaint", "query", "message", "description", "issue", "narrative")
SEVERITY_ORDER = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
SEVERITY_FILLS = {"Critical": "FECACA", "High": "FED7AA", "Medium": "FDE68A", "Low": "BBF7D0"}


@dataclass(frozen=True)
class ParsedUpload:
    rows: list[dict[str, Any]]
    columns: list[str]
    suggested_column: str | None


def _normalise_column(value: object) -> str:
    return " ".join(str(value).strip().lower().split())


def _read_csv(data: bytes) -> pd.DataFrame:
    for encoding in ("utf-8", "latin-1"):
        try:
            return pd.read_csv(BytesIO(data), encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("Could not decode CSV as UTF-8 or Latin-1.")


def _read_pdf(data: bytes) -> list[str]:
    try:
        with pdfplumber.open(BytesIO(data)) as pdf:
            if pdf.is_encrypted:
                raise ValueError("Password-protected PDFs are not supported.")
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Could not read text from this PDF. Scanned PDFs need OCR, which is not enabled.") from exc
    paragraphs = [" ".join(part.split()) for part in text.split("\n\n")]
    return [paragraph for paragraph in paragraphs if paragraph]


def read_upload(filename: str, data: bytes) -> ParsedUpload:
    """Read a supported upload without persisting its source bytes."""
    suffix = Path(filename or "").suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError("Unsupported file type. Upload CSV, Excel, PDF, or text.")
    if not data:
        raise ValueError("The uploaded file is empty.")
    if len(data) > MAX_FILE_BYTES:
        raise ValueError("The uploaded file exceeds the 10 MB limit.")
    if suffix == ".txt":
        lines = [line.strip() for line in data.decode("utf-8", errors="replace").splitlines() if line.strip()]
        return ParsedUpload(rows=[{"complaint": line, "_row_number": index + 1} for index, line in enumerate(lines)], columns=["complaint"], suggested_column="complaint")
    if suffix == ".pdf":
        paragraphs = _read_pdf(data)
        return ParsedUpload(rows=[{"complaint": text, "_row_number": index + 1} for index, text in enumerate(paragraphs)], columns=["complaint"], suggested_column="complaint")
    frame = _read_csv(data) if suffix == ".csv" else pd.read_excel(BytesIO(data), sheet_name=0)
    if frame.empty:
        raise ValueError("The uploaded file has no rows.")
    if len(frame) > MAX_ROWS:
        raise ValueError(f"The uploaded file has more than the {MAX_ROWS:,} row limit.")
    frame = frame.where(pd.notna(frame), None)
    rows = [{**record, "_row_number": index + 2} for index, record in enumerate(frame.to_dict(orient="records"))]
    columns = [str(column) for column in frame.columns]
    return ParsedUpload(rows=rows, columns=columns, suggested_column=detect_complaint_column(rows, columns))


def detect_complaint_column(rows: list[dict[str, Any]], columns: list[str]) -> str | None:
    """Prefer a known complaint header, otherwise choose longest text column."""
    for column in columns:
        normalised = _normalise_column(column)
        if any(word in normalised for word in TEXT_HEADERS):
            return column
    candidates = [(sum(len(str(row.get(column) or "")) for row in rows) / max(1, len(rows)), column) for column in columns]
    return max(candidates, default=(0, None))[1]


def preview_rows(rows: list[dict[str, Any]], column: str | None) -> list[dict[str, Any]]:
    return [{"row_number": row["_row_number"], "text": str(row.get(column) or "")[:300]} for row in rows[:10]] if column else []


def clean_rows(rows: list[dict[str, Any]], column: str) -> tuple[list[dict[str, Any]], dict[str, int]]:
    accepted: list[dict[str, Any]] = []
    seen: set[str] = set()
    skipped = Counter()
    for row in rows:
        text = " ".join(str(row.get(column) or "").split())
        if len(text) < 3:
            skipped["too_short"] += 1
        elif len(text) > MAX_COMPLAINT_LENGTH:
            skipped["too_long"] += 1
        elif text.casefold() in seen:
            skipped["duplicate"] += 1
        else:
            seen.add(text.casefold())
            accepted.append({"row_number": row["_row_number"], "text": text, "original": {key: value for key, value in row.items() if key != "_row_number"}})
    return accepted, dict(skipped)


def build_workbook(results: list[dict[str, Any]], summary: dict[str, Any], destination: Path) -> None:
    """Write a traceable, severity-sorted workbook for a completed job."""
    workbook = Workbook()
    all_rows = workbook.active
    all_rows.title = "Triage results"
    headers = ["Original row", "Complaint", "Severity", "Confidence", "Reason", "Trigger words", "Needs review", "Team", "Deadline"]
    all_rows.append(headers)
    for cell in all_rows[1]:
        cell.font = Font(bold=True)
    for result in results:
        all_rows.append([result["row_number"], result["text"], result["severity"], result["confidence"], result["reason"], ", ".join(result["trigger_terms"]), result["needs_review"], result["route_to"], result["sla"]])
        all_rows.cell(all_rows.max_row, 3).fill = PatternFill("solid", fgColor=SEVERITY_FILLS[result["severity"]])
    review = workbook.create_sheet("Needs review")
    review.append(headers)
    for cell in review[1]: cell.font = Font(bold=True)
    for result in results:
        if result["needs_review"]:
            review.append([result["row_number"], result["text"], result["severity"], result["confidence"], result["reason"], ", ".join(result["trigger_terms"]), True, result["route_to"], result["sla"]])
    summary_sheet = workbook.create_sheet("Summary")
    for key, value in summary.items(): summary_sheet.append([key.replace("_", " ").title(), value])
    for sheet in workbook.worksheets:
        sheet.freeze_panes = "A2" if sheet != summary_sheet else "A1"
        for column_cells in sheet.columns:
            letter = column_cells[0].column_letter
            sheet.column_dimensions[letter].width = min(54, max(14, max(len(str(cell.value or "")) for cell in column_cells) + 2))
    destination.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(destination)
