import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional
import datetime

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "sift.db"


def get_db_connection() -> sqlite3.Connection:
    """Create or connect to SQLite database with WAL mode and foreign keys enabled."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Initialize database schema according to SPEC sections 7, 8, 12, 13."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS complaints (
        id TEXT PRIMARY KEY,
        raw_text TEXT NOT NULL,
        cleaned_text TEXT,
        severity TEXT NOT NULL,
        original_severity TEXT NOT NULL,
        confidence REAL,
        probabilities TEXT,
        rule_fired INTEGER DEFAULT 0,
        rule_name TEXT,
        trigger_terms TEXT,
        model_terms TEXT,
        reason TEXT,
        needs_review INTEGER DEFAULT 0,
        status TEXT DEFAULT 'open',
        route_to TEXT,
        sla_hours INTEGER,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        sla_deadline TEXT,
        override_count INTEGER DEFAULT 0,
        language TEXT DEFAULT 'english',
        source TEXT DEFAULT 'api'
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS actions (
        id TEXT PRIMARY KEY,
        complaint_id TEXT NOT NULL,
        action_type TEXT NOT NULL,
        target TEXT,
        description TEXT NOT NULL,
        status TEXT NOT NULL,
        requires_approval INTEGER DEFAULT 0,
        created_at TEXT NOT NULL,
        executed_at TEXT,
        compensated_at TEXT,
        FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_log (
        id TEXT PRIMARY KEY,
        complaint_id TEXT,
        action_id TEXT,
        event_type TEXT NOT NULL,
        actor TEXT NOT NULL,
        before_value TEXT,
        after_value TEXT,
        timestamp TEXT NOT NULL,
        note TEXT
    );
    """)

    conn.commit()
    conn.close()


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO format."""
    return datetime.datetime.now(datetime.timezone.utc).isoformat()
