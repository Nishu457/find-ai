"""Cloud Firestore persistence implementation for production deployments."""

from typing import Any, Dict, List, Optional, Tuple

from google.cloud.firestore_v1.base_query import FieldFilter


class FirestoreStore:
    """Repository implementation backed by Google Cloud Firestore."""

    def __init__(self, client: Any) -> None:
        self._client = client

    def _set(self, collection: str, doc_id: str, data: Dict[str, Any]) -> None:
        self._client.collection(collection).document(doc_id).set(data)

    def _get(self, collection: str, doc_id: str) -> Optional[Dict[str, Any]]:
        snap = self._client.collection(collection).document(doc_id).get()
        return snap.to_dict() if snap.exists else None

    @staticmethod
    def _eq(query: Any, field: str, value: Any) -> Any:
        return query.where(filter=FieldFilter(field, "==", value))

    def create_user(self, user: Dict[str, Any]) -> Dict[str, Any]:
        self._set("users", user["id"], user)
        return user

    def get_user_by_email(self, email_clean: str) -> Optional[Dict[str, Any]]:
        docs = self._eq(self._client.collection("users"), "email", email_clean).limit(1).stream()
        for doc in docs:
            return doc.to_dict()
        return None

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        return self._get("users", user_id)

    def create_report(self, report: Dict[str, Any]) -> Dict[str, Any]:
        self._set("reports", report["id"], report)
        return report

    def get_report(self, report_id: str) -> Optional[Dict[str, Any]]:
        return self._get("reports", report_id)

    def list_reports(
        self,
        report_type: Optional[str] = None,
        reporter_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> Tuple[List[Dict[str, Any]], int]:
        query = self._client.collection("reports")
        if report_type:
            query = self._eq(query, "report_type", report_type)
        if reporter_id:
            query = self._eq(query, "reporter_id", reporter_id)
        if status:
            query = self._eq(query, "status", status)
        items = [doc.to_dict() for doc in query.stream()]
        items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        return items[offset : offset + limit], len(items)

    def update_report_status(self, report_id: str, status: str) -> None:
        self._client.collection("reports").document(report_id).update({"status": status})

    def update_report_visual_attributes(self, report_id: str, attrs: Dict[str, Any]) -> None:
        self._client.collection("reports").document(report_id).update({"visual_attributes": attrs})

    def get_cached_image_analysis(self, image_hash: str) -> Optional[Dict[str, Any]]:
        doc = self._get("image_cache", image_hash)
        return doc.get("attributes") if doc else None

    def set_cached_image_analysis(self, image_hash: str, attributes: Dict[str, Any], now_iso: str) -> None:
        self._set("image_cache", image_hash, {"attributes": attributes, "created_at": now_iso})

    def save_image_blob(self, image_id: str, data_b64: str, content_type: str, now_iso: str) -> None:
        self._set("image_blobs", image_id, {"data_b64": data_b64, "content_type": content_type, "created_at": now_iso})

    def get_image_blob(self, image_id: str) -> Optional[str]:
        doc = self._get("image_blobs", image_id)
        return doc.get("data_b64") if doc else None

    def save_investigation(self, inv: Dict[str, Any]) -> Dict[str, Any]:
        self._set("investigations", inv["id"], inv)
        return inv

    def get_investigation(self, inv_id: str) -> Optional[Dict[str, Any]]:
        return self._get("investigations", inv_id)

    def list_investigations(self, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        docs = [doc.to_dict() for doc in self._client.collection("investigations").stream()]
        docs.sort(key=lambda x: x.get("updated_at", ""), reverse=True)
        return docs[offset : offset + limit]

    def save_verification_session(self, session: Dict[str, Any]) -> Dict[str, Any]:
        self._set("verification_sessions", session["id"], session)
        return session

    def get_verification_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        return self._get("verification_sessions", session_id)

    def list_verification_sessions_for_investigation(self, investigation_id: str) -> List[Dict[str, Any]]:
        docs = self._eq(self._client.collection("verification_sessions"), "investigation_id", investigation_id).stream()
        return [doc.to_dict() for doc in docs]

    def create_notification(self, notif: Dict[str, Any]) -> Dict[str, Any]:
        self._set("notifications", notif["id"], notif)
        return notif

    def list_notifications(self, user_id: str) -> List[Dict[str, Any]]:
        docs = self._eq(self._client.collection("notifications"), "user_id", user_id).stream()
        items = [doc.to_dict() for doc in docs]
        items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        return items

    def mark_notification_read(self, notif_id: str, user_id: str) -> bool:
        doc = self._get("notifications", notif_id)
        if not doc or doc.get("user_id") != user_id:
            return False
        self._client.collection("notifications").document(notif_id).update({"is_read": True})
        return True

    def save_recovery_record(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        self._set("recovery_records", rec["id"], rec)
        return rec

    def get_recovery_record(self, rec_id: str) -> Optional[Dict[str, Any]]:
        return self._get("recovery_records", rec_id)

    def list_recovery_records(self, claimant_id: Optional[str] = None) -> List[Dict[str, Any]]:
        query = self._client.collection("recovery_records")
        if claimant_id:
            query = self._eq(query, "claimant_id", claimant_id)
        items = [doc.to_dict() for doc in query.stream()]
        items.sort(key=lambda x: x.get("updated_at", ""), reverse=True)
        return items

    def add_audit_log(self, entry: Dict[str, Any]) -> None:
        self._set("audit_logs", entry["id"], entry)

    def list_audit_logs(self, limit: int = 100) -> List[Dict[str, Any]]:
        docs = [doc.to_dict() for doc in self._client.collection("audit_logs").stream()]
        docs.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        return docs[:limit]

    def upsert_campus_location(self, loc: Dict[str, Any]) -> Dict[str, Any]:
        self._set("campus_locations", loc["id"], loc)
        return loc

    def list_campus_locations(self) -> List[Dict[str, Any]]:
        return [doc.to_dict() for doc in self._client.collection("campus_locations").stream()]
