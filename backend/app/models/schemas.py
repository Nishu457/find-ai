"""Pydantic v2 schemas for API requests, responses, agents, and recovery states."""

from enum import Enum
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class UserRole(str, Enum):
    STUDENT = "student"
    ADMIN = "admin"


class ReportType(str, Enum):
    LOST = "lost"
    FOUND = "found"


class RecoveryStatus(str, Enum):
    REPORTED = "REPORTED"
    INVESTIGATING = "INVESTIGATING"
    CANDIDATE_FOUND = "CANDIDATE_FOUND"
    VERIFICATION_PENDING = "VERIFICATION_PENDING"
    VERIFIED = "VERIFIED"
    ESCALATED_TO_ADMIN = "ESCALATED_TO_ADMIN"
    ADMIN_APPROVED = "ADMIN_APPROVED"
    HANDOVER_SCHEDULED = "HANDOVER_SCHEDULED"
    RECOVERED = "RECOVERED"
    ARCHIVED = "ARCHIVED"
    REJECTED = "REJECTED"


# --- Auth ---
class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=5, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    campus_id: Optional[str] = Field(default=None, max_length=40)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("Invalid email address")
        return v


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=120)
    password: str = Field(min_length=1, max_length=128)


class GoogleAuthRequest(BaseModel):
    credential: str = Field(min_length=20, max_length=4096)


class UserPublic(BaseModel):
    id: str
    name: str
    email: str
    role: UserRole
    campus_id: Optional[str] = None
    created_at: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic


# --- Visual Attributes & Comparison ---
class VisualAttributes(BaseModel):
    category: str = "unknown"
    primary_color: str = "unknown"
    secondary_color: str = "unknown"
    brand: str = "unknown"
    visible_features: List[str] = Field(default_factory=list)
    distinctive_marks: List[str] = Field(default_factory=list)
    uncertain_attributes: List[str] = Field(default_factory=list)
    image_quality: Literal["good", "fair", "poor", "none"] = "none"
    quality_note: Optional[str] = None
    analysis_source: Literal["gemini", "deterministic_fallback", "none"] = "none"
    image_hash: Optional[str] = None


class VisualComparisonResult(BaseModel):
    visual_score: float = Field(ge=0.0, le=100.0)
    matching_attributes: List[str] = Field(default_factory=list)
    conflicting_attributes: List[str] = Field(default_factory=list)
    uncertain_attributes: List[str] = Field(default_factory=list)
    summary: str = ""
    comparison_source: Literal["gemini", "deterministic_fallback", "no_images"] = "no_images"
    needs_better_image: bool = False


# --- Reports ---
class PrivateEvidenceItem(BaseModel):
    prompt_hint: str = Field(min_length=3, max_length=120, description="e.g. 'Sticker on laptop back'")
    expected_answer: str = Field(min_length=1, max_length=200)


class ReportCreateRequest(BaseModel):
    report_type: ReportType
    title: str = Field(min_length=3, max_length=120)
    category: str = Field(min_length=2, max_length=50)
    description: str = Field(min_length=5, max_length=2000)
    location_name: str = Field(min_length=2, max_length=120)
    campus_zone: Optional[str] = Field(default=None, max_length=80)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    occurred_at: str = Field(min_length=10, max_length=40)
    image_id: Optional[str] = None
    private_evidence: List[PrivateEvidenceItem] = Field(default_factory=list)


class ReportPublic(BaseModel):
    """Public/student-safe report projection. NEVER includes private_evidence answers."""

    id: str
    report_type: ReportType
    reporter_id: str
    reporter_name: str
    title: str
    category: str
    description: str
    location_name: str
    campus_zone: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    occurred_at: str
    image_id: Optional[str] = None
    image_url: Optional[str] = None
    visual_attributes: Optional[VisualAttributes] = None
    status: RecoveryStatus
    has_private_evidence: bool = False
    created_at: str


# --- Matching & Investigation ---
class ScoreBreakdown(BaseModel):
    visual_score: float = Field(ge=0.0, le=100.0)
    description_score: float = Field(ge=0.0, le=100.0)
    category_score: float = Field(ge=0.0, le=100.0)
    location_score: float = Field(ge=0.0, le=100.0)
    time_score: float = Field(ge=0.0, le=100.0)
    final_score: float = Field(ge=0.0, le=100.0)
    classification: str
    explanations: Dict[str, str] = Field(default_factory=dict)


class CandidateMatch(BaseModel):
    found_report_id: str
    found_report: ReportPublic
    score_breakdown: ScoreBreakdown
    visual_comparison: VisualComparisonResult
    matching_evidence: List[str] = Field(default_factory=list)
    conflicting_evidence: List[str] = Field(default_factory=list)
    uncertain_evidence: List[str] = Field(default_factory=list)
    requires_additional_info: bool = False


class AgentExecutionLog(BaseModel):
    agent_id: str
    agent_name: str
    responsibility: str
    status: Literal["started", "completed", "failed", "skipped"]
    timestamp: str
    duration_ms: int = 0
    input_summary: Dict[str, Any] = Field(default_factory=dict)
    output_summary: Dict[str, Any] = Field(default_factory=dict)
    error_message: Optional[str] = None


class InvestigationResponse(BaseModel):
    id: str
    lost_report_id: str
    lost_report: ReportPublic
    status: str
    ai_mode: Literal["gemini", "deterministic_fallback"]
    ai_error: Optional[str] = None
    candidates: List[CandidateMatch] = Field(default_factory=list)
    agent_logs: List[AgentExecutionLog] = Field(default_factory=list)
    summary: str = ""
    created_at: str
    updated_at: str


# --- Verification ---
class VerificationStartRequest(BaseModel):
    investigation_id: str
    found_report_id: str


class VerificationQuestion(BaseModel):
    question_id: str
    question_text: str


class VerificationSessionPublic(BaseModel):
    session_id: str
    investigation_id: str
    found_report_id: str
    claimant_id: str
    questions: List[VerificationQuestion]
    attempts_used: int
    max_attempts: int
    status: Literal["pending", "verified", "failed", "escalated", "expired"]
    expires_at: str
    created_at: str


class VerificationAnswerItem(BaseModel):
    question_id: str
    answer: str = Field(min_length=1, max_length=300)


class VerificationSubmitRequest(BaseModel):
    answers: List[VerificationAnswerItem] = Field(min_length=1)


class VerificationResultResponse(BaseModel):
    session_id: str
    status: Literal["pending", "verified", "failed", "escalated", "expired"]
    matched_count: int
    total_questions: int
    attempts_remaining: int
    message: str


# --- Recovery & Admin ---
class RecoveryActionRequest(BaseModel):
    investigation_id: str
    found_report_id: str
    handover_location: Optional[str] = Field(default="Central Campus Security Desk", max_length=120)
    notes: Optional[str] = Field(default=None, max_length=500)


class AdminDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    handover_location: str = Field(default="Central Campus Security Desk", max_length=120)
    notes: Optional[str] = Field(default=None, max_length=500)


class ConfirmHandoverRequest(BaseModel):
    handover_code: Optional[str] = Field(default=None, max_length=16)


class RecoveryRecordPublic(BaseModel):
    id: str
    investigation_id: str
    lost_report_id: str
    found_report_id: str
    claimant_id: str
    status: RecoveryStatus
    handover_location: str
    handover_code: Optional[str] = None
    admin_id: Optional[str] = None
    admin_notes: Optional[str] = None
    verification_status: str
    created_at: str
    updated_at: str
    recovered_at: Optional[str] = None


class CampusLocationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    zone: str = Field(min_length=2, max_length=60)
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    handover_desk: bool = False
