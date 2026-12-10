"""Agent D — Location Agent: compares campus zones and Haversine proximity."""

from typing import Any, Dict

from app.agents.base import BaseAgent
from app.services.matching_engine import compute_location_score


class LocationAgent(BaseAgent):
    agent_id = "agent_location"
    agent_name = "Location Agent"
    responsibility = "Compare campus locations, calculate coordinate proximity, and evaluate campus zones."

    async def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        lost_report = payload["lost_report"]
        found_report = payload["found_report"]
        score, explanation = compute_location_score(lost_report, found_report)
        return {
            "found_report_id": found_report["id"],
            "location_score": score,
            "explanation": explanation,
        }
