"""Secret ownership verification API routes."""

from fastapi import APIRouter, Depends

from app.core.rate_limit import rate_limiter
from app.core.security import get_current_user
from app.dependencies import get_verification_service
from app.models.schemas import (
    VerificationResultResponse,
    VerificationSessionPublic,
    VerificationStartRequest,
    VerificationSubmitRequest,
)
from app.services.verification import VerificationService

router = APIRouter(prefix="/api/verification", tags=["verification"])


@router.post("/start", response_model=VerificationSessionPublic, status_code=201)
async def start_verification(
    payload: VerificationStartRequest,
    current_user: dict = Depends(get_current_user),
    service: VerificationService = Depends(get_verification_service),
) -> VerificationSessionPublic:
    rate_limiter.check(f"ver_start:{current_user['sub']}", max_requests=15, window_seconds=60)
    return await service.start_session(
        investigation_id=payload.investigation_id,
        found_report_id=payload.found_report_id,
        claimant=current_user,
    )


@router.get("/{session_id}", response_model=VerificationSessionPublic)
def get_verification_session(
    session_id: str,
    current_user: dict = Depends(get_current_user),
    service: VerificationService = Depends(get_verification_service),
) -> VerificationSessionPublic:
    return service.get_session_public(session_id, current_user)


@router.post("/{session_id}/submit", response_model=VerificationResultResponse)
def submit_verification_answers(
    session_id: str,
    payload: VerificationSubmitRequest,
    current_user: dict = Depends(get_current_user),
    service: VerificationService = Depends(get_verification_service),
) -> VerificationResultResponse:
    rate_limiter.check(f"ver_submit:{current_user['sub']}", max_requests=10, window_seconds=60)
    return service.submit_answers(
        session_id=session_id,
        answers=[a.model_dump() for a in payload.answers],
        claimant=current_user,
    )
