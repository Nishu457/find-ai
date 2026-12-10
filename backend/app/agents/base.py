"""Base contract for all specialized FINDR AI agents."""

import time
from abc import ABC, abstractmethod
from typing import Any, Awaitable, Callable, Dict, Optional

from app.models.schemas import AgentExecutionLog
from app.services.database import utc_now_iso

LogCallback = Optional[Callable[[AgentExecutionLog], Awaitable[None]]]


class BaseAgent(ABC):
    """Abstract base class enforcing unique agent ID, schema, timing, and error handling."""

    agent_id: str
    agent_name: str
    responsibility: str

    async def execute(
        self,
        payload: Dict[str, Any],
        on_log: LogCallback = None,
    ) -> Dict[str, Any]:
        started_ts = utc_now_iso()
        t0 = time.perf_counter()
        if on_log:
            await on_log(
                AgentExecutionLog(
                    agent_id=self.agent_id,
                    agent_name=self.agent_name,
                    responsibility=self.responsibility,
                    status="started",
                    timestamp=started_ts,
                    duration_ms=0,
                    input_summary=self._summarize_input(payload),
                )
            )
        try:
            result = await self.run(payload)
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            log_entry = AgentExecutionLog(
                agent_id=self.agent_id,
                agent_name=self.agent_name,
                responsibility=self.responsibility,
                status="completed",
                timestamp=utc_now_iso(),
                duration_ms=elapsed_ms,
                input_summary=self._summarize_input(payload),
                output_summary=self._summarize_output(result),
            )
            if on_log:
                await on_log(log_entry)
            return {"ok": True, "data": result, "log": log_entry}
        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            log_entry = AgentExecutionLog(
                agent_id=self.agent_id,
                agent_name=self.agent_name,
                responsibility=self.responsibility,
                status="failed",
                timestamp=utc_now_iso(),
                duration_ms=elapsed_ms,
                input_summary=self._summarize_input(payload),
                output_summary={},
                error_message=str(exc),
            )
            if on_log:
                await on_log(log_entry)
            return {"ok": False, "error": str(exc), "log": log_entry}

    def _summarize_input(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return {k: str(v)[:80] for k, v in payload.items() if k not in ("private_evidence", "expected_answers")}

    def _summarize_output(self, result: Dict[str, Any]) -> Dict[str, Any]:
        return {k: str(v)[:100] for k, v in result.items() if k not in ("private_evidence", "expected_answers")}

    @abstractmethod
    async def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the agent's specialized domain logic."""
