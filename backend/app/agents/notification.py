"""Agent G — Notification Agent: dispatches personalized notifications and tracks delivery."""

from typing import Any, Dict, List

from app.agents.base import BaseAgent
from app.services.database import DatabaseService, new_id, utc_now_iso


class NotificationAgent(BaseAgent):
    agent_id = "agent_notification"
    agent_name = "Notification Agent"
    responsibility = "Notify relevant users about candidate matches, verification updates, and recovery actions."

    def __init__(self, db: DatabaseService) -> None:
        self._db = db

    async def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        targets: List[Dict[str, Any]] = payload.get("notifications", [])
        created_ids: List[str] = []
        for item in targets:
            nid = new_id("ntf")
            self._db.create_notification(
                {
                    "id": nid,
                    "user_id": item["user_id"],
                    "title": item["title"],
                    "message": item["message"],
                    "kind": item.get("kind", "match"),
                    "investigation_id": item.get("investigation_id"),
                    "is_read": False,
                    "created_at": utc_now_iso(),
                }
            )
            created_ids.append(nid)
        return {"notifications_sent": len(created_ids), "notification_ids": created_ids}
