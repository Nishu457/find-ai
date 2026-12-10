"""Agent C — Matching Agent: searches found candidates, computes hybrid scores, and ranks matches."""

from typing import Any, Dict, List

from app.agents.base import BaseAgent
from app.models.schemas import ReportPublic, VisualAttributes
from app.services.database import DatabaseService
from app.services.gemini_service import GeminiService
from app.services.matching_engine import compute_category_score, compute_description_score


def to_report_public(report: Dict[str, Any]) -> ReportPublic:
    """Project a stored report to public/student-safe schema (never exposes private_evidence)."""
    va = report.get("visual_attributes")
    return ReportPublic(
        id=report["id"],
        report_type=report["report_type"],
        reporter_id=report["reporter_id"],
        reporter_name=report["reporter_name"],
        title=report["title"],
        category=report["category"],
        description=report["description"],
        location_name=report["location_name"],
        campus_zone=report.get("campus_zone"),
        latitude=report.get("latitude"),
        longitude=report.get("longitude"),
        occurred_at=report["occurred_at"],
        image_id=report.get("image_id"),
        image_url=report.get("image_url"),
        visual_attributes=VisualAttributes(**va) if va else None,
        status=report["status"],
        has_private_evidence=bool(report.get("private_evidence")),
        created_at=report["created_at"],
    )


class MatchingAgent(BaseAgent):
    agent_id = "agent_matching"
    agent_name = "Matching Agent"
    responsibility = "Search potential found-item candidates, evaluate visual & semantic similarity, and prepare rankings."

    def __init__(self, db: DatabaseService, gemini: GeminiService) -> None:
        self._db = db
        self._gemini = gemini

    async def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        lost_report = payload["lost_report"]
        lost_attrs = VisualAttributes(**payload["lost_visual_attributes"])
        found_reports, _ = self._db.list_reports(report_type="found", limit=100, offset=0)

        # Exclude already recovered/archived found items
        active_found = [
            f for f in found_reports if f.get("status") not in ("RECOVERED", "ARCHIVED", "REJECTED")
        ]

        candidates: List[Dict[str, Any]] = []
        lost_text = f"{lost_report.get('title', '')} {lost_report.get('description', '')}"

        for found in active_found:
            f_attrs_raw = found.get("visual_attributes")
            if not f_attrs_raw:
                f_attrs, _ = await self._gemini.analyze_item_visuals(
                    title=found.get("title", ""),
                    category=found.get("category", "unknown"),
                    description=found.get("description", ""),
                    image_id=found.get("image_id"),
                )
                self._db.update_report_visual_attributes(found["id"], f_attrs.model_dump())
            else:
                f_attrs = VisualAttributes(**f_attrs_raw)

            vis_cmp = await self._gemini.compare_visuals(
                lost_attrs,
                f_attrs,
                lost_image_id=lost_report.get("image_id"),
                found_image_id=found.get("image_id"),
            )
            found_text = f"{found.get('title', '')} {found.get('description', '')}"
            desc_score, desc_exp = compute_description_score(lost_text, found_text)
            cat_score, cat_exp = compute_category_score(
                lost_report.get("category", ""),
                found.get("category", ""),
            )

            candidates.append(
                {
                    "found_report": found,
                    "visual_comparison": vis_cmp.model_dump(),
                    "visual_score": vis_cmp.visual_score,
                    "description_score": desc_score,
                    "description_explanation": desc_exp,
                    "category_score": cat_score,
                    "category_explanation": cat_exp,
                }
            )

        return {"candidates": candidates, "scanned_count": len(active_found)}
