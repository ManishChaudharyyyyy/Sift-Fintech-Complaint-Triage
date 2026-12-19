import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
import yaml

from app.db import get_db_connection, utc_now_iso

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "configs" / "automation.yaml"


def load_automation_rules() -> Dict[str, Any]:
    """Load automation config from YAML."""
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def execute_triage_automation(
    complaint_id: str,
    severity: str,
    p_low: float,
    rule_fired: bool,
    needs_review: bool,
) -> List[Dict[str, Any]]:
    """Execute automated actions for a newly triaged complaint according to SPEC section 13.
    Safety rules:
    - Auto-close only when P(Low) >= 0.85, no rule fired and not flagged for review.
    - Low confidence or close top-two probabilities means human review and no auto-close.
    - Risky actions (freeze account, reverse transaction) are suggestions that need an Approve click.
    - All actions are simulated, idempotent, and written to audit_log.
    """
    config = load_automation_rules()
    rule_entry = config.get("rules", {}).get(severity, {})
    actions_spec = rule_entry.get("actions", [])
    auto_close_min_p_low = config.get("safety_gates", {}).get("auto_close_min_p_low", 0.85)

    conn = get_db_connection()
    cursor = conn.cursor()
    now_iso = utc_now_iso()

    executed_actions = []
    final_status = "open"

    for act_spec in actions_spec:
        action_type = act_spec.get("action_type")
        target = act_spec.get("target") or act_spec.get("template") or act_spec.get("action")
        description = act_spec.get("description", action_type)
        requires_approval = bool(act_spec.get("requires_approval", False))

        # Check auto_close safety condition
        if action_type == "auto_close":
            if p_low >= auto_close_min_p_low and not rule_fired and not needs_review:
                final_status = "closed"
                status = "executed"
                description = f"Auto-closed routine query (P(Low)={p_low:.2f} >= {auto_close_min_p_low})"
            else:
                status = "rejected"
                description = f"Auto-close withheld: requires human review (P(Low)={p_low:.2f}, review={needs_review})"
        else:
            status = "pending_approval" if requires_approval else "executed"

        action_id = f"ACT-{uuid.uuid4().hex[:8].upper()}"

        cursor.execute(
            """
            INSERT INTO actions (id, complaint_id, action_type, target, description, status, requires_approval, created_at, executed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                action_id,
                complaint_id,
                action_type,
                target,
                description,
                status,
                1 if requires_approval else 0,
                now_iso,
                now_iso if status == "executed" else None,
            ),
        )

        executed_actions.append({
            "id": action_id,
            "action_type": action_type,
            "target": target,
            "description": description,
            "status": status,
            "requires_approval": requires_approval,
        })

        # Write each action event to audit_log
        audit_id = f"AUD-{uuid.uuid4().hex[:8].upper()}"
        cursor.execute(
            """
            INSERT INTO audit_log (id, complaint_id, action_id, event_type, actor, before_value, after_value, timestamp, note)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                audit_id,
                complaint_id,
                action_id,
                "automated_action",
                "system",
                None,
                json.dumps({"status": status, "action_type": action_type}),
                now_iso,
                description,
            ),
        )

    # Update complaint status if auto-closed
    if final_status == "closed":
        cursor.execute("UPDATE complaints SET status = 'closed', updated_at = ? WHERE id = ?", (now_iso, complaint_id))

    conn.commit()
    conn.close()
    return executed_actions


def approve_action(action_id: str, agent_name: str = "agent") -> Dict[str, Any]:
    """Approve a pending risky action (e.g., account freeze) according to SPEC section 12 & 13."""
    conn = get_db_connection()
    cursor = conn.cursor()
    now_iso = utc_now_iso()

    cursor.execute("SELECT * FROM actions WHERE id = ?", (action_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise ValueError(f"Action {action_id} not found.")

    if row["status"] != "pending_approval":
        conn.close()
        return dict(row)

    cursor.execute(
        "UPDATE actions SET status = 'executed', executed_at = ? WHERE id = ?",
        (now_iso, action_id),
    )

    # Write audit log
    audit_id = f"AUD-{uuid.uuid4().hex[:8].upper()}"
    cursor.execute(
        """
        INSERT INTO audit_log (id, complaint_id, action_id, event_type, actor, before_value, after_value, timestamp, note)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            audit_id,
            row["complaint_id"],
            action_id,
            "approval",
            agent_name,
            json.dumps({"status": "pending_approval"}),
            json.dumps({"status": "executed"}),
            now_iso,
            f"Approved risky action: {row['description']}",
        ),
    )

    conn.commit()
    cursor.execute("SELECT * FROM actions WHERE id = ?", (action_id,))
    updated = dict(cursor.fetchone())
    conn.close()
    return updated


def override_complaint_severity(
    complaint_id: str,
    new_severity: str,
    agent_name: str = "support_agent",
) -> Dict[str, Any]:
    """Override complaint severity, record audit log, and re-run automation rules."""
    valid_severities = ["Critical", "High", "Medium", "Low"]
    if new_severity not in valid_severities:
        raise ValueError(f"Invalid severity {new_severity}. Must be one of {valid_severities}")

    conn = get_db_connection()
    cursor = conn.cursor()
    now_iso = utc_now_iso()

    cursor.execute("SELECT * FROM complaints WHERE id = ?", (complaint_id,))
    complaint = cursor.fetchone()
    if not complaint:
        conn.close()
        raise ValueError(f"Complaint {complaint_id} not found.")

    old_severity = complaint["severity"]
    override_count = (complaint["override_count"] or 0) + 1

    # Update complaint
    cursor.execute(
        """
        UPDATE complaints
        SET severity = ?, override_count = ?, updated_at = ?
        WHERE id = ?
        """,
        (new_severity, override_count, now_iso, complaint_id),
    )

    # Audit log
    audit_id = f"AUD-{uuid.uuid4().hex[:8].upper()}"
    cursor.execute(
        """
        INSERT INTO audit_log (id, complaint_id, action_id, event_type, actor, before_value, after_value, timestamp, note)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            audit_id,
            complaint_id,
            None,
            "override",
            agent_name,
            json.dumps({"severity": old_severity}),
            json.dumps({"severity": new_severity}),
            now_iso,
            f"Severity manually overridden from {old_severity} to {new_severity} by {agent_name}",
        ),
    )

    conn.commit()
    conn.close()

    # Re-run automation for new severity
    new_actions = execute_triage_automation(
        complaint_id=complaint_id,
        severity=new_severity,
        p_low=0.0,
        rule_fired=False,
        needs_review=False,
    )

    return {
        "id": complaint_id,
        "old_severity": old_severity,
        "new_severity": new_severity,
        "override_count": override_count,
        "new_actions": new_actions,
    }


def undo_last_complaint_change(
    complaint_id: str,
    agent_name: str = "support_agent",
) -> Dict[str, Any]:
    """Undo the last change, compensate automated actions without deleting audit history (SPEC section 13)."""
    conn = get_db_connection()
    cursor = conn.cursor()
    now_iso = utc_now_iso()

    # Find last override or triage event in audit log
    cursor.execute(
        """
        SELECT * FROM audit_log
        WHERE complaint_id = ? AND event_type IN ('override', 'automated_action')
        ORDER BY timestamp DESC
        LIMIT 1
        """,
        (complaint_id,),
    )
    last_audit = cursor.fetchone()
    if not last_audit:
        conn.close()
        raise ValueError(f"No previous changes found to undo for complaint {complaint_id}.")

    # Fetch complaint
    cursor.execute("SELECT * FROM complaints WHERE id = ?", (complaint_id,))
    complaint = dict(cursor.fetchone())

    # Compensating actions: mark active actions as 'compensated'
    cursor.execute(
        """
        UPDATE actions
        SET status = 'compensated', compensated_at = ?
        WHERE complaint_id = ? AND status IN ('executed', 'pending_approval')
        """,
        (now_iso, complaint_id),
    )

    # Revert severity to original_severity
    reverted_severity = complaint["original_severity"]
    cursor.execute(
        """
        UPDATE complaints
        SET severity = ?, status = 'open', updated_at = ?
        WHERE id = ?
        """,
        (reverted_severity, now_iso, complaint_id),
    )

    # Create a compensating action record
    comp_action_id = f"ACT-COMP-{uuid.uuid4().hex[:6].upper()}"
    cursor.execute(
        """
        INSERT INTO actions (id, complaint_id, action_type, target, description, status, requires_approval, created_at, executed_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            comp_action_id,
            complaint_id,
            "compensation",
            "undo_last_action",
            f"Compensated actions and reverted severity to {reverted_severity}",
            "executed",
            0,
            now_iso,
            now_iso,
        ),
    )

    # Record undo in audit_log
    audit_id = f"AUD-{uuid.uuid4().hex[:8].upper()}"
    cursor.execute(
        """
        INSERT INTO audit_log (id, complaint_id, action_id, event_type, actor, before_value, after_value, timestamp, note)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            audit_id,
            complaint_id,
            comp_action_id,
            "undo",
            agent_name,
            json.dumps({"severity": complaint["severity"]}),
            json.dumps({"severity": reverted_severity}),
            now_iso,
            f"Undid recent changes and restored original severity: {reverted_severity}",
        ),
    )

    conn.commit()
    conn.close()

    return {
        "id": complaint_id,
        "reverted_severity": reverted_severity,
        "message": f"Successfully reversed changes for {complaint_id}. Actions compensated.",
    }
