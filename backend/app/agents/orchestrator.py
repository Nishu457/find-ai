"""Central Multi-Agent Orchestrator with concurrent execution, real-time SSE event bus, and audit logging."""

import asyncio
from collections import defaultdict
from typing import Any, AsyncIterator, Dict, List, Optional

from app.agents.base import LogCallback
from app.agents.investigator import InvestigatorAgent
from app.agents.location import LocationAgent
from app.agents.matching import MatchingAgent, to_report_public
from app.agents.notification import NotificationAgent
from app.agents.recovery import RecoveryAgent
from app.agents.time_agent import TimeAgent
from app.agents.verification import VerificationAgent
from app.agents.visual import VisualIntelligenceAgent
from app.core.constants import (
    SCORE_AGENT_FALLBACK,
    SCORE_AMBIGUOUS_CEILING,
    SCORE_CANDIDATE_MIN,
    SCORE_STRONG_MIN,
    SSE_KEEPALIVE_TIMEOUT_SECONDS,
)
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
                    event = await asyncio.wait_for(q.get(), timeout=SSE_KEEPALIVE_TIMEOUT_SECONDS)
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

    async def _analyze_lost_item(
        self,
        lost_report: Dict[str, Any],
        on_log: LogCallback,
    ) -> tuple[Dict[str, Any], Optional[str]]:
        """Run Investigator and Visual Intelligence agents concurrently for the lost item."""
        inv_task = self._investigator.execute({"lost_report": lost_report}, on_log=on_log)
        vis_task = self._visual.execute({"report": lost_report}, on_log=on_log)
        _, vis_res = await asyncio.gather(inv_task, vis_task)

        if vis_res["ok"]:
            return vis_res["data"]["attributes"], vis_res["data"].get("ai_error")

        fallback_attrs = {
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
        return fallback_attrs, vis_res.get("error")

    async def _score_candidates(
        self,
        lost_report: Dict[str, Any],
        raw_candidates: List[Dict[str, Any]],
        on_log: LogCallback,
    ) -> List[CandidateMatch]:
        """Run Location & Time agents concurrently per candidate and compute hybrid scores."""
        if not raw_candidates:
            return []

        loc_results, time_results = await asyncio.gather(
            asyncio.gather(*[
                self._location.execute({"lost_report": lost_report, "found_report": c["found_report"]}, on_log=on_log)
                for c in raw_candidates
            ]),
            asyncio.gather(*[
                self._time.execute({"lost_report": lost_report, "found_report": c["found_report"]}, on_log=on_log)
                for c in raw_candidates
            ]),
        )

        scored: List[CandidateMatch] = []
        for cand, loc_r, time_r in zip(raw_candidates, loc_results, time_results, strict=True):
            loc_score = loc_r["data"]["location_score"] if loc_r["ok"] else SCORE_AGENT_FALLBACK
            loc_exp = loc_r["data"]["explanation"] if loc_r["ok"] else "Location agent failed."
            time_score = time_r["data"]["time_score"] if time_r["ok"] else SCORE_AGENT_FALLBACK
            time_exp = time_r["data"]["explanation"] if time_r["ok"] else "Time agent failed."

            vis_cmp = cand["visual_comparison"]
            breakdown = compute_hybrid_score(
                visual_score=cand["visual_score"],
                description_score=cand["description_score"],
                category_score=cand["category_score"],
                location_score=loc_score,
                time_score=time_score,
                explanations={
                    "visual": vis_cmp.get("summary", ""),
                    "description": cand["description_explanation"],
                    "category": cand["category_explanation"],
                    "location": loc_exp,
                    "time": time_exp,
                },
            )

            found_pub = to_report_public(cand["found_report"])
            matching_ev = list(vis_cmp.get("matching_attributes", []))
            if cand["category_score"] >= SCORE_STRONG_MIN - 5:
                matching_ev.append(cand["category_explanation"])
            if loc_score >= SCORE_STRONG_MIN - 5:
                matching_ev.append(loc_exp)
            if time_score >= SCORE_STRONG_MIN - 5:
                matching_ev.append(time_exp)

            conflicting_ev = list(vis_cmp.get("conflicting_attributes", []))
            if cand["category_score"] == 0:
                conflicting_ev.append(cand["category_explanation"])

            needs_info = bool(vis_cmp.get("needs_better_image")) or (
                len(raw_candidates) > 1 and breakdown.final_score < SCORE_AMBIGUOUS_CEILING
            )
            scored.append(
                CandidateMatch(
                    found_report_id=found_pub.id,
                    found_report=found_pub,
                    score_breakdown=breakdown,
                    visual_comparison=vis_cmp,
                    matching_evidence=matching_ev,
                    conflicting_evidence=conflicting_ev,
                    uncertain_evidence=list(vis_cmp.get("uncertain_attributes", [])),
                    requires_additional_info=needs_info,
                )
            )

        scored.sort(key=lambda c: c.score_breakdown.final_score, reverse=True)
        return scored

    async def _dispatch_match_notifications(
        self,
        inv_id: str,
        lost_report: Dict[str, Any],
        scored_candidates: List[CandidateMatch],
        on_log: LogCallback,
    ) -> List[Dict[str, Any]]:
        """Update report status, assess verification readiness, and notify matched parties."""
        top_candidates = [c.model_dump() for c in scored_candidates if c.score_breakdown.final_score >= SCORE_CANDIDATE_MIN]
        notifications: List[Dict[str, Any]] = []
        if top_candidates:
            best = scored_candidates[0]
            notifications.extend([
                {
                    "user_id": lost_report["reporter_id"],
                    "title": f"Potential Match Found ({best.score_breakdown.final_score}%)",
                    "message": (
                        f"FINDR AI found {len(top_candidates)} candidate(s) for '{lost_report['title']}'. "
                        f"Top match: '{best.found_report.title}' ({best.score_breakdown.classification})."
                    ),
                    "kind": "match",
                    "investigation_id": inv_id,
                },
                {
                    "user_id": best.found_report.reporter_id,
                    "title": "Your Found Item Matched a Lost Report",
                    "message": (
                        f"A student's lost report ('{lost_report['title']}') matched your found item "
                        f"'{best.found_report.title}'. Ownership verification may begin shortly."
                    ),
                    "kind": "match",
                    "investigation_id": inv_id,
                },
            ])
            self._db.update_report_status(lost_report["id"], RecoveryStatus.CANDIDATE_FOUND.value)
        else:
            self._db.update_report_status(lost_report["id"], RecoveryStatus.REPORTED.value)

        await asyncio.gather(
            self._verification.execute({"action": "assess_readiness", "candidates": top_candidates}, on_log=on_log),
            self._notification.execute({"notifications": notifications}, on_log=on_log),
        )
        return top_candidates

    async def run_investigation(self, lost_report_id: str, actor: Dict[str, Any]) -> InvestigationResponse:
        """Execute the full multi-agent investigation pipeline for a lost item report."""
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

        lost_visual_attrs, ai_error = await self._analyze_lost_item(lost_report, on_log)
        lost_report = self._db.get_report(lost_report_id) or lost_report

        match_res = await self._matching.execute(
            {"lost_report": lost_report, "lost_visual_attributes": lost_visual_attrs},
            on_log=on_log,
        )
        raw_candidates = match_res["data"]["candidates"] if match_res["ok"] else []
        scored_candidates = await self._score_candidates(lost_report, raw_candidates, on_log)
        top_candidates = await self._dispatch_match_notifications(inv_id, lost_report, scored_candidates, on_log)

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
            agent_logs=[AgentExecutionLog(**log_entry) for log_entry in logs],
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
