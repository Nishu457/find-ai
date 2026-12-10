"""Lost & Found report CRUD, image upload/serving, autonomous reverse-matching, and search pagination."""

import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Query, Request, Response, UploadFile

from app.agents.matching import to_report_public
from app.core.constants import (
    RATE_LIMIT_REPORT_CREATE,
    RATE_LIMIT_UPLOAD,
    REVERSE_MATCH_MAX_LOST_ITEMS,
)
from app.core.exceptions import NotFoundError, ValidationAppError
from app.core.rate_limit import rate_limiter
from app.core.security import AuthUser, get_current_user, sanitize_text
from app.dependencies import get_gemini_service, get_orchestrator
from app.models.schemas import RecoveryStatus, ReportCreateRequest, ReportPublic
from app.services.database import DatabaseService, get_db, new_id, utc_now_iso
from app.services.gemini_service import GeminiService
from app.services.storage import StorageService, get_storage

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/reports", tags=["reports"])


async def _reverse_match_found_report(found_report: Dict[str, Any]) -> None:
    """Autonomously investigate open lost reports in the same category when a new found item arrives."""
    db = get_db()
    orchestrator = get_orchestrator()
    lost_items, _ = db.list_reports(report_type="lost", limit=50, offset=0)
    open_statuses = {
        RecoveryStatus.REPORTED.value,
        RecoveryStatus.INVESTIGATING.value,
        RecoveryStatus.CANDIDATE_FOUND.value,
    }
    targets = [
        item
        for item in lost_items
        if item.get("status") in open_statuses and item.get("category") == found_report.get("category")
    ][:REVERSE_MATCH_MAX_LOST_ITEMS]
    for lost in targets:
        try:
            await orchestrator.run_investigation(
                lost["id"],
                {"sub": found_report["reporter_id"], "role": "system"},
            )
        except Exception as exc:
            logger.warning("Autonomous reverse-match failed for lost=%s: %s", lost["id"], exc)


@router.post("/upload-image")
async def upload_image(
    request: Request,
    file: UploadFile = File(...),
    current_user: AuthUser = Depends(get_current_user),
    storage: StorageService = Depends(get_storage),
    gemini: GeminiService = Depends(get_gemini_service),
) -> Dict[str, Any]:
    """Validate, compress, store, and extract preview visual attributes for an uploaded image."""
    rate_limiter.check(f"upload:{current_user['sub']}", *RATE_LIMIT_UPLOAD)
    raw = await file.read()
    saved = storage.save_image(raw, file.content_type)
    attrs, ai_err = await gemini.analyze_item_visuals(
        title="Uploaded Item",
        category="unknown",
        description="",
        image_id=str(saved["image_id"]),
    )
    return {
        "image_id": saved["image_id"],
        "image_url": saved["image_url"],
        "meta": saved["meta"],
        "preview_attributes": attrs.model_dump(),
        "ai_note": ai_err,
    }


@router.get("/images/{image_id}")
def get_image(image_id: str, storage: StorageService = Depends(get_storage)) -> Response:
    data = storage.get_image_bytes(image_id)
    if not data:
        raise NotFoundError("Image not found.")
    return Response(content=data, media_type="image/jpeg")


@router.post("", response_model=ReportPublic, status_code=201)
async def create_report(
    payload: ReportCreateRequest,
    background_tasks: BackgroundTasks,
    request: Request,
    current_user: AuthUser = Depends(get_current_user),
    db: DatabaseService = Depends(get_db),
    gemini: GeminiService = Depends(get_gemini_service),
) -> ReportPublic:
    """Create a lost or found item report and trigger autonomous reverse-matching for found items."""
    rate_limiter.check(f"report_create:{current_user['sub']}", *RATE_LIMIT_REPORT_CREATE)

    if payload.report_type.value == "lost" and payload.private_evidence:
        raise ValidationAppError("Private ownership clues are only attached to found-item reports.")

    report_id = new_id("rep")
    now = utc_now_iso()
    image_url = f"/api/reports/images/{payload.image_id}" if payload.image_id else None

    attrs, _ = await gemini.analyze_item_visuals(
        title=payload.title,
        category=payload.category,
        description=payload.description,
        image_id=payload.image_id,
    )

    private_evidence = [
        {
            "prompt_hint": sanitize_text(item.prompt_hint, 120),
            "expected_answer": sanitize_text(item.expected_answer, 200),
        }
        for item in payload.private_evidence
    ]

    report = {
        "id": report_id,
        "report_type": payload.report_type.value,
        "reporter_id": current_user["sub"],
        "reporter_name": current_user.get("name", "Student"),
        "title": sanitize_text(payload.title, 120),
        "category": sanitize_text(payload.category, 50).lower(),
        "description": sanitize_text(payload.description, 2000),
        "location_name": sanitize_text(payload.location_name, 120),
        "campus_zone": sanitize_text(payload.campus_zone or "", 80) or None,
        "latitude": payload.latitude,
        "longitude": payload.longitude,
        "occurred_at": payload.occurred_at,
        "image_id": payload.image_id,
        "image_url": image_url,
        "visual_attributes": attrs.model_dump(),
        "private_evidence": private_evidence,
        "status": RecoveryStatus.REPORTED.value,
        "created_at": now,
    }
    db.create_report(report)
    db.add_audit_log(
        current_user["sub"],
        current_user.get("role", "student"),
        "report_created",
        "report",
        report_id,
        {"report_type": report["report_type"], "category": report["category"]},
    )
    if report["report_type"] == "found":
        background_tasks.add_task(_reverse_match_found_report, report)
    return to_report_public(report)


@router.get("")
def list_reports(
    report_type: Optional[str] = Query(default=None),
    mine: bool = Query(default=False),
    status: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None, max_length=100),
    category: Optional[str] = Query(default=None, max_length=50),
    campus_zone: Optional[str] = Query(default=None, max_length=80),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: dict = Depends(get_current_user),
    db: DatabaseService = Depends(get_db),
) -> Dict[str, Any]:
    """List paginated public-safe reports with optional keyword, category, and campus zone filters."""
    reporter_id = current_user["sub"] if mine else None
    has_filters = any([q, category, campus_zone])
    fetch_limit = 100 if has_filters else limit
    fetch_offset = 0 if has_filters else offset

    items, total = db.list_reports(
        report_type=report_type,
        reporter_id=reporter_id,
        status=status,
        limit=fetch_limit,
        offset=fetch_offset,
    )
    if has_filters:
        q_low = (q or "").strip().lower()
        cat_low = (category or "").strip().lower()
        zone_low = (campus_zone or "").strip().lower()
        filtered = [
            item
            for item in items
            if (not cat_low or item.get("category", "").lower() == cat_low)
            and (not zone_low or zone_low in (item.get("campus_zone") or "").lower())
            and (
                not q_low
                or q_low in item.get("title", "").lower()
                or q_low in item.get("description", "").lower()
                or q_low in item.get("location_name", "").lower()
            )
        ]
        total = len(filtered)
        items = filtered[offset : offset + limit]

    return {
        "items": [to_report_public(item).model_dump() for item in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/{report_id}", response_model=ReportPublic)
def get_report(
    report_id: str,
    current_user: dict = Depends(get_current_user),
    db: DatabaseService = Depends(get_db),
) -> ReportPublic:
    report = db.get_report(report_id)
    if not report:
        raise NotFoundError("Report not found.")
    return to_report_public(report)
