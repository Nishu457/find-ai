"""Unified database service supporting Cloud Firestore and local SQLite persistence."""

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from threading import Lock
from typing import Any, Dict, Iterator, List, Optional, Tuple

from app.config import get_settings


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix: str = "") -> str:
    raw = uuid.uuid4().hex[:12]
    return f"{prefix}_{raw}" if prefix else raw


class DatabaseService:
    """Repository abstraction over Cloud Firestore (prod) and SQLite (local/demo)."""

    def __init__(self, sqlite_path: Optional[str] = None) -> None:
        self._settings = get_settings()
        self._sqlite_path = sqlite_path or self._settings.sqlite_path
        self._lock = Lock()
        self._firestore_client = None
        if self._settings.firebase_enabled and sqlite_path is None:
            try:
                from firebase_admin import firestore
                from app.core.security import _get_firebase_auth

                _get_firebase_auth()
                self._firestore_client = firestore.client()
            except Exception:
                self._firestore_client = None

        if self._firestore_client is None:
            self._init_sqlite()

    @property
    def backend_mode(self) -> str:
        return "firestore" if self._firestore_client is not None else "sqlite"

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self._sqlite_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_sqlite(self) -> None:
        with self._lock, self._conn() as conn:
            conn.executescript(
                """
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
            )

    # --- Generic helpers for Firestore vs SQLite ---
    def _fs_set(self, collection: str, doc_id: str, data: Dict[str, Any]) -> None:
        self._firestore_client.collection(collection).document(doc_id).set(data)

    def _fs_get(self, collection: str, doc_id: str) -> Optional[Dict[str, Any]]:
        snap = self._firestore_client.collection(collection).document(doc_id).get()
        return snap.to_dict() if snap.exists else None

    @staticmethod
    def _fs_eq(query, field: str, value: Any):
        from google.cloud.firestore_v1.base_query import FieldFilter

        return query.where(filter=FieldFilter(field, "==", value))

    # --- Users ---
    def create_user(self, user: Dict[str, Any]) -> Dict[str, Any]:
        if self._firestore_client:
            self._fs_set("users", user["id"], user)
            return user
        with self._lock, self._conn() as conn:
            conn.execute(
                """INSERT INTO users (id, email, name, role, campus_id, password_hash, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    user["id"],
                    user["email"],
                    user["name"],
                    user["role"],
                    user.get("campus_id"),
                    user["password_hash"],
                    user["created_at"],
                ),
            )
        return user

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        email_clean = email.strip().lower()
        if self._firestore_client:
            docs = self._fs_eq(self._firestore_client.collection("users"), "email", email_clean).limit(1).stream()
            for d in docs:
                return d.to_dict()
            return None
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE email = ?", (email_clean,)).fetchone()
            return dict(row) if row else None

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        if self._firestore_client:
            return self._fs_get("users", user_id)
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return dict(row) if row else None

    # --- Reports ---
    def create_report(self, report: Dict[str, Any]) -> Dict[str, Any]:
        if self._firestore_client:
            self._fs_set("reports", report["id"], report)
            return report
        with self._lock, self._conn() as conn:
            conn.execute(
                """INSERT INTO reports (
                    id, report_type, reporter_id, reporter_name, title, category, description,
                    location_name, campus_zone, latitude, longitude, occurred_at,
                    image_id, image_url, visual_attributes_json, private_evidence_json, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    report["id"],
                    report["report_type"],
                    report["reporter_id"],
                    report["reporter_name"],
                    report["title"],
                    report["category"],
                    report["description"],
                    report["location_name"],
                    report.get("campus_zone"),
                    report.get("latitude"),
                    report.get("longitude"),
                    report["occurred_at"],
                    report.get("image_id"),
                    report.get("image_url"),
                    json.dumps(report.get("visual_attributes")) if report.get("visual_attributes") else None,
                    json.dumps(report.get("private_evidence", [])),
                    report["status"],
                    report["created_at"],
                ),
            )
        return report

    def _row_to_report(self, row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        d["visual_attributes"] = json.loads(d.pop("visual_attributes_json") or "null")
        d["private_evidence"] = json.loads(d.pop("private_evidence_json") or "[]")
        return d

    def get_report(self, report_id: str) -> Optional[Dict[str, Any]]:
        if self._firestore_client:
            return self._fs_get("reports", report_id)
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
            return self._row_to_report(row) if row else None

    def list_reports(
        self,
        report_type: Optional[str] = None,
        reporter_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> Tuple[List[Dict[str, Any]], int]:
        if self._firestore_client:
            query = self._firestore_client.collection("reports")
            if report_type:
                query = self._fs_eq(query, "report_type", report_type)
            if reporter_id:
                query = self._fs_eq(query, "reporter_id", reporter_id)
            if status:
                query = self._fs_eq(query, "status", status)
            items = [d.to_dict() for d in query.stream()]
            items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            return items[offset : offset + limit], len(items)

        clauses: List[str] = []
        params: List[Any] = []
        if report_type:
            clauses.append("report_type = ?")
            params.append(report_type)
        if reporter_id:
            clauses.append("reporter_id = ?")
            params.append(reporter_id)
        if status:
            clauses.append("status = ?")
            params.append(status)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._conn() as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM reports {where_sql}", params).fetchone()[0]
            rows = conn.execute(
                f"SELECT * FROM reports {where_sql} ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (*params, limit, offset),
            ).fetchall()
            return [self._row_to_report(r) for r in rows], total

    def update_report_status(self, report_id: str, status: str) -> None:
        if self._firestore_client:
            self._firestore_client.collection("reports").document(report_id).update({"status": status})
            return
        with self._lock, self._conn() as conn:
            conn.execute("UPDATE reports SET status = ? WHERE id = ?", (status, report_id))

    def update_report_visual_attributes(self, report_id: str, attrs: Dict[str, Any]) -> None:
        if self._firestore_client:
            self._firestore_client.collection("reports").document(report_id).update({"visual_attributes": attrs})
            return
        with self._lock, self._conn() as conn:
            conn.execute(
                "UPDATE reports SET visual_attributes_json = ? WHERE id = ?",
                (json.dumps(attrs), report_id),
            )

    # --- Image Analysis Cache ---
    def get_cached_image_analysis(self, image_hash: str) -> Optional[Dict[str, Any]]:
        if self._firestore_client:
            doc = self._fs_get("image_cache", image_hash)
            return doc.get("attributes") if doc else None
        with self._conn() as conn:
            row = conn.execute("SELECT attributes_json FROM image_cache WHERE image_hash = ?", (image_hash,)).fetchone()
            return json.loads(row["attributes_json"]) if row else None

    def set_cached_image_analysis(self, image_hash: str, attributes: Dict[str, Any]) -> None:
        if self._firestore_client:
            self._fs_set("image_cache", image_hash, {"attributes": attributes, "created_at": utc_now_iso()})
            return
        with self._lock, self._conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO image_cache (image_hash, attributes_json, created_at) VALUES (?, ?, ?)",
                (image_hash, json.dumps(attributes), utc_now_iso()),
            )

    # --- Investigations ---
    def save_investigation(self, inv: Dict[str, Any]) -> Dict[str, Any]:
        if self._firestore_client:
            self._fs_set("investigations", inv["id"], inv)
            return inv
        with self._lock, self._conn() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO investigations (
                    id, lost_report_id, status, ai_mode, ai_error,
                    candidates_json, agent_logs_json, summary, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    inv["id"],
                    inv["lost_report_id"],
                    inv["status"],
                    inv["ai_mode"],
                    inv.get("ai_error"),
                    json.dumps(inv.get("candidates", [])),
                    json.dumps(inv.get("agent_logs", [])),
                    inv.get("summary", ""),
                    inv["created_at"],
                    inv["updated_at"],
                ),
            )
        return inv

    def _row_to_inv(self, row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        d["candidates"] = json.loads(d.pop("candidates_json") or "[]")
        d["agent_logs"] = json.loads(d.pop("agent_logs_json") or "[]")
        return d

    def get_investigation(self, inv_id: str) -> Optional[Dict[str, Any]]:
        if self._firestore_client:
            return self._fs_get("investigations", inv_id)
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM investigations WHERE id = ?", (inv_id,)).fetchone()
            return self._row_to_inv(row) if row else None

    def list_investigations(self, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        if self._firestore_client:
            docs = [d.to_dict() for d in self._firestore_client.collection("investigations").stream()]
            docs.sort(key=lambda x: x.get("updated_at", ""), reverse=True)
            return docs[offset : offset + limit]
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM investigations ORDER BY updated_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            return [self._row_to_inv(r) for r in rows]

    # --- Verification Sessions ---
    def save_verification_session(self, session: Dict[str, Any]) -> Dict[str, Any]:
        if self._firestore_client:
            self._fs_set("verification_sessions", session["id"], session)
            return session
        with self._lock, self._conn() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO verification_sessions (
                    id, investigation_id, found_report_id, claimant_id,
                    questions_json, expected_answers_json, attempts_used, max_attempts,
                    status, expires_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    session["id"],
                    session["investigation_id"],
                    session["found_report_id"],
                    session["claimant_id"],
                    json.dumps(session["questions"]),
                    json.dumps(session["expected_answers"]),
                    session["attempts_used"],
                    session["max_attempts"],
                    session["status"],
                    session["expires_at"],
                    session["created_at"],
                ),
            )
        return session

    def get_verification_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        if self._firestore_client:
            return self._fs_get("verification_sessions", session_id)
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM verification_sessions WHERE id = ?", (session_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            d["questions"] = json.loads(d.pop("questions_json"))
            d["expected_answers"] = json.loads(d.pop("expected_answers_json"))
            return d

    def list_verification_sessions_for_investigation(self, investigation_id: str) -> List[Dict[str, Any]]:
        if self._firestore_client:
            docs = self._fs_eq(
                self._firestore_client.collection("verification_sessions"),
                "investigation_id",
                investigation_id,
            ).stream()
            return [d.to_dict() for d in docs]
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM verification_sessions WHERE investigation_id = ? ORDER BY created_at DESC",
                (investigation_id,),
            ).fetchall()
            res = []
            for row in rows:
                d = dict(row)
                d["questions"] = json.loads(d.pop("questions_json"))
                d["expected_answers"] = json.loads(d.pop("expected_answers_json"))
                res.append(d)
            return res

    # --- Notifications ---
    def create_notification(self, notif: Dict[str, Any]) -> Dict[str, Any]:
        if self._firestore_client:
            self._fs_set("notifications", notif["id"], notif)
            return notif
        with self._lock, self._conn() as conn:
            conn.execute(
                """INSERT INTO notifications (id, user_id, title, message, kind, investigation_id, is_read, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    notif["id"],
                    notif["user_id"],
                    notif["title"],
                    notif["message"],
                    notif["kind"],
                    notif.get("investigation_id"),
                    1 if notif.get("is_read") else 0,
                    notif["created_at"],
                ),
            )
        return notif

    def list_notifications(self, user_id: str) -> List[Dict[str, Any]]:
        if self._firestore_client:
            docs = self._fs_eq(self._firestore_client.collection("notifications"), "user_id", user_id).stream()
            items = [d.to_dict() for d in docs]
            items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            return items
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 50",
                (user_id,),
            ).fetchall()
            return [{**dict(r), "is_read": bool(r["is_read"])} for r in rows]

    def mark_notification_read(self, notif_id: str, user_id: str) -> bool:
        if self._firestore_client:
            doc = self._fs_get("notifications", notif_id)
            if not doc or doc.get("user_id") != user_id:
                return False
            self._firestore_client.collection("notifications").document(notif_id).update({"is_read": True})
            return True
        with self._lock, self._conn() as conn:
            cur = conn.execute(
                "UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?",
                (notif_id, user_id),
            )
            return cur.rowcount > 0

    # --- Recovery Records ---
    def save_recovery_record(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        if self._firestore_client:
            self._fs_set("recovery_records", rec["id"], rec)
            return rec
        with self._lock, self._conn() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO recovery_records (
                    id, investigation_id, lost_report_id, found_report_id, claimant_id,
                    status, handover_location, admin_id, admin_notes, verification_status,
                    created_at, updated_at, recovered_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    rec["id"],
                    rec["investigation_id"],
                    rec["lost_report_id"],
                    rec["found_report_id"],
                    rec["claimant_id"],
                    rec["status"],
                    rec["handover_location"],
                    rec.get("admin_id"),
                    rec.get("admin_notes"),
                    rec["verification_status"],
                    rec["created_at"],
                    rec["updated_at"],
                    rec.get("recovered_at"),
                ),
            )
        return rec

    def get_recovery_record(self, rec_id: str) -> Optional[Dict[str, Any]]:
        if self._firestore_client:
            return self._fs_get("recovery_records", rec_id)
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM recovery_records WHERE id = ?", (rec_id,)).fetchone()
            return dict(row) if row else None

    def list_recovery_records(self, claimant_id: Optional[str] = None) -> List[Dict[str, Any]]:
        if self._firestore_client:
            query = self._firestore_client.collection("recovery_records")
            if claimant_id:
                query = self._fs_eq(query, "claimant_id", claimant_id)
            items = [d.to_dict() for d in query.stream()]
            items.sort(key=lambda x: x.get("updated_at", ""), reverse=True)
            return items
        with self._conn() as conn:
            if claimant_id:
                rows = conn.execute(
                    "SELECT * FROM recovery_records WHERE claimant_id = ? ORDER BY updated_at DESC",
                    (claimant_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM recovery_records ORDER BY updated_at DESC").fetchall()
            return [dict(r) for r in rows]

    # --- Audit Logs ---
    def add_audit_log(
        self,
        actor_id: str,
        actor_role: str,
        action: str,
        target_type: str,
        target_id: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        entry = {
            "id": new_id("aud"),
            "actor_id": actor_id,
            "actor_role": actor_role,
            "action": action,
            "target_type": target_type,
            "target_id": target_id,
            "details": details or {},
            "created_at": utc_now_iso(),
        }
        if self._firestore_client:
            self._fs_set("audit_logs", entry["id"], entry)
            return
        with self._lock, self._conn() as conn:
            conn.execute(
                """INSERT INTO audit_logs (id, actor_id, actor_role, action, target_type, target_id, details_json, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    entry["id"],
                    actor_id,
                    actor_role,
                    action,
                    target_type,
                    target_id,
                    json.dumps(entry["details"]),
                    entry["created_at"],
                ),
            )

    def list_audit_logs(self, limit: int = 100) -> List[Dict[str, Any]]:
        if self._firestore_client:
            docs = [d.to_dict() for d in self._firestore_client.collection("audit_logs").stream()]
            docs.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            return docs[:limit]
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [{**dict(r), "details": json.loads(r["details_json"])} for r in rows]

    # --- Campus Locations ---
    def upsert_campus_location(self, loc: Dict[str, Any]) -> Dict[str, Any]:
        if self._firestore_client:
            self._fs_set("campus_locations", loc["id"], loc)
            return loc
        with self._lock, self._conn() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO campus_locations (id, name, zone, latitude, longitude, handover_desk)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (loc["id"], loc["name"], loc["zone"], loc["latitude"], loc["longitude"], 1 if loc.get("handover_desk") else 0),
            )
        return loc

    def list_campus_locations(self) -> List[Dict[str, Any]]:
        if self._firestore_client:
            return [d.to_dict() for d in self._firestore_client.collection("campus_locations").stream()]
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM campus_locations ORDER BY name ASC").fetchall()
            return [{**dict(r), "handover_desk": bool(r["handover_desk"])} for r in rows]


_db_instance: Optional[DatabaseService] = None


def get_db() -> DatabaseService:
    global _db_instance
    if _db_instance is None:
        _db_instance = DatabaseService()
    return _db_instance
