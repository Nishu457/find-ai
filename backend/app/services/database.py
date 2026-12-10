"""Unified database repository facade delegating to Cloud Firestore or local SQLite."""

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Protocol, Tuple

from app.config import get_settings
from app.services.firestore_store import FirestoreStore
from app.services.sqlite_store import SqliteStore

logger = logging.getLogger(__name__)


class DataStoreProtocol(Protocol):
    """Typed storage contract shared by FirestoreStore and SqliteStore."""

    def create_user(self, user: Dict[str, Any]) -> Dict[str, Any]: ...
    def get_user_by_email(self, email_clean: str) -> Optional[Dict[str, Any]]: ...
    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]: ...
    def create_report(self, report: Dict[str, Any]) -> Dict[str, Any]: ...
    def get_report(self, report_id: str) -> Optional[Dict[str, Any]]: ...
    def list_reports(
        self,
        report_type: Optional[str] = None,
        reporter_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> Tuple[List[Dict[str, Any]], int]: ...
    def update_report_status(self, report_id: str, status: str) -> None: ...
    def update_report_visual_attributes(self, report_id: str, attrs: Dict[str, Any]) -> None: ...
    def get_cached_image_analysis(self, image_hash: str) -> Optional[Dict[str, Any]]: ...
    def set_cached_image_analysis(self, image_hash: str, attributes: Dict[str, Any], now_iso: str) -> None: ...
    def save_image_blob(self, image_id: str, data_b64: str, content_type: str, now_iso: str) -> None: ...
    def get_image_blob(self, image_id: str) -> Optional[str]: ...
    def save_investigation(self, inv: Dict[str, Any]) -> Dict[str, Any]: ...
    def get_investigation(self, inv_id: str) -> Optional[Dict[str, Any]]: ...
    def list_investigations(self, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]: ...
    def save_verification_session(self, session: Dict[str, Any]) -> Dict[str, Any]: ...
    def get_verification_session(self, session_id: str) -> Optional[Dict[str, Any]]: ...
    def list_verification_sessions_for_investigation(self, investigation_id: str) -> List[Dict[str, Any]]: ...
    def create_notification(self, notif: Dict[str, Any]) -> Dict[str, Any]: ...
    def list_notifications(self, user_id: str) -> List[Dict[str, Any]]: ...
    def mark_notification_read(self, notif_id: str, user_id: str) -> bool: ...
    def save_recovery_record(self, rec: Dict[str, Any]) -> Dict[str, Any]: ...
    def get_recovery_record(self, rec_id: str) -> Optional[Dict[str, Any]]: ...
    def list_recovery_records(self, claimant_id: Optional[str] = None) -> List[Dict[str, Any]]: ...
    def add_audit_log(self, entry: Dict[str, Any]) -> None: ...
    def list_audit_logs(self, limit: int = 100) -> List[Dict[str, Any]]: ...
    def upsert_campus_location(self, loc: Dict[str, Any]) -> Dict[str, Any]: ...
    def list_campus_locations(self) -> List[Dict[str, Any]]: ...


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix: str = "") -> str:
    """Generate a compact unique identifier with an optional domain prefix."""
    raw = uuid.uuid4().hex[:12]
    return f"{prefix}_{raw}" if prefix else raw


class DatabaseService:
    """Repository facade switching cleanly between Cloud Firestore and local SQLite."""

    def __init__(self, sqlite_path: Optional[str] = None) -> None:
        settings = get_settings()
        self._mode = "sqlite"
        self._store: DataStoreProtocol
        if settings.firebase_enabled and sqlite_path is None:
            try:
                from firebase_admin import firestore

                from app.core.security import _get_firebase_auth

                _get_firebase_auth()
                self._store = FirestoreStore(firestore.client())
                self._mode = "firestore"
                return
            except Exception as exc:
                logger.warning("Firestore initialization failed; falling back to SQLite: %s", exc)

        self._store = SqliteStore(sqlite_path or settings.sqlite_path)

    @property
    def backend_mode(self) -> str:
        return self._mode

    def create_user(self, user: Dict[str, Any]) -> Dict[str, Any]:
        return self._store.create_user(user)

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        return self._store.get_user_by_email(email.strip().lower())

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        return self._store.get_user_by_id(user_id)

    def create_report(self, report: Dict[str, Any]) -> Dict[str, Any]:
        return self._store.create_report(report)

    def get_report(self, report_id: str) -> Optional[Dict[str, Any]]:
        return self._store.get_report(report_id)

    def list_reports(
        self,
        report_type: Optional[str] = None,
        reporter_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> Tuple[List[Dict[str, Any]], int]:
        return self._store.list_reports(report_type, reporter_id, status, limit, offset)

    def update_report_status(self, report_id: str, status: str) -> None:
        self._store.update_report_status(report_id, status)

    def update_report_visual_attributes(self, report_id: str, attrs: Dict[str, Any]) -> None:
        self._store.update_report_visual_attributes(report_id, attrs)

    def get_cached_image_analysis(self, image_hash: str) -> Optional[Dict[str, Any]]:
        return self._store.get_cached_image_analysis(image_hash)

    def set_cached_image_analysis(self, image_hash: str, attributes: Dict[str, Any]) -> None:
        self._store.set_cached_image_analysis(image_hash, attributes, utc_now_iso())

    def save_image_blob(self, image_id: str, data_b64: str, content_type: str = "image/jpeg") -> None:
        """Persist compact base64 image bytes across container restarts."""
        self._store.save_image_blob(image_id, data_b64, content_type, utc_now_iso())

    def get_image_blob(self, image_id: str) -> Optional[str]:
        """Retrieve persisted base64 image bytes by image_id."""
        return self._store.get_image_blob(image_id)

    def save_investigation(self, inv: Dict[str, Any]) -> Dict[str, Any]:
        return self._store.save_investigation(inv)

    def get_investigation(self, inv_id: str) -> Optional[Dict[str, Any]]:
        return self._store.get_investigation(inv_id)

    def list_investigations(self, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        return self._store.list_investigations(limit, offset)

    def save_verification_session(self, session: Dict[str, Any]) -> Dict[str, Any]:
        return self._store.save_verification_session(session)

    def get_verification_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        return self._store.get_verification_session(session_id)

    def list_verification_sessions_for_investigation(self, investigation_id: str) -> List[Dict[str, Any]]:
        return self._store.list_verification_sessions_for_investigation(investigation_id)

    def create_notification(self, notif: Dict[str, Any]) -> Dict[str, Any]:
        return self._store.create_notification(notif)

    def list_notifications(self, user_id: str) -> List[Dict[str, Any]]:
        return self._store.list_notifications(user_id)

    def mark_notification_read(self, notif_id: str, user_id: str) -> bool:
        return self._store.mark_notification_read(notif_id, user_id)

    def save_recovery_record(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        return self._store.save_recovery_record(rec)

    def get_recovery_record(self, rec_id: str) -> Optional[Dict[str, Any]]:
        return self._store.get_recovery_record(rec_id)

    def list_recovery_records(self, claimant_id: Optional[str] = None) -> List[Dict[str, Any]]:
        return self._store.list_recovery_records(claimant_id)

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
        self._store.add_audit_log(entry)

    def list_audit_logs(self, limit: int = 100) -> List[Dict[str, Any]]:
        return self._store.list_audit_logs(limit)

    def upsert_campus_location(self, loc: Dict[str, Any]) -> Dict[str, Any]:
        return self._store.upsert_campus_location(loc)

    def list_campus_locations(self) -> List[Dict[str, Any]]:
        return self._store.list_campus_locations()


_db_instance: Optional[DatabaseService] = None


def get_db() -> DatabaseService:
    """Return the singleton DatabaseService repository."""
    global _db_instance
    if _db_instance is None:
        _db_instance = DatabaseService()
    return _db_instance
