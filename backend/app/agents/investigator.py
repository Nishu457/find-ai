"""Agent A — Investigator Agent: normalizes lost-item reports and detects missing details."""

from typing import Any, Dict, List

from app.agents.base import BaseAgent
from app.core.security import guard_prompt_injection


class InvestigatorAgent(BaseAgent):
    agent_id = "agent_investigator"
    agent_name = "Investigator Agent"
    responsibility = "Understand lost-item reports, normalize descriptions, and identify missing details."

    async def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        report = payload["lost_report"]
        title = guard_prompt_injection(report.get("title", ""))
        description = guard_prompt_injection(report.get("description", ""))
        category = (report.get("category") or "unknown").strip().lower()

        missing_details: List[str] = []
        if not report.get("image_id"):
            missing_details.append("No reference image uploaded; visual confidence will rely on text.")
        if len(description.split()) < 6:
            missing_details.append("Short description; adding brand, colour, or unique marks improves matching.")
        if not report.get("campus_zone") and report.get("latitude") is None:
            missing_details.append("Exact campus zone or coordinates missing.")

        normalized_text = f"{title} {category} {description}".strip().lower()
        return {
            "normalized_text": normalized_text,
            "category": category,
            "missing_details": missing_details,
            "completeness_score": max(20, 100 - len(missing_details) * 25),
        }
