"""Investigation trigger, retrieval, visual comparison, and live SSE agent log streaming."""

from typing import Any, Dict

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from app.agents.matching import to_report_public
from app.agents.orchestrator import InvestigationOrchestrator
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.rate_limit import rate_limiter
from app.core.security import get_current_user
from app.dependencies import get_orchestrator
from app.models.schemas import AgentExecutionLog, InvestigationResponse
from app.services.database import DatabaseService, get_db

router = APIRouter(prefix="/api/investigations", tags=["investigations"])


@router.post("/run/{lost_report_id}", response_model=InvestigationResponse)
async def trigger_investigation(
    lost_report_id: str,
    current_user: dict = Depends(get_current_user),
    orchestrator: InvestigationOrchestrator = Depends(get_orchestrator),
    db: DatabaseService = Depends(get_db),
) -> InvestigationResponse:
    rate_limiter.check(f"inv_run:{current_user['sub']}", max_requests=15, window_seconds=60)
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
    current_user: dict = Depends(get_current_user),
    db: DatabaseService = Depends(get_db),
) -> Dict[str, Any]:
    """List investigations authorized for the current user."""
    invs = db.list_investigations(limit=limit, offset=offset)
    results = []
    for inv in invs:
        lost = db.get_report(inv["lost_report_id"])
        if not lost:
            continue
        if current_user.get("role") != "admin" and lost["reporter_id"] != current_user["sub"]:
            # Also allow found-item reporter if their item is a candidate
            found_ids = {c.get("found_report", {}).get("reporter_id") for c in inv.get("candidates", [])}
            if current_user["sub"] not in found_ids:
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
    current_user: dict = Depends(get_current_user),
    db: DatabaseService = Depends(get_db),
) -> InvestigationResponse:
    inv = db.get_investigation(investigation_id)
    if not inv:
        raise NotFoundError("Investigation not found.")
    lost = db.get_report(inv["lost_report_id"])
    if not lost:
        raise NotFoundError("Associated lost report not found.")

    found_reporters = {c.get("found_report", {}).get("reporter_id") for c in inv.get("candidates", [])}
    if (
        current_user.get("role") != "admin"
        and lost["reporter_id"] != current_user["sub"]
        and current_user["sub"] not in found_reporters
    ):
        raise ForbiddenError("You are not authorized to view this investigation.")

    return InvestigationResponse(
        id=inv["id"],
        lost_report_id=inv["lost_report_id"],
        lost_report=to_report_public(lost),
        status=inv["status"],
        ai_mode=inv["ai_mode"],
        ai_error=inv.get("ai_error"),
        candidates=inv.get("candidates", []),
        agent_logs=[AgentExecutionLog(**l) for l in inv.get("agent_logs", [])],
        summary=inv["summary"],
        created_at=inv["created_at"],
        updated_at=inv["updated_at"],
    )


@router.get("/{investigation_id}/stream")
async def stream_investigation_logs(
    investigation_id: str,
    current_user: dict = Depends(get_current_user),
    orchestrator: InvestigationOrchestrator = Depends(get_orchestrator),
    db: DatabaseService = Depends(get_db),
) -> StreamingResponse:
    """Stream live multi-agent execution logs via SSE for authorized participants."""
    inv = db.get_investigation(investigation_id)
    if inv:
        lost = db.get_report(inv["lost_report_id"])
        found_reporters = {c.get("found_report", {}).get("reporter_id") for c in inv.get("candidates", [])}
        if (
            current_user.get("role") != "admin"
            and (lost is None or lost["reporter_id"] != current_user["sub"])
            and current_user["sub"] not in found_reporters
        ):
            raise ForbiddenError("You are not authorized to stream this investigation.")
    return StreamingResponse(
        orchestrator.stream_events(investigation_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
