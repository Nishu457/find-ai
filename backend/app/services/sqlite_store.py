"""SQLite persistence implementation for local and offline fallback mode."""

import json
import sqlite3
from contextlib import contextmanager
from threading import Lock
from typing import Any, Dict, Iterator, List, Optional, Tuple

from app.services.db_schema import init_sqlite_schema


class SqliteStore:
    """Thread-safe SQLite repository storing all FINDR AI collections locally."""

    def __init__(self, sqlite_path: str) -> None:
        self._sqlite_path = sqlite_path
        self._lock = Lock()
        with self._lock, self._conn() as conn:
            init_sqlite_schema(conn)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self._sqlite_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def create_user(self, user: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock, self._conn() as conn:
            conn.execute(
                """INSERT INTO users (id, email, name, role, campus_id, password_hash, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    user["id"], user["email"], user["name"], user["role"],
                    user.get("campus_id"), user["password_hash"], user["created_at"],
                ),
            )
        return user

    def get_user_by_email(self, email_clean: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE email = ?", (email_clean,)).fetchone()
            return dict(row) if row else None

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return dict(row) if row else None

    def create_report(self, report: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock, self._conn() as conn:
            conn.execute(
                """INSERT INTO reports (
                    id, report_type, reporter_id, reporter_name, title, category, description,
                    location_name, campus_zone, latitude, longitude, occurred_at,
                    image_id, image_url, visual_attributes_json, private_evidence_json, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    report["id"], report["report_type"], report["reporter_id"], report["reporter_name"],
                    report["title"], report["category"], report["description"], report["location_name"],
                    report.get("campus_zone"), report.get("latitude"), report.get("longitude"),
                    report["occurred_at"], report.get("image_id"), report.get("image_url"),
                    json.dumps(report.get("visual_attributes")) if report.get("visual_attributes") else None,
                    json.dumps(report.get("private_evidence", [])),
                    report["status"], report["created_at"],
                ),
            )
        return report

    @staticmethod
    def _row_to_report(row: sqlite3.Row) -> Dict[str, Any]:
        data = dict(row)
        data["visual_attributes"] = json.loads(data.pop("visual_attributes_json") or "null")
        data["private_evidence"] = json.loads(data.pop("private_evidence_json") or "[]")
        return data

    def get_report(self, report_id: str) -> Optional[Dict[str, Any]]:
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
        with self._lock, self._conn() as conn:
            conn.execute("UPDATE reports SET status = ? WHERE id = ?", (status, report_id))

    def update_report_visual_attributes(self, report_id: str, attrs: Dict[str, Any]) -> None:
        with self._lock, self._conn() as conn:
            conn.execute(
                "UPDATE reports SET visual_attributes_json = ? WHERE id = ?",
                (json.dumps(attrs), report_id),
            )

    def get_cached_image_analysis(self, image_hash: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute("SELECT attributes_json FROM image_cache WHERE image_hash = ?", (image_hash,)).fetchone()
            return json.loads(row["attributes_json"]) if row else None

    def set_cached_image_analysis(self, image_hash: str, attributes: Dict[str, Any], now_iso: str) -> None:
        with self._lock, self._conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO image_cache (image_hash, attributes_json, created_at) VALUES (?, ?, ?)",
                (image_hash, json.dumps(attributes), now_iso),
            )

    def save_image_blob(self, image_id: str, data_b64: str, content_type: str, now_iso: str) -> None:
        with self._lock, self._conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO image_blobs (image_id, data_b64, content_type, created_at) VALUES (?, ?, ?, ?)",
                (image_id, data_b64, content_type, now_iso),
            )

    def get_image_blob(self, image_id: str) -> Optional[str]:
        with self._conn() as conn:
            row = conn.execute("SELECT data_b64 FROM image_blobs WHERE image_id = ?", (image_id,)).fetchone()
            return row["data_b64"] if row else None

    def save_investigation(self, inv: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock, self._conn() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO investigations (
                    id, lost_report_id, status, ai_mode, ai_error,
                    candidates_json, agent_logs_json, summary, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    inv["id"], inv["lost_report_id"], inv["status"], inv["ai_mode"],
                    inv.get("ai_error"), json.dumps(inv.get("candidates", [])),
                    json.dumps(inv.get("agent_logs", [])), inv.get("summary", ""),
                    inv["created_at"], inv["updated_at"],
                ),
            )
        return inv

    @staticmethod
    def _row_to_inv(row: sqlite3.Row) -> Dict[str, Any]:
        data = dict(row)
        data["candidates"] = json.loads(data.pop("candidates_json") or "[]")
        data["agent_logs"] = json.loads(data.pop("agent_logs_json") or "[]")
        return data

    def get_investigation(self, inv_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM investigations WHERE id = ?", (inv_id,)).fetchone()
            return self._row_to_inv(row) if row else None

    def list_investigations(self, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM investigations ORDER BY updated_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            return [self._row_to_inv(r) for r in rows]

    def save_verification_session(self, session: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock, self._conn() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO verification_sessions (
                    id, investigation_id, found_report_id, claimant_id,
                    questions_json, expected_answers_json, attempts_used, max_attempts,
                    status, expires_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    session["id"], session["investigation_id"], session["found_report_id"],
                    session["claimant_id"], json.dumps(session["questions"]),
                    json.dumps(session["expected_answers"]), session["attempts_used"],
                    session["max_attempts"], session["status"], session["expires_at"],
                    session["created_at"],
                ),
            )
        return session

    def get_verification_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM verification_sessions WHERE id = ?", (session_id,)).fetchone()
            if not row:
                return None
            data = dict(row)
            data["questions"] = json.loads(data.pop("questions_json"))
            data["expected_answers"] = json.loads(data.pop("expected_answers_json"))
            return data

    def list_verification_sessions_for_investigation(self, investigation_id: str) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM verification_sessions WHERE investigation_id = ? ORDER BY created_at DESC",
                (investigation_id,),
            ).fetchall()
            res = []
            for row in rows:
                data = dict(row)
                data["questions"] = json.loads(data.pop("questions_json"))
                data["expected_answers"] = json.loads(data.pop("expected_answers_json"))
                res.append(data)
            return res

    def create_notification(self, notif: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock, self._conn() as conn:
            conn.execute(
                """INSERT INTO notifications (id, user_id, title, message, kind, investigation_id, is_read, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    notif["id"], notif["user_id"], notif["title"], notif["message"],
                    notif["kind"], notif.get("investigation_id"),
                    1 if notif.get("is_read") else 0, notif["created_at"],
                ),
            )
        return notif

    def list_notifications(self, user_id: str) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 50",
                (user_id,),
            ).fetchall()
            return [{**dict(r), "is_read": bool(r["is_read"])} for r in rows]

    def mark_notification_read(self, notif_id: str, user_id: str) -> bool:
        with self._lock, self._conn() as conn:
            cur = conn.execute(
                "UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?",
                (notif_id, user_id),
            )
            return cur.rowcount > 0

    def save_recovery_record(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock, self._conn() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO recovery_records (
                    id, investigation_id, lost_report_id, found_report_id, claimant_id,
                    status, handover_location, handover_code, admin_id, admin_notes, verification_status,
                    created_at, updated_at, recovered_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    rec["id"], rec["investigation_id"], rec["lost_report_id"],
                    rec["found_report_id"], rec["claimant_id"], rec["status"],
                    rec["handover_location"], rec.get("handover_code"), rec.get("admin_id"),
                    rec.get("admin_notes"), rec["verification_status"], rec["created_at"],
                    rec["updated_at"], rec.get("recovered_at"),
                ),
            )
        return rec

    def get_recovery_record(self, rec_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM recovery_records WHERE id = ?", (rec_id,)).fetchone()
            return dict(row) if row else None

    def list_recovery_records(self, claimant_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            if claimant_id:
                rows = conn.execute(
                    "SELECT * FROM recovery_records WHERE claimant_id = ? ORDER BY updated_at DESC",
                    (claimant_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM recovery_records ORDER BY updated_at DESC").fetchall()
            return [dict(r) for r in rows]

    def add_audit_log(self, entry: Dict[str, Any]) -> None:
        with self._lock, self._conn() as conn:
            conn.execute(
                """INSERT INTO audit_logs (id, actor_id, actor_role, action, target_type, target_id, details_json, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    entry["id"], entry["actor_id"], entry["actor_role"], entry["action"],
                    entry["target_type"], entry["target_id"], json.dumps(entry["details"]),
                    entry["created_at"],
                ),
            )

    def list_audit_logs(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
            return [{**dict(r), "details": json.loads(r["details_json"])} for r in rows]

    def upsert_campus_location(self, loc: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock, self._conn() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO campus_locations (id, name, zone, latitude, longitude, handover_desk)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    loc["id"], loc["name"], loc["zone"], loc["latitude"],
                    loc["longitude"], 1 if loc.get("handover_desk") else 0,
                ),
            )
        return loc

    def list_campus_locations(self) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM campus_locations ORDER BY name ASC").fetchall()
            return [{**dict(r), "handover_desk": bool(r["handover_desk"])} for r in rows]
