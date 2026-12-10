"""SQLite DDL schema and lightweight migrations for local/fallback persistence."""

import sqlite3

INIT_SQLITE_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    campus_id TEXT,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reports (
    id TEXT PRIMARY KEY,
    report_type TEXT NOT NULL,
    reporter_id TEXT NOT NULL,
    reporter_name TEXT NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    location_name TEXT NOT NULL,
    campus_zone TEXT,
    latitude REAL,
    longitude REAL,
    occurred_at TEXT NOT NULL,
    image_id TEXT,
    image_url TEXT,
    visual_attributes_json TEXT,
    private_evidence_json TEXT,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_reports_type_status ON reports(report_type, status);
CREATE INDEX IF NOT EXISTS idx_reports_reporter ON reports(reporter_id);

CREATE TABLE IF NOT EXISTS image_cache (
    image_hash TEXT PRIMARY KEY,
    attributes_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS image_blobs (
    image_id TEXT PRIMARY KEY,
    data_b64 TEXT NOT NULL,
    content_type TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS investigations (
    id TEXT PRIMARY KEY,
    lost_report_id TEXT NOT NULL,
    status TEXT NOT NULL,
    ai_mode TEXT NOT NULL,
    ai_error TEXT,
    candidates_json TEXT NOT NULL,
    agent_logs_json TEXT NOT NULL,
    summary TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_inv_lost ON investigations(lost_report_id);

CREATE TABLE IF NOT EXISTS verification_sessions (
    id TEXT PRIMARY KEY,
    investigation_id TEXT NOT NULL,
    found_report_id TEXT NOT NULL,
    claimant_id TEXT NOT NULL,
    questions_json TEXT NOT NULL,
    expected_answers_json TEXT NOT NULL,
    attempts_used INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 3,
    status TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    kind TEXT NOT NULL,
    investigation_id TEXT,
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_notif_user ON notifications(user_id, is_read);

CREATE TABLE IF NOT EXISTS recovery_records (
    id TEXT PRIMARY KEY,
    investigation_id TEXT NOT NULL,
    lost_report_id TEXT NOT NULL,
    found_report_id TEXT NOT NULL,
    claimant_id TEXT NOT NULL,
    status TEXT NOT NULL,
    handover_location TEXT NOT NULL,
    handover_code TEXT,
    admin_id TEXT,
    admin_notes TEXT,
    verification_status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    recovered_at TEXT
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id TEXT PRIMARY KEY,
    actor_id TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    action TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS campus_locations (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    zone TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    handover_desk INTEGER NOT NULL DEFAULT 0
);
"""


def init_sqlite_schema(conn: sqlite3.Connection) -> None:
    """Create tables if absent and apply additive column migrations safely."""
    conn.executescript(INIT_SQLITE_SQL)
    cols = {row[1] for row in conn.execute("PRAGMA table_info(recovery_records)").fetchall()}
    if "handover_code" not in cols:
        conn.execute("ALTER TABLE recovery_records ADD COLUMN handover_code TEXT")
