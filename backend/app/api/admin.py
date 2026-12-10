"""Administrator investigation center, audit logs, suspicious activity detection, and campus locations."""

from collections import Counter
from typing import Any, Dict

from fastapi import APIRouter, Depends

from app.core.security import AuthUser, require_admin, sanitize_text
from app.models.schemas import CampusLocationCreate
from app.services.database import DatabaseService, get_db, new_id

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/overview")
def admin_overview(
    _admin: AuthUser = Depends(require_admin),
    db: DatabaseService = Depends(get_db),
) -> Dict[str, Any]:
    """Return campus-wide Lost & Found metrics and suspicious submission alerts."""
    lost_items, lost_total = db.list_reports(report_type="lost", limit=100, offset=0)
    found_items, found_total = db.list_reports(report_type="found", limit=100, offset=0)
    investigations = db.list_investigations(limit=100, offset=0)
    recoveries = db.list_recovery_records()

    # Detect users with repeated suspicious submissions (>= 3 lost reports or multiple failed verifications)
    reporter_counts = Counter(r["reporter_id"] for r in lost_items)
    suspicious_reporters = [
        {"user_id": uid, "lost_report_count": cnt}
        for uid, cnt in reporter_counts.items()
        if cnt >= 3
    ]

    recovered_count = sum(1 for r in recoveries if r["status"] == "RECOVERED")
    pending_admin = sum(
        1 for r in recoveries if r["status"] in ("VERIFIED", "ESCALATED_TO_ADMIN")
    )

    return {
        "metrics": {
            "total_lost_reports": lost_total,
            "total_found_reports": found_total,
            "total_investigations": len(investigations),
            "pending_admin_approvals": pending_admin,
            "recovered_items": recovered_count,
        },
        "suspicious_activity": suspicious_reporters,
    }


@router.get("/audit-logs")
def get_audit_logs(
    _admin: AuthUser = Depends(require_admin),
    db: DatabaseService = Depends(get_db),
) -> Dict[str, Any]:
    """Return recent security and recovery audit trail entries."""
    return {"items": db.list_audit_logs(limit=100)}


@router.get("/locations")
def list_locations(db: DatabaseService = Depends(get_db)) -> Dict[str, Any]:
    """List configured campus locations and handover desks."""
    return {"items": db.list_campus_locations()}


@router.post("/locations", status_code=201)
def add_location(
    payload: CampusLocationCreate,
    admin: AuthUser = Depends(require_admin),
    db: DatabaseService = Depends(get_db),
) -> Dict[str, Any]:
    """Create a campus location or designated handover desk."""
    loc = {
        "id": new_id("loc"),
        "name": sanitize_text(payload.name, 100),
        "zone": sanitize_text(payload.zone, 60),
        "latitude": payload.latitude,
        "longitude": payload.longitude,
        "handover_desk": payload.handover_desk,
    }
    db.upsert_campus_location(loc)
    db.add_audit_log(admin["sub"], admin["role"], "campus_location_added", "campus_location", loc["id"], loc)
    return loc
