"""End-to-end recovery lifecycle endpoints with strict RBAC and state machine transitions."""

from typing import Optional

from fastapi import APIRouter, Body, Depends

from app.agents.orchestrator import InvestigationOrchestrator
from app.core.constants import DEFAULT_HANDOVER_LOCATION
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.security import AuthUser, get_current_user, require_admin, sanitize_text
from app.dependencies import get_orchestrator
from app.models.schemas import (
    AdminDecisionRequest,
    ConfirmHandoverRequest,
    RecoveryActionRequest,
    RecoveryRecordPublic,
    RecoveryStatus,
)
from app.services.database import DatabaseService, get_db, new_id, utc_now_iso

router = APIRouter(prefix="/api/recovery", tags=["recovery"])


@router.post("/request", response_model=RecoveryRecordPublic, status_code=201)
async def request_recovery(
    payload: RecoveryActionRequest,
    current_user: AuthUser = Depends(get_current_user),
    db: DatabaseService = Depends(get_db),
    orchestrator: InvestigationOrchestrator = Depends(get_orchestrator),
) -> RecoveryRecordPublic:
    """Create a recovery record once ownership verification is verified or escalated."""
    inv = db.get_investigation(payload.investigation_id)
    if not inv:
        raise NotFoundError("Investigation not found.")
    lost = db.get_report(inv["lost_report_id"])
    found = db.get_report(payload.found_report_id)
    if not lost or not found:
        raise NotFoundError("Report not found.")
    if lost["reporter_id"] != current_user["sub"] and current_user.get("role") != "admin":
        raise ForbiddenError("Only the lost-item reporter can request recovery.")

    sessions = db.list_verification_sessions_for_investigation(inv["id"])
    matching_sessions = [s for s in sessions if s["found_report_id"] == found["id"]]
    if not matching_sessions:
        raise ConflictError("Ownership verification must be completed before requesting recovery.")

    latest = matching_sessions[0]
    if latest["status"] not in ("verified", "escalated"):
        raise ConflictError(f"Cannot request recovery while verification status is '{latest['status']}'.")

    initial_status = (
        RecoveryStatus.VERIFIED.value if latest["status"] == "verified" else RecoveryStatus.ESCALATED_TO_ADMIN.value
    )
    now = utc_now_iso()
    rec = {
        "id": new_id("rec"),
        "investigation_id": inv["id"],
        "lost_report_id": lost["id"],
        "found_report_id": found["id"],
        "claimant_id": current_user["sub"],
        "status": initial_status,
        "handover_location": sanitize_text(payload.handover_location or DEFAULT_HANDOVER_LOCATION, 120),
        "handover_code": None,
        "admin_id": None,
        "admin_notes": sanitize_text(payload.notes or "", 500) or None,
        "verification_status": latest["status"],
        "created_at": now,
        "updated_at": now,
        "recovered_at": None,
    }
    db.save_recovery_record(rec)
    db.add_audit_log(
        current_user["sub"],
        current_user.get("role", "student"),
        "recovery_requested",
        "recovery_record",
        rec["id"],
        {"status": initial_status},
    )
    return RecoveryRecordPublic(**rec)


@router.get("")
def list_recoveries(
    current_user: AuthUser = Depends(get_current_user),
    db: DatabaseService = Depends(get_db),
) -> dict:
    """List recovery records for the current claimant, or all records for admins."""
    claimant_filter = None if current_user.get("role") == "admin" else current_user["sub"]
    records = db.list_recovery_records(claimant_id=claimant_filter)
    return {"items": records, "total": len(records)}


@router.post("/{recovery_id}/admin-decision", response_model=RecoveryRecordPublic)
async def admin_decision(
    recovery_id: str,
    payload: AdminDecisionRequest,
    admin: AuthUser = Depends(require_admin),
    db: DatabaseService = Depends(get_db),
    orchestrator: InvestigationOrchestrator = Depends(get_orchestrator),
) -> RecoveryRecordPublic:
    """Approve or reject a verified/escalated recovery claim (admin only)."""
    rec = db.get_recovery_record(recovery_id)
    if not rec:
        raise NotFoundError("Recovery record not found.")

    target = (
        RecoveryStatus.ADMIN_APPROVED.value
        if payload.decision == "approve"
        else RecoveryStatus.REJECTED.value
    )
    res = await orchestrator.recovery_agent.execute(
        {
            "record": rec,
            "target_status": target,
            "actor_role": admin["role"],
            "actor_id": admin["sub"],
            "handover_location": sanitize_text(payload.handover_location, 120),
            "notes": sanitize_text(payload.notes or "", 500),
        }
    )
    if not res["ok"]:
        raise ConflictError(res.get("error", "Recovery transition failed."))

    updated = db.get_recovery_record(recovery_id)
    await orchestrator.notification_agent.execute(
        {
            "notifications": [
                {
                    "user_id": updated["claimant_id"],
                    "title": f"Recovery Request {target.replace('_', ' ').title()}",
                    "message": (
                        f"Your recovery request for case {updated['investigation_id']} was approved. "
                        f"Handover Desk: {updated['handover_location']}. Pickup Code: {updated.get('handover_code', '')}."
                        if target == RecoveryStatus.ADMIN_APPROVED.value
                        else f"Your recovery request for case {updated['investigation_id']} was rejected by admin."
                    ),
                    "kind": "recovery",
                    "investigation_id": updated["investigation_id"],
                }
            ]
        }
    )
    return RecoveryRecordPublic(**updated)


@router.post("/{recovery_id}/confirm-handover", response_model=RecoveryRecordPublic)
async def confirm_handover(
    recovery_id: str,
    payload: Optional[ConfirmHandoverRequest] = Body(default=None),
    admin: AuthUser = Depends(require_admin),
    db: DatabaseService = Depends(get_db),
    orchestrator: InvestigationOrchestrator = Depends(get_orchestrator),
) -> RecoveryRecordPublic:
    """Confirm physical handover (validating pickup code when present) and mark item RECOVERED."""
    rec = db.get_recovery_record(recovery_id)
    if not rec:
        raise NotFoundError("Recovery record not found.")

    res = await orchestrator.recovery_agent.execute(
        {
            "record": rec,
            "target_status": RecoveryStatus.RECOVERED.value,
            "actor_role": admin["role"],
            "actor_id": admin["sub"],
            "handover_code": payload.handover_code if payload else None,
        }
    )
    if not res["ok"]:
        raise ConflictError(res.get("error", "Could not confirm handover."))

    updated = db.get_recovery_record(recovery_id)
    found_report = db.get_report(updated["found_report_id"])
    notifs = [
        {
            "user_id": updated["claimant_id"],
            "title": "Item Successfully Recovered",
            "message": f"Handover confirmed at {updated['handover_location']}. Case {updated['investigation_id']} is now RECOVERED.",
            "kind": "recovery",
            "investigation_id": updated["investigation_id"],
        }
    ]
    if found_report:
        notifs.append(
            {
                "user_id": found_report["reporter_id"],
                "title": "Found Item Returned to Owner",
                "message": f"Thank you! '{found_report['title']}' has been safely returned and marked RECOVERED.",
                "kind": "recovery",
                "investigation_id": updated["investigation_id"],
            }
        )
    await orchestrator.notification_agent.execute({"notifications": notifs})
    return RecoveryRecordPublic(**updated)
