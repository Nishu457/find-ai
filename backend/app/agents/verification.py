"""Agent F — Verification Agent: orchestrates private ownership question generation & evaluation."""

from typing import Any, Dict

from app.agents.base import BaseAgent
from app.services.verification import VerificationService


class VerificationAgent(BaseAgent):
    agent_id = "agent_verification"
    agent_name = "Verification Agent"
    responsibility = "Generate secure ownership questions, evaluate claimant answers, and escalate uncertain cases."

    def __init__(self, verification_service: VerificationService) -> None:
        self._service = verification_service

    async def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        action = payload.get("action", "assess_readiness")
        if action == "start_session":
            session = await self._service.start_session(
                investigation_id=payload["investigation_id"],
                found_report_id=payload["found_report_id"],
                claimant=payload["claimant"],
            )
            return {"session_id": session.session_id, "question_count": len(session.questions)}

        # Default readiness check during investigation
        candidates = payload.get("candidates", [])
        verifiable = sum(1 for c in candidates if c.get("found_report", {}).get("has_private_evidence"))
        return {
            "verification_ready_candidates": verifiable,
            "total_candidates": len(candidates),
            "recommendation": (
                "Ownership verification can be initiated for strong candidates."
                if candidates
                else "No candidates met threshold for verification."
            ),
        }
