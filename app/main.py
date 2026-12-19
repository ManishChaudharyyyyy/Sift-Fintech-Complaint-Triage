import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import BackgroundTasks, FastAPI, File, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.db import get_db_connection, init_db, utc_now_iso
from src.automation import (
    approve_action,
    execute_triage_automation,
    override_complaint_severity,
    undo_last_complaint_change,
)
from src.bulk_upload import MAX_ROWS, build_workbook, clean_rows, preview_rows, read_upload
from src.predict import predict_complaint
from src.simulate import run_monte_carlo_simulation

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "app" / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR = BASE_DIR / "tmp" / "uploads"
UPLOAD_JOBS: Dict[str, Dict[str, Any]] = {}

# Initialize database schema on startup
init_db()

app = FastAPI(
    title="Sift: Complaint Severity Triage API",
    version="1.0.0",
    description="Complaint severity triage, automated routing, and audit trail for Fintech.",
)

# Enable CORS for frontend flexibility
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Request & Response Models ---

class TriageRequest(BaseModel):
    text: str = Field(..., max_length=2000, description="Customer complaint text")


class OverrideRequest(BaseModel):
    new_severity: str = Field(..., description="New severity: Critical, High, Medium, or Low")
    agent_name: str = Field(default="support_agent", description="Name/ID of agent overriding label")


class ApproveActionRequest(BaseModel):
    agent_name: str = Field(default="support_agent", description="Name/ID of agent approving risky action")


class UploadConfirmRequest(BaseModel):
    column_name: str = Field(..., description="Confirmed complaint text column")


# --- Endpoints ---

@app.get("/health", tags=["System"])
def health_check():
    """Health status check."""
    return {"status": "ok", "timestamp": utc_now_iso(), "version": "1.0.0"}


@app.post("/triage", tags=["Triage"])
def triage_complaint(req: TriageRequest):
    """POST /triage: body has text.
    Returns id, severity, confidence, probabilities per class, reason,
    trigger_terms, rule_fired, needs_review, route_to, sla, actions, and model_version.
    """
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Complaint text cannot be empty.")
    if len(text) > 2000:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Complaint text exceeds maximum 2,000 characters.")

    # Model and rules prediction
    pred = predict_complaint(text)

    complaint_id = f"CMP-{uuid.uuid4().hex[:8].upper()}"
    now_iso = utc_now_iso()

    # Store in database
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO complaints (
            id, raw_text, cleaned_text, severity, original_severity,
            confidence, probabilities, rule_fired, rule_name,
            trigger_terms, model_terms, reason, needs_review,
            status, route_to, sla_hours, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            complaint_id,
            text,
            pred["cleaned_text"],
            pred["severity"],
            pred["severity"],
            pred["confidence"],
            json.dumps(pred["probabilities"]),
            1 if pred["rule_fired"] else 0,
            pred["rule_name"],
            json.dumps(pred["trigger_terms"]),
            json.dumps(pred["model_terms"]),
            pred["reason"],
            1 if pred["needs_review"] else 0,
            "open",
            pred["route_to"],
            pred["sla_hours"],
            now_iso,
            now_iso,
        ),
    )
    conn.commit()
    conn.close()

    # Trigger automation engine
    p_low = pred["probabilities"].get("Low", 0.0)
    actions = execute_triage_automation(
        complaint_id=complaint_id,
        severity=pred["severity"],
        p_low=p_low,
        rule_fired=pred["rule_fired"],
        needs_review=pred["needs_review"],
    )

    return {
        "id": complaint_id,
        "text": text,
        "severity": pred["severity"],
        "confidence": pred["confidence"],
        "probabilities": pred["probabilities"],
        "reason": pred["reason"],
        "trigger_terms": pred["trigger_terms"],
        "model_terms": pred["model_terms"],
        "rule_fired": pred["rule_fired"],
        "rule_name": pred["rule_name"],
        "needs_review": pred["needs_review"],
        "route_to": pred["route_to"],
        "sla": f"{pred['sla_hours']} hours",
        "actions": actions,
        "model_version": pred["model_version"],
    }


def _process_upload_job(job_id: str) -> None:
    """Run a confirmed upload in the background; all automation remains simulated."""
    job = UPLOAD_JOBS[job_id]
    job["status"] = "processing"
    accepted, skipped = clean_rows(job["rows"], job["column_name"])
    results: list[dict[str, Any]] = []
    try:
        for index, row in enumerate(accepted, start=1):
            triaged = triage_complaint(TriageRequest(text=row["text"]))
            results.append({**triaged, "row_number": row["row_number"], "original": row["original"]})
            job["progress"] = round(index / max(1, len(accepted)) * 100)
        results.sort(key=lambda item: ({"Critical": 0, "High": 1, "Medium": 2, "Low": 3}[item["severity"]], -item["confidence"]))
        counts = {severity: sum(item["severity"] == severity for item in results) for severity in ("Critical", "High", "Medium", "Low")}
        summary = {"processed": len(results), "needs_review": sum(item["needs_review"] for item in results), "skipped": sum(skipped.values()), **counts}
        output_path = UPLOAD_DIR / f"{job_id}-triaged.xlsx"
        build_workbook(results, summary, output_path)
        job.update({"status": "completed", "progress": 100, "results": results, "summary": summary, "skipped": skipped, "output_path": output_path})
    except Exception as exc:
        job.update({"status": "failed", "error": str(exc)})


@app.post("/uploads", tags=["Bulk triage"])
async def create_upload(file: UploadFile = File(...)):
    """Read an upload, detect a complaint column, and return a ten-row preview."""
    contents = await file.read()
    try:
        parsed = read_upload(file.filename or "upload", contents)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    if len(parsed.rows) > MAX_ROWS:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"File exceeds the {MAX_ROWS:,} row limit.")
    job_id = f"UPL-{uuid.uuid4().hex[:8].upper()}"
    UPLOAD_JOBS[job_id] = {"id": job_id, "status": "awaiting_confirmation", "filename": file.filename, "rows": parsed.rows, "columns": parsed.columns, "suggested_column": parsed.suggested_column, "progress": 0}
    return {"job_id": job_id, "status": "awaiting_confirmation", "columns": parsed.columns, "detected_column": parsed.suggested_column, "preview": preview_rows(parsed.rows, parsed.suggested_column), "row_count": len(parsed.rows), "limits": {"max_bytes": 10 * 1024 * 1024, "max_rows": MAX_ROWS}}


@app.post("/uploads/{job_id}/confirm", tags=["Bulk triage"])
def confirm_upload(job_id: str, req: UploadConfirmRequest, background_tasks: BackgroundTasks):
    job = UPLOAD_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Upload job not found.")
    if req.column_name not in job["columns"]:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Choose a column from the uploaded file.")
    job.update({"column_name": req.column_name, "status": "queued", "progress": 0})
    background_tasks.add_task(_process_upload_job, job_id)
    return {"job_id": job_id, "status": "queued"}


@app.get("/uploads/{job_id}", tags=["Bulk triage"])
def get_upload_status(job_id: str):
    job = UPLOAD_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Upload job not found.")
    return {"job_id": job_id, "status": job["status"], "progress": job["progress"], "summary": job.get("summary"), "skipped": job.get("skipped"), "error": job.get("error")}


@app.get("/uploads/{job_id}/results", tags=["Bulk triage"])
def get_upload_results(job_id: str):
    job = UPLOAD_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Upload job not found.")
    if job["status"] != "completed":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Results are not ready.")
    return {"job_id": job_id, "summary": job["summary"], "skipped": job["skipped"], "results": job["results"]}


@app.get("/uploads/{job_id}/download", tags=["Bulk triage"])
def download_upload_results(job_id: str):
    job = UPLOAD_JOBS.get(job_id)
    if not job or job.get("status") != "completed":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Download is not ready.")
    return FileResponse(job["output_path"], filename="sift-triage-results.xlsx", media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.post("/complaints/{complaint_id}/override", tags=["Triage"])
def override_severity(complaint_id: str, req: OverrideRequest):
    """POST /complaints/{id}/override: body has new_severity and agent_name.
    Returns the updated complaint, writes the audit log and re-runs automation.
    """
    try:
        result = override_complaint_severity(complaint_id, req.new_severity, req.agent_name)
        return result
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@app.post("/complaints/{complaint_id}/undo", tags=["Triage"])
def undo_change(complaint_id: str):
    """POST /complaints/{id}/undo: reverts the last change and compensates its automated actions."""
    try:
        result = undo_last_complaint_change(complaint_id)
        return result
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@app.post("/actions/{action_id}/approve", tags=["Automation"])
def approve_pending_action(action_id: str, req: ApproveActionRequest = ApproveActionRequest()):
    """POST /actions/{id}/approve: approves a pending risky action."""
    try:
        updated = approve_action(action_id, req.agent_name)
        return updated
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@app.get("/queue", tags=["Queue"])
def get_complaint_queue(mode: str = Query("priority", regex="^(arrival|priority)$")):
    """GET /queue?mode=arrival or priority: the list with wait estimates."""
    conn = get_db_connection()
    cursor = conn.cursor()

    if mode == "arrival":
        cursor.execute("SELECT * FROM complaints ORDER BY created_at ASC")
    else:
        # Sift Priority Order: Critical -> High -> Medium -> Low
        cursor.execute(
            """
            SELECT * FROM complaints
            ORDER BY
                CASE severity
                    WHEN 'Critical' THEN 1
                    WHEN 'High' THEN 2
                    WHEN 'Medium' THEN 3
                    WHEN 'Low' THEN 4
                    ELSE 5
                END ASC,
                created_at ASC
            """
        )

    rows = cursor.fetchall()
    items = []
    # Estimated wait accumulation (4 minutes per item)
    accumulated_wait = 0
    for r in rows:
        d = dict(r)
        d["probabilities"] = json.loads(d["probabilities"]) if d["probabilities"] else {}
        d["trigger_terms"] = json.loads(d["trigger_terms"]) if d["trigger_terms"] else []
        d["model_terms"] = json.loads(d["model_terms"]) if d["model_terms"] else []

        # Under Sift priority, auto-closed Low tickets take 0 wait
        if mode == "priority" and d["status"] == "closed" and d["severity"] == "Low":
            d["estimated_wait_min"] = 0
        else:
            d["estimated_wait_min"] = accumulated_wait
            accumulated_wait += 4

        items.append(d)

    conn.close()
    return {"mode": mode, "count": len(items), "queue": items}


@app.get("/metrics", tags=["Metrics"])
def get_metrics():
    """GET /metrics: counts, share handled automatically and override rate."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) as total FROM complaints")
    total = cursor.fetchone()["total"]

    cursor.execute("SELECT severity, COUNT(*) as cnt FROM complaints GROUP BY severity")
    counts_by_severity = {r["severity"]: r["cnt"] for r in cursor.fetchall()}

    cursor.execute("SELECT COUNT(*) as auto_closed FROM complaints WHERE status = 'closed'")
    auto_closed = cursor.fetchone()["auto_closed"]

    cursor.execute("SELECT COUNT(*) as overridden FROM complaints WHERE override_count > 0")
    overridden = cursor.fetchone()["overridden"]

    conn.close()

    share_auto = round((auto_closed / total * 100), 1) if total > 0 else 0.0
    override_rate = round((overridden / total * 100), 1) if total > 0 else 0.0

    return {
        "total_complaints": total,
        "counts_by_severity": counts_by_severity,
        "auto_closed_count": auto_closed,
        "share_handled_automatically_pct": share_auto,
        "overridden_count": overridden,
        "override_rate_pct": override_rate,
    }


@app.get("/simulate", tags=["Simulation"])
def simulate_queues():
    """GET /simulate: arrival order versus Sift priority results for the demo."""
    return run_monte_carlo_simulation(iterations=100)


@app.get("/api/dataset", tags=["Dataset"])
def get_dataset_records(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    severity: Optional[str] = None,
    language: Optional[str] = None,
    search: Optional[str] = None,
):
    """API endpoint to query, browse, and access the raw complaints dataset."""
    indian_csv_path = BASE_DIR / "data" / "raw" / "indian_fintech_complaints.csv"
    if not indian_csv_path.exists():
        raise HTTPException(status_code=404, detail="Dataset not found")

    import pandas as pd
    df = pd.read_csv(indian_csv_path)

    if severity:
        df = df[df["severity"].str.lower() == severity.lower()]
    if language:
        df = df[df["language"].str.lower() == language.lower()]
    if search:
        df = df[df["complaint"].str.contains(search, case=False, na=False)]

    total_records = len(df)
    sliced = df.iloc[offset : offset + limit]

    return {
        "total": total_records,
        "limit": limit,
        "offset": offset,
        "records": sliced.to_dict(orient="records"),
    }


@app.get("/audit_log", tags=["Audit"])
def get_audit_trail(limit: int = 50):
    """Fetch latest audit log entries."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM audit_log ORDER BY timestamp DESC LIMIT ?", (limit,))
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return {"count": len(rows), "logs": rows}


# Mount static directory for UI delivery
if STATIC_DIR.exists():
    app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")
