"""Agent H — Recovery Agent: coordinates handover and enforces controlled recovery state transitions."""

import secrets
from typing import Any, Dict

from app.agents.base import BaseAgent
from app.core.exceptions import ConflictError, ForbiddenError
from app.models.schemas import RecoveryStatus
from app.services.database import DatabaseService, utc_now_iso

_ALLOWED_TRANSITIONS = {
    RecoveryStatus.VERIFIED.value: {RecoveryStatus.ADMIN_APPROVED.value, RecoveryStatus.REJECTED.value},
    RecoveryStatus.ESCALATED_TO_ADMIN.value: {RecoveryStatus.ADMIN_APPROVED.value, RecoveryStatus.REJECTED.value},
    RecoveryStatus.ADMIN_APPROVED.value: {RecoveryStatus.HANDOVER_SCHEDULED.value, RecoveryStatus.RECOVERED.value},
    RecoveryStatus.HANDOVER_SCHEDULED.value: {RecoveryStatus.RECOVERED.value},
    RecoveryStatus.RECOVERED.value: {RecoveryStatus.ARCHIVED.value},
}


class RecoveryAgent(BaseAgent):
    agent_id = "agent_recovery"
    agent_name = "Recovery Agent"
    responsibility = "Coordinate handover, enforce admin-only recovery approvals, and archive completed cases."

    def __init__(self, db: DatabaseService) -> None:
        self._db = db

    async def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        record = payload["record"]
        target_status = payload["target_status"]
        actor_role = payload["actor_role"]
        actor_id = payload["actor_id"]

        if target_status in (
            RecoveryStatus.ADMIN_APPROVED.value,
            RecoveryStatus.RECOVERED.value,
            RecoveryStatus.REJECTED.value,
            RecoveryStatus.ARCHIVED.value,
        ) and actor_role != "admin":
            raise ForbiddenError("Only an administrator can approve, reject, or confirm final handover.")

        current = record["status"]
        allowed = _ALLOWED_TRANSITIONS.get(current, set())
        if target_status not in allowed:
            raise ConflictError(f"Invalid recovery state transition from '{current}' to '{target_status}'.")

        now = utc_now_iso()
        record["status"] = target_status
        record["updated_at"] = now
        if payload.get("handover_location"):
            record["handover_location"] = payload["handover_location"]
        if payload.get("notes"):
            record["admin_notes"] = payload["notes"]
        if actor_role == "admin":
            record["admin_id"] = actor_id
        if target_status == RecoveryStatus.ADMIN_APPROVED.value and not record.get("handover_code"):
            record["handover_code"] = secrets.token_hex(3).upper()
        if target_status == RecoveryStatus.RECOVERED.value:
            provided_code = (payload.get("handover_code") or "").strip().upper()
            expected_code = (record.get("handover_code") or "").strip().upper()
            if provided_code and expected_code and provided_code != expected_code:
                raise ConflictError("Invalid handover pickup code. Please verify with the claimant.")
            record["recovered_at"] = now

        self._db.save_recovery_record(record)
        self._db.update_report_status(record["lost_report_id"], target_status)
        self._db.update_report_status(record["found_report_id"], target_status)
        self._db.add_audit_log(
            actor_id,
            actor_role,
            f"recovery_{target_status.lower()}",
            "recovery_record",
            record["id"],
            {"investigation_id": record["investigation_id"], "handover_location": record["handover_location"]},
        )
        return {"recovery_id": record["id"], "new_status": target_status}
