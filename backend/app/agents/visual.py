"""Agent B — Visual Intelligence Agent: extracts & compares structured visual attributes."""

from typing import Any, Dict, Optional

from app.agents.base import BaseAgent
from app.models.schemas import VisualAttributes
from app.services.database import DatabaseService
from app.services.gemini_service import GeminiService


class VisualIntelligenceAgent(BaseAgent):
    agent_id = "agent_visual"
    agent_name = "Visual Intelligence Agent"
    responsibility = "Analyze uploaded images, extract visible characteristics, and compare visual attributes."

    def __init__(self, db: DatabaseService, gemini: GeminiService) -> None:
        self._db = db
        self._gemini = gemini

    async def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        report = payload["report"]
        existing: Optional[Dict[str, Any]] = report.get("visual_attributes")
        if existing:
            attrs = VisualAttributes(**existing)
            return {
                "attributes": attrs.model_dump(),
                "ai_error": None,
                "cached": True,
            }

        attrs, ai_error = await self._gemini.analyze_item_visuals(
            title=report.get("title", ""),
            category=report.get("category", "unknown"),
            description=report.get("description", ""),
            image_id=report.get("image_id"),
        )
        self._db.update_report_visual_attributes(report["id"], attrs.model_dump())
        return {
            "attributes": attrs.model_dump(),
            "ai_error": ai_error,
            "cached": False,
        }
