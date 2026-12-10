"""Secret ownership verification engine with deterministic scoring, expiry, attempt limits, and replay protection."""

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from app.core.constants import (
    VERIFICATION_ESCALATE_RATIO,
    VERIFICATION_MAX_ATTEMPTS,
    VERIFICATION_PASS_RATIO,
    VERIFICATION_SESSION_TTL_MINUTES,
    VERIFICATION_TOKEN_MATCH_MIN_RATIO,
)
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.security import AuthUser, sanitize_text
from app.models.schemas import (
    RecoveryStatus,
    VerificationQuestion,
    VerificationResultResponse,
    VerificationSessionPublic,
)
from app.services.database import DatabaseService, new_id
from app.services.gemini_service import GeminiService


def _normalize_answer(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", (text or "").lower())
    return " ".join(cleaned.split())


def _answer_matches(expected: str, submitted: str) -> bool:
    exp_norm = _normalize_answer(expected)
    sub_norm = _normalize_answer(submitted)
    if not exp_norm or not sub_norm:
        return False
    if exp_norm == sub_norm or exp_norm in sub_norm:
        return True
    exp_tokens = {t for t in exp_norm.split() if len(t) > 1}
    sub_tokens = {t for t in sub_norm.split() if len(t) > 1}
    if not exp_tokens:
        return False
    return (len(exp_tokens & sub_tokens) / len(exp_tokens)) >= VERIFICATION_TOKEN_MATCH_MIN_RATIO


class VerificationService:
    """Manages secure ownership verification sessions without exposing private answers."""

    def __init__(self, db: DatabaseService, gemini: GeminiService) -> None:
        self._db = db
        self._gemini = gemini

    async def start_session(
        self,
        investigation_id: str,
        found_report_id: str,
        claimant: AuthUser,
    ) -> VerificationSessionPublic:
        """Create a time-bounded verification challenge using private found-item clues."""
        inv = self._db.get_investigation(investigation_id)
        if not inv:
            raise NotFoundError("Investigation not found.")

        lost_report = self._db.get_report(inv["lost_report_id"])
        if not lost_report:
            raise NotFoundError("Lost report not found.")
        if lost_report["reporter_id"] != claimant["sub"] and claimant.get("role") != "admin":
            raise ForbiddenError("Only the lost-item reporter can initiate ownership verification.")

        found_report = self._db.get_report(found_report_id)
        if not found_report:
            raise NotFoundError("Found report not found.")

        questions, expected = await self._build_questions(found_report.get("private_evidence") or [])
        now = datetime.now(timezone.utc)
        session_id = new_id("ver")
        session = {
            "id": session_id,
            "investigation_id": investigation_id,
            "found_report_id": found_report_id,
            "claimant_id": claimant["sub"],
            "questions": questions,
            "expected_answers": expected,
            "attempts_used": 0,
            "max_attempts": VERIFICATION_MAX_ATTEMPTS,
            "status": "pending",
            "expires_at": (now + timedelta(minutes=VERIFICATION_SESSION_TTL_MINUTES)).isoformat(),
            "created_at": now.isoformat(),
        }
        self._db.save_verification_session(session)
        self._db.update_report_status(inv["lost_report_id"], RecoveryStatus.VERIFICATION_PENDING.value)
        self._db.add_audit_log(
            claimant["sub"],
            claimant.get("role", "student"),
            "verification_started",
            "verification_session",
            session_id,
            {"investigation_id": investigation_id, "found_report_id": found_report_id},
        )
        return self._to_public(session)

    async def _build_questions(
        self, private_items: List[Dict[str, str]]
    ) -> tuple[List[Dict[str, str]], Dict[str, str]]:
        """Generate claimant questions without leaking expected answers."""
        if not private_items:
            return (
                [{
                    "question_id": "q_1",
                    "question_text": "Describe any unique non-public detail, serial number, or contents inside this item.",
                }],
                {"q_1": ""},
            )

        questions: List[Dict[str, str]] = []
        expected: Dict[str, str] = {}
        for idx, item in enumerate(private_items[:4]):
            qid = f"q_{idx + 1}"
            qtext = await self._gemini.formulate_verification_question(item["prompt_hint"])
            questions.append({"question_id": qid, "question_text": qtext})
            expected[qid] = item["expected_answer"]
        return questions, expected

    def get_session_public(self, session_id: str, requester: AuthUser) -> VerificationSessionPublic:
        """Return public session questions (never expected answers) for the claimant or admin."""
        session = self._db.get_verification_session(session_id)
        if not session:
            raise NotFoundError("Verification session not found.")
        if session["claimant_id"] != requester["sub"] and requester.get("role") != "admin":
            raise ForbiddenError("You are not authorized to view this verification session.")
        return self._to_public(session)

    def _validate_open_session(self, session: Dict[str, Any], claimant: AuthUser) -> None:
        """Enforce ownership, replay prevention, TTL expiration, and attempt limits."""
        if session["claimant_id"] != claimant["sub"]:
            raise ForbiddenError("Only the session owner may submit answers.")
        if session["status"] in ("verified", "failed", "expired"):
            raise ConflictError(f"Verification session is already {session['status']} and cannot be reused.")
        if datetime.now(timezone.utc) > datetime.fromisoformat(session["expires_at"]):
            session["status"] = "expired"
            self._db.save_verification_session(session)
            raise ConflictError("Verification session has expired. Please start a new session.")
        if session["attempts_used"] >= session["max_attempts"]:
            session["status"] = "failed"
            self._db.save_verification_session(session)
            raise ConflictError("Maximum verification attempts reached.")

    def _evaluate_submission(
        self,
        session: Dict[str, Any],
        submitted_map: Dict[str, str],
        claimant: AuthUser,
    ) -> VerificationResultResponse:
        """Deterministically evaluate submitted answers and update session/report states."""
        expected: Dict[str, str] = session["expected_answers"]
        has_ground_truth = any(bool(v.strip()) for v in expected.values())
        session["attempts_used"] += 1
        attempts_remaining = max(0, session["max_attempts"] - session["attempts_used"])

        if not has_ground_truth:
            session["status"] = "escalated"
            self._db.save_verification_session(session)
            self._sync_lost_report_status(session["investigation_id"], RecoveryStatus.ESCALATED_TO_ADMIN.value)
            self._db.add_audit_log(
                claimant["sub"],
                claimant.get("role", "student"),
                "verification_escalated_no_clues",
                "verification_session",
                session["id"],
                {"submitted_answers": submitted_map},
            )
            return VerificationResultResponse(
                session_id=session["id"],
                status="escalated",
                matched_count=0,
                total_questions=len(expected),
                attempts_remaining=attempts_remaining,
                message="No automated private clues were provided by the finder. Escalated to Campus Admin for manual review.",
            )

        matched = sum(1 for qid, exp_val in expected.items() if _answer_matches(exp_val, submitted_map.get(qid, "")))
        total = len(expected)
        ratio = matched / max(1, total)

        # Deterministic thresholds prevent LLMs from independently approving ownership claims.
        if ratio >= VERIFICATION_PASS_RATIO:
            session["status"] = "verified"
            msg = "Ownership details verified! Proceeding to administrator handover approval."
            report_status = RecoveryStatus.VERIFIED.value
        elif ratio >= VERIFICATION_ESCALATE_RATIO or attempts_remaining == 0:
            session["status"] = "escalated" if ratio >= VERIFICATION_ESCALATE_RATIO else "failed"
            msg = (
                "Partial match detected. Case escalated to an administrator for final review."
                if session["status"] == "escalated"
                else "Verification failed after maximum attempts. Escalate or contact Campus Security."
            )
            report_status = (
                RecoveryStatus.ESCALATED_TO_ADMIN.value
                if session["status"] == "escalated"
                else RecoveryStatus.VERIFICATION_PENDING.value
            )
        else:
            session["status"] = "pending"
            msg = f"Only {matched}/{total} answers matched. Please try again ({attempts_remaining} attempts left)."
            report_status = RecoveryStatus.VERIFICATION_PENDING.value

        self._db.save_verification_session(session)
        self._sync_lost_report_status(session["investigation_id"], report_status)
        self._db.add_audit_log(
            claimant["sub"],
            claimant.get("role", "student"),
            f"verification_{session['status']}",
            "verification_session",
            session["id"],
            {"matched": matched, "total": total, "attempt": session["attempts_used"]},
        )
        return VerificationResultResponse(
            session_id=session["id"],
            status=session["status"],
            matched_count=matched,
            total_questions=total,
            attempts_remaining=attempts_remaining,
            message=msg,
        )

    def _sync_lost_report_status(self, investigation_id: str, new_status: str) -> None:
        inv = self._db.get_investigation(investigation_id)
        if inv:
            self._db.update_report_status(inv["lost_report_id"], new_status)

    def submit_answers(
        self,
        session_id: str,
        answers: List[Dict[str, str]],
        claimant: AuthUser,
    ) -> VerificationResultResponse:
        """Validate verification session state and deterministically score claimant answers."""
        session = self._db.get_verification_session(session_id)
        if not session:
            raise NotFoundError("Verification session not found.")
        self._validate_open_session(session, claimant)
        submitted_map = {a["question_id"]: sanitize_text(a["answer"], 300) for a in answers}
        return self._evaluate_submission(session, submitted_map, claimant)

    @staticmethod
    def _to_public(session: Dict[str, Any]) -> VerificationSessionPublic:
        return VerificationSessionPublic(
            session_id=session["id"],
            investigation_id=session["investigation_id"],
            found_report_id=session["found_report_id"],
            claimant_id=session["claimant_id"],
            questions=[VerificationQuestion(**q) for q in session["questions"]],
            attempts_used=session["attempts_used"],
            max_attempts=session["max_attempts"],
            status=session["status"],
            expires_at=session["expires_at"],
            created_at=session["created_at"],
        )
