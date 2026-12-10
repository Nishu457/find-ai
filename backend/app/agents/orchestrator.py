"""Central Multi-Agent Orchestrator with concurrent execution, real-time SSE event bus, and audit logging."""

import asyncio
from collections import defaultdict
from typing import Any, AsyncIterator, Dict, List, Optional

from app.agents.investigator import InvestigatorAgent
from app.agents.location import LocationAgent
from app.agents.matching import MatchingAgent, to_report_public
from app.agents.notification import NotificationAgent
from app.agents.recovery import RecoveryAgent
from app.agents.time_agent import TimeAgent
from app.agents.verification import VerificationAgent
from app.agents.visual import VisualIntelligenceAgent
from app.core.exceptions import NotFoundError
from app.models.schemas import (
    AgentExecutionLog,
    CandidateMatch,
    InvestigationResponse,
    RecoveryStatus,
)
from app.services.database import DatabaseService, new_id, utc_now_iso
from app.services.gemini_service import GeminiService
from app.services.matching_engine import compute_hybrid_score
from app.services.storage import StorageService
from app.services.verification import VerificationService


class InvestigationOrchestrator:
    """Coordinates Agents A-H, executes independent tasks concurrently, and streams real logs via SSE."""

    def __init__(
        self,
        db: DatabaseService,
        storage: StorageService,
        gemini: GeminiService,
        verification_service: VerificationService,
    ) -> None:
        self._db = db
        self._storage = storage
        self._gemini = gemini
        self._investigator = InvestigatorAgent()
        self._visual = VisualIntelligenceAgent(db, gemini)
        self._matching = MatchingAgent(db, gemini)
        self._location = LocationAgent()
        self._time = TimeAgent()
        self._verification = VerificationAgent(verification_service)
        self._notification = NotificationAgent(db)
        self._recovery = RecoveryAgent(db)
        self._subscribers: Dict[str, List[asyncio.Queue]] = defaultdict(list)

    def subscribe(self, investigation_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._subscribers[investigation_id].append(q)
        return q

    def unsubscribe(self, investigation_id: str, q: asyncio.Queue) -> None:
        if q in self._subscribers.get(investigation_id, []):
            self._subscribers[investigation_id].remove(q)

    async def stream_events(self, investigation_id: str) -> AsyncIterator[str]:
        q = self.subscribe(investigation_id)
        try:
            inv = self._db.get_investigation(investigation_id)
            if inv:
                for log in inv.get("agent_logs", []):
                    yield f"data: {AgentExecutionLog(**log).model_dump_json()}\n\n"
            while True:
                try:
                    event = await asyncio.wait_for(q.get(), timeout=15.0)
                    yield f"data: {event}\n\n"
                    if '"status":"completed"' in event and '"agent_id":"orchestrator"' in event:
                        break
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            self.unsubscribe(investigation_id, q)

    async def _emit_log(self, investigation_id: str, logs: List[Dict[str, Any]], log: AgentExecutionLog) -> None:
        logs.append(log.model_dump())
        payload = log.model_dump_json()
        for q in list(self._subscribers.get(investigation_id, [])):
            await q.put(payload)

    async def run_investigation(self, lost_report_id: str, actor: Dict[str, Any]) -> InvestigationResponse:
        lost_report = self._db.get_report(lost_report_id)
        if not lost_report:
            raise NotFoundError("Lost report not found.")

        inv_id = new_id("inv")
        now = utc_now_iso()
        logs: List[Dict[str, Any]] = []
        self._db.update_report_status(lost_report_id, RecoveryStatus.INVESTIGATING.value)

        async def on_log(entry: AgentExecutionLog) -> None:
            await self._emit_log(inv_id, logs, entry)

        await on_log(
            AgentExecutionLog(
                agent_id="orchestrator",
                agent_name="Central Orchestrator",
                responsibility="Coordinate multi-agent investigation lifecycle.",
                status="started",
                timestamp=now,
                duration_ms=0,
                input_summary={"lost_report_id": lost_report_id},
            )
        )

        # Step 1: Run Investigator Agent (A) and Visual Intelligence Agent (B) concurrently
        inv_task = self._investigator.execute({"lost_report": lost_report}, on_log=on_log)
        vis_task = self._visual.execute({"report": lost_report}, on_log=on_log)
        inv_res, vis_res = await asyncio.gather(inv_task, vis_task)

        ai_error: Optional[str] = None
        if vis_res["ok"]:
            lost_visual_attrs = vis_res["data"]["attributes"]
            ai_error = vis_res["data"].get("ai_error")
        else:
            lost_visual_attrs = {
                "category": lost_report.get("category", "unknown"),
                "primary_color": "unknown",
                "secondary_color": "unknown",
                "brand": "unknown",
                "visible_features": [],
                "distinctive_marks": [],
                "uncertain_attributes": ["visual analysis failed"],
                "image_quality": "none",
                "analysis_source": "none",
            }
            ai_error = vis_res.get("error")

        # Refresh lost_report after visual attributes stored
        lost_report = self._db.get_report(lost_report_id) or lost_report

        # Step 2: Run Matching Agent (C)
        match_res = await self._matching.execute(
            {"lost_report": lost_report, "lost_visual_attributes": lost_visual_attrs},
            on_log=on_log,
        )
        raw_candidates = match_res["data"]["candidates"] if match_res["ok"] else []

        # Step 3: For each candidate, run Location Agent (D) & Time Agent (E) concurrently
        scored_candidates: List[CandidateMatch] = []
        if raw_candidates:
            loc_tasks = [
                self._location.execute({"lost_report": lost_report, "found_report": c["found_report"]}, on_log=on_log)
                for c in raw_candidates
            ]
            time_tasks = [
                self._time.execute({"lost_report": lost_report, "found_report": c["found_report"]}, on_log=on_log)
                for c in raw_candidates
            ]
            loc_results, time_results = await asyncio.gather(
                asyncio.gather(*loc_tasks),
                asyncio.gather(*time_tasks),
            )

            for cand, loc_r, time_r in zip(raw_candidates, loc_results, time_results):
                loc_score = loc_r["data"]["location_score"] if loc_r["ok"] else 30.0
                loc_exp = loc_r["data"]["explanation"] if loc_r["ok"] else "Location agent failed."
                time_score = time_r["data"]["time_score"] if time_r["ok"] else 30.0
                time_exp = time_r["data"]["explanation"] if time_r["ok"] else "Time agent failed."

                vis_cmp = cand["visual_comparison"]
                explanations = {
                    "visual": vis_cmp.get("summary", ""),
                    "description": cand["description_explanation"],
                    "category": cand["category_explanation"],
                    "location": loc_exp,
                    "time": time_exp,
                }
                breakdown = compute_hybrid_score(
                    visual_score=cand["visual_score"],
                    description_score=cand["description_score"],
                    category_score=cand["category_score"],
                    location_score=loc_score,
                    time_score=time_score,
                    explanations=explanations,
                )

                found_pub = to_report_public(cand["found_report"])
                matching_ev = list(vis_cmp.get("matching_attributes", []))
                if cand["category_score"] >= 70:
                    matching_ev.append(cand["category_explanation"])
                if loc_score >= 70:
                    matching_ev.append(loc_exp)
                if time_score >= 70:
                    matching_ev.append(time_exp)

                conflicting_ev = list(vis_cmp.get("conflicting_attributes", []))
                if cand["category_score"] == 0:
                    conflicting_ev.append(cand["category_explanation"])

                uncertain_ev = list(vis_cmp.get("uncertain_attributes", []))
                needs_info = bool(vis_cmp.get("needs_better_image")) or (
                    len(raw_candidates) > 1 and breakdown.final_score < 85.0
                )

                scored_candidates.append(
                    CandidateMatch(
                        found_report_id=found_pub.id,
                        found_report=found_pub,
                        score_breakdown=breakdown,
                        visual_comparison=vis_cmp,
                        matching_evidence=matching_ev,
                        conflicting_evidence=conflicting_ev,
                        uncertain_evidence=uncertain_ev,
                        requires_additional_info=needs_info,
                    )
                )

            scored_candidates.sort(key=lambda c: c.score_breakdown.final_score, reverse=True)

        # Step 4: Verification readiness (Agent F) + Notifications (Agent G) concurrently
        top_candidates = [c.model_dump() for c in scored_candidates if c.score_breakdown.final_score >= 55.0]
        notifications_to_send: List[Dict[str, Any]] = []
        if top_candidates:
            best = scored_candidates[0]
            notifications_to_send.append(
                {
                    "user_id": lost_report["reporter_id"],
                    "title": f"Potential Match Found ({best.score_breakdown.final_score}%)",
                    "message": (
                        f"FINDR AI found {len(top_candidates)} candidate(s) for '{lost_report['title']}'. "
                        f"Top match: '{best.found_report.title}' ({best.score_breakdown.classification})."
                    ),
                    "kind": "match",
                    "investigation_id": inv_id,
                }
            )
            notifications_to_send.append(
                {
                    "user_id": best.found_report.reporter_id,
                    "title": "Your Found Item Matched a Lost Report",
                    "message": (
                        f"A student's lost report ('{lost_report['title']}') matched your found item "
                        f"'{best.found_report.title}'. Ownership verification may begin shortly."
                    ),
                    "kind": "match",
                    "investigation_id": inv_id,
                }
            )
            self._db.update_report_status(lost_report_id, RecoveryStatus.CANDIDATE_FOUND.value)
        else:
            self._db.update_report_status(lost_report_id, RecoveryStatus.REPORTED.value)

        await asyncio.gather(
            self._verification.execute(
                {"action": "assess_readiness", "candidates": top_candidates},
                on_log=on_log,
            ),
            self._notification.execute(
                {"notifications": notifications_to_send},
                on_log=on_log,
            ),
        )

        ai_mode = "gemini" if (self._gemini.is_available and not ai_error) else "deterministic_fallback"
        summary = (
            f"Evaluated {len(scored_candidates)} found item(s). "
            f"Identified {len(top_candidates)} candidate(s) scoring >= 55."
            + (f" Note: {ai_error}" if ai_error else "")
        )

        await on_log(
            AgentExecutionLog(
                agent_id="orchestrator",
                agent_name="Central Orchestrator",
                responsibility="Finalize investigation and persist evidence.",
                status="completed",
                timestamp=utc_now_iso(),
                duration_ms=0,
                output_summary={"candidates_found": len(scored_candidates), "ai_mode": ai_mode},
            )
        )

        inv_record = {
            "id": inv_id,
            "lost_report_id": lost_report_id,
            "status": "completed",
            "ai_mode": ai_mode,
            "ai_error": ai_error,
            "candidates": [c.model_dump() for c in scored_candidates],
            "agent_logs": logs,
            "summary": summary,
            "created_at": now,
            "updated_at": utc_now_iso(),
        }
        self._db.save_investigation(inv_record)
        self._db.add_audit_log(
            actor["sub"],
            actor.get("role", "student"),
            "investigation_completed",
            "investigation",
            inv_id,
            {"lost_report_id": lost_report_id, "candidates": len(scored_candidates), "ai_mode": ai_mode},
        )

        return InvestigationResponse(
            id=inv_id,
            lost_report_id=lost_report_id,
            lost_report=to_report_public(lost_report),
            status="completed",
            ai_mode=ai_mode,
            ai_error=ai_error,
            candidates=scored_candidates,
            agent_logs=[AgentExecutionLog(**l) for l in logs],
            summary=summary,
            created_at=now,
            updated_at=inv_record["updated_at"],
        )

    @property
    def recovery_agent(self) -> RecoveryAgent:
        return self._recovery

    @property
    def notification_agent(self) -> NotificationAgent:
        return self._notification
