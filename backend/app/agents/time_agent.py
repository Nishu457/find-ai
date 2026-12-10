"""Agent E — Time Agent: compares timestamps and reporting windows."""

from typing import Any, Dict

from app.agents.base import BaseAgent
from app.services.matching_engine import compute_time_score


class TimeAgent(BaseAgent):
    agent_id = "agent_time"
    agent_name = "Time Agent"
    responsibility = "Compare timestamps, compute reporting windows, and flag chronological anomalies."

    async def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        lost_report = payload["lost_report"]
        found_report = payload["found_report"]
        score, explanation = compute_time_score(
            lost_report.get("occurred_at", ""),
            found_report.get("occurred_at", ""),
        )
        return {
            "found_report_id": found_report["id"],
            "time_score": score,
            "explanation": explanation,
        }
