"""User notifications endpoints."""

from typing import Any, Dict

from fastapi import APIRouter, Depends

from app.core.exceptions import NotFoundError
from app.core.security import AuthUser, get_current_user
from app.services.database import DatabaseService, get_db

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("")
def list_my_notifications(
    current_user: AuthUser = Depends(get_current_user),
    db: DatabaseService = Depends(get_db),
) -> Dict[str, Any]:
    """List notifications and unread count for the authenticated user."""
    items = db.list_notifications(current_user["sub"])
    unread_count = sum(1 for i in items if not i.get("is_read"))
    return {"items": items, "unread_count": unread_count}


@router.post("/{notification_id}/read")
def mark_read(
    notification_id: str,
    current_user: AuthUser = Depends(get_current_user),
    db: DatabaseService = Depends(get_db),
) -> Dict[str, bool]:
    """Mark a notification belonging to the current user as read."""
    ok = db.mark_notification_read(notification_id, current_user["sub"])
    if not ok:
        raise NotFoundError("Notification not found.")
    return {"ok": True}
