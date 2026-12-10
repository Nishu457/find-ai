"""Investigation trigger, retrieval, visual comparison, and live SSE agent log streaming."""

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from app.agents.matching import to_report_public
from app.agents.orchestrator import InvestigationOrchestrator
from app.core.constants import RATE_LIMIT_INVESTIGATION_RUN
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.rate_limit import rate_limiter
from app.core.security import AuthUser, get_current_user
from app.dependencies import get_orchestrator
from app.models.schemas import AgentExecutionLog, InvestigationResponse
from app.services.database import DatabaseService, get_db

router = APIRouter(prefix="/api/investigations", tags=["investigations"])


def _user_can_access_investigation(
    inv: Dict[str, Any],
    lost_report: Optional[Dict[str, Any]],
    user: AuthUser,
) -> bool:
    """Allow access only to admins, the lost-item owner, or matched found-item reporters."""
    if user.get("role") == "admin":
        return True
    if lost_report and lost_report["reporter_id"] == user["sub"]:
        return True
    found_reporters = {c.get("found_report", {}).get("reporter_id") for c in inv.get("candidates", [])}
    return user["sub"] in found_reporters


@router.post("/run/{lost_report_id}", response_model=InvestigationResponse)
async def trigger_investigation(
    lost_report_id: str,
    current_user: AuthUser = Depends(get_current_user),
    orchestrator: InvestigationOrchestrator = Depends(get_orchestrator),
    db: DatabaseService = Depends(get_db),
) -> InvestigationResponse:
    """Execute a multi-agent investigation for the specified lost-item report."""
    rate_limiter.check(f"inv_run:{current_user['sub']}", *RATE_LIMIT_INVESTIGATION_RUN)
    lost = db.get_report(lost_report_id)
    if not lost:
        raise NotFoundError("Lost report not found.")
    if lost["reporter_id"] != current_user["sub"] and current_user.get("role") != "admin":
        raise ForbiddenError("You can only run investigations for your own lost reports.")
    return await orchestrator.run_investigation(lost_report_id, current_user)


@router.get("")
def list_investigations(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: AuthUser = Depends(get_current_user),
    db: DatabaseService = Depends(get_db),
) -> Dict[str, Any]:
    """List investigations authorized for the current user."""
    invs = db.list_investigations(limit=limit, offset=offset)
    results = []
    for inv in invs:
        lost = db.get_report(inv["lost_report_id"])
        if not lost or not _user_can_access_investigation(inv, lost, current_user):
            continue
        results.append(
            {
                "id": inv["id"],
                "lost_report_id": inv["lost_report_id"],
                "lost_report": to_report_public(lost).model_dump(),
                "status": inv["status"],
                "ai_mode": inv["ai_mode"],
                "ai_error": inv.get("ai_error"),
                "candidates": inv.get("candidates", []),
                "agent_logs": inv.get("agent_logs", []),
                "summary": inv["summary"],
                "created_at": inv["created_at"],
                "updated_at": inv["updated_at"],
            }
        )
    return {"items": results, "total": len(results)}


@router.get("/{investigation_id}", response_model=InvestigationResponse)
def get_investigation(
    investigation_id: str,
    current_user: AuthUser = Depends(get_current_user),
    db: DatabaseService = Depends(get_db),
) -> InvestigationResponse:
    """Return full investigation details, candidate matches, and agent execution logs."""
    inv = db.get_investigation(investigation_id)
    if not inv:
        raise NotFoundError("Investigation not found.")
    lost = db.get_report(inv["lost_report_id"])
    if not lost:
        raise NotFoundError("Associated lost report not found.")
    if not _user_can_access_investigation(inv, lost, current_user):
        raise ForbiddenError("You are not authorized to view this investigation.")

    return InvestigationResponse(
        id=inv["id"],
        lost_report_id=inv["lost_report_id"],
        lost_report=to_report_public(lost),
        status=inv["status"],
        ai_mode=inv["ai_mode"],
        ai_error=inv.get("ai_error"),
        candidates=inv.get("candidates", []),
        agent_logs=[AgentExecutionLog(**log_entry) for log_entry in inv.get("agent_logs", [])],
        summary=inv["summary"],
        created_at=inv["created_at"],
        updated_at=inv["updated_at"],
    )


@router.get("/{investigation_id}/stream")
async def stream_investigation_logs(
    investigation_id: str,
    current_user: AuthUser = Depends(get_current_user),
    orchestrator: InvestigationOrchestrator = Depends(get_orchestrator),
    db: DatabaseService = Depends(get_db),
) -> StreamingResponse:
    """Stream live multi-agent execution logs via SSE for authorized participants."""
    inv = db.get_investigation(investigation_id)
    if inv:
        lost = db.get_report(inv["lost_report_id"])
        if not _user_can_access_investigation(inv, lost, current_user):
            raise ForbiddenError("You are not authorized to stream this investigation.")
    return StreamingResponse(
        orchestrator.stream_events(investigation_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
