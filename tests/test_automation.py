"""Phase 6 — Automation engine + API tests (uses in-memory test DB via monkeypatching)."""
import json
import os
import sqlite3
import uuid
from pathlib import Path
import pytest

# ── point DB at a temp file so tests are isolated ──────────────────────────
TEST_DB = Path(__file__).resolve().parent.parent / ".test_sift.db"


def _get_test_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(TEST_DB))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@pytest.fixture(autouse=True)
def use_test_db(monkeypatch):
    """Redirect all DB calls to the test DB and wipe it clean between tests."""
    # Patch both import paths that modules use
    import app.db as db_module
    import src.automation as auto_module

    monkeypatch.setattr(db_module, "DB_PATH", TEST_DB)
    monkeypatch.setattr(auto_module, "get_db_connection", _get_test_conn)

    # Also patch db.get_db_connection so init_db writes to test DB
    monkeypatch.setattr(db_module, "get_db_connection", _get_test_conn)

    # Init schema on test DB
    db_module.init_db()
    yield

    # Cleanup
    if TEST_DB.exists():
        TEST_DB.unlink()


def _insert_test_complaint(conn, severity: str = "Critical", status: str = "open") -> str:
    """Insert a minimal complaint row; returns its id."""
    cid = f"CMP-TEST-{uuid.uuid4().hex[:6].upper()}"
    now = "2026-01-01T00:00:00+00:00"
    conn.execute(
        """INSERT INTO complaints
           (id, raw_text, cleaned_text, severity, original_severity,
            confidence, probabilities, rule_fired, rule_name,
            trigger_terms, model_terms, reason, needs_review,
            status, route_to, sla_hours, created_at, updated_at,
            override_count)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            cid,
            "Test complaint text",
            "test complaint text",
            severity,
            severity,
            0.95,
            json.dumps({"Critical": 0.95, "High": 0.03, "Medium": 0.01, "Low": 0.01}),
            0,
            None,
            json.dumps([]),
            json.dumps(["test"]),
            "High confidence prediction",
            0,
            status,
            "escalation_team",
            4,
            now,
            now,
            0,
        ),
    )
    conn.commit()
    return cid


# ─────────────────────────────────────────────────────────────────────────────
# Test 1: execute_triage_automation for Critical complaint
# ─────────────────────────────────────────────────────────────────────────────
def test_critical_automation_creates_actions():
    from src.automation import execute_triage_automation

    conn = _get_test_conn()
    cid = _insert_test_complaint(conn, severity="Critical")
    conn.close()

    actions = execute_triage_automation(
        complaint_id=cid,
        severity="Critical",
        p_low=0.01,
        rule_fired=True,
        needs_review=False,
    )

    assert len(actions) > 0, "Critical complaint must generate ≥ 1 action"
    action_types = [a["action_type"] for a in actions]
    # At minimum an alert/escalation action expected for Critical
    assert any(a_type in ("alert_team", "escalate", "notify_team", "flag_urgent", "escalate_critical", "send_notification") for a_type in action_types), (
        f"Expected an escalation/alert action for Critical; got {action_types}"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Test 2: Low complaint with P(Low) >= 0.85 should auto-close
# ─────────────────────────────────────────────────────────────────────────────
def test_low_complaint_auto_closes():
    from src.automation import execute_triage_automation

    conn = _get_test_conn()
    cid = _insert_test_complaint(conn, severity="Low")
    conn.close()

    actions = execute_triage_automation(
        complaint_id=cid,
        severity="Low",
        p_low=0.92,
        rule_fired=False,
        needs_review=False,
    )

    # Verify complaint status is now closed
    conn = _get_test_conn()
    row = conn.execute("SELECT status FROM complaints WHERE id = ?", (cid,)).fetchone()
    conn.close()
    assert row["status"] == "closed", (
        f"Low complaint with P(Low)=0.92 should be auto-closed, got status={row['status']}"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Test 3: approve_action transitions pending_approval → executed
# ─────────────────────────────────────────────────────────────────────────────
def test_approve_action_transitions_status():
    from src.automation import approve_action

    conn = _get_test_conn()
    cid = _insert_test_complaint(conn, severity="Critical")

    action_id = f"ACT-{uuid.uuid4().hex[:8].upper()}"
    now = "2026-01-01T00:00:00+00:00"
    conn.execute(
        """INSERT INTO actions
           (id, complaint_id, action_type, target, description, status, requires_approval, created_at)
           VALUES (?,?,?,?,?,?,?,?)""",
        (action_id, cid, "freeze_account", "user_account", "Freeze account pending approval", "pending_approval", 1, now),
    )
    conn.commit()
    conn.close()

    result = approve_action(action_id, agent_name="test_agent")
    assert result["status"] == "executed", (
        f"Action should be 'executed' after approval, got '{result['status']}'"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Test 4: undo_last_complaint_change reverts severity & compensates actions
# ─────────────────────────────────────────────────────────────────────────────
def test_undo_reverts_severity_and_compensates():
    from src.automation import execute_triage_automation, override_complaint_severity, undo_last_complaint_change

    conn = _get_test_conn()
    cid = _insert_test_complaint(conn, severity="Low")
    conn.close()

    # Run initial automation
    execute_triage_automation(cid, severity="Low", p_low=0.9, rule_fired=False, needs_review=False)

    # Override to High
    override_complaint_severity(cid, new_severity="High", agent_name="agent_1")

    # Undo
    result = undo_last_complaint_change(cid, agent_name="agent_1")
    assert "reverted_severity" in result
    # The original severity was Low; undo should restore it
    assert result["reverted_severity"] == "Low", (
        f"Expected revert to 'Low', got '{result['reverted_severity']}'"
    )

    # Confirm actions are compensated
    conn = _get_test_conn()
    rows = conn.execute(
        "SELECT status FROM actions WHERE complaint_id = ? AND action_type != 'compensation'",
        (cid,),
    ).fetchall()
    conn.close()
    for row in rows:
        assert row["status"] == "compensated", f"Expected all original actions compensated, got {row['status']}"


# ─────────────────────────────────────────────────────────────────────────────
# Test 5: Audit log has entries for every automated action
# ─────────────────────────────────────────────────────────────────────────────
def test_audit_log_populated_after_triage():
    from src.automation import execute_triage_automation

    conn = _get_test_conn()
    cid = _insert_test_complaint(conn, severity="High")
    conn.close()

    execute_triage_automation(cid, severity="High", p_low=0.02, rule_fired=False, needs_review=False)

    conn = _get_test_conn()
    logs = conn.execute("SELECT * FROM audit_log WHERE complaint_id = ?", (cid,)).fetchall()
    conn.close()
    assert len(logs) > 0, "Audit log must have at least one entry after triage automation"


# ─────────────────────────────────────────────────────────────────────────────
# Test 6: Low with rule_fired=True should NOT auto-close (safety gate)
# ─────────────────────────────────────────────────────────────────────────────
def test_low_with_rule_fired_does_not_auto_close():
    from src.automation import execute_triage_automation

    conn = _get_test_conn()
    cid = _insert_test_complaint(conn, severity="Low")
    conn.close()

    execute_triage_automation(
        complaint_id=cid,
        severity="Low",
        p_low=0.92,
        rule_fired=True,  # rule was fired → safety gate kicks in
        needs_review=False,
    )

    conn = _get_test_conn()
    row = conn.execute("SELECT status FROM complaints WHERE id = ?", (cid,)).fetchone()
    conn.close()
    assert row["status"] != "closed", (
        "Low complaint with rule_fired=True must NOT be auto-closed by safety gate"
    )
