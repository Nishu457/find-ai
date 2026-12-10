"""Bootstrap defaults (campus locations & environment-configured admin account)."""

from datetime import datetime, timezone

from app.config import get_settings
from app.core.security import hash_password
from app.services.database import DatabaseService, new_id


def bootstrap_app_defaults(db: DatabaseService) -> None:
    """Idempotently ensure default campus locations and env-configured admin account exist."""
    if not db.list_campus_locations():
        locations = [
            {"id": "loc_lib", "name": "Central Library", "zone": "Academic North", "latitude": 12.9716, "longitude": 77.5946, "handover_desk": True},
            {"id": "loc_cafe", "name": "Student Union Cafeteria", "zone": "Central Quad", "latitude": 12.9722, "longitude": 77.5951, "handover_desk": False},
            {"id": "loc_eng", "name": "Engineering Block B", "zone": "Tech Wing", "latitude": 12.9735, "longitude": 77.5965, "handover_desk": False},
            {"id": "loc_sec", "name": "Central Campus Security Desk", "zone": "Main Gate", "latitude": 12.9710, "longitude": 77.5940, "handover_desk": True},
        ]
        for loc in locations:
            db.upsert_campus_location(loc)

    settings = get_settings()
    if settings.admin_email and settings.admin_password:
        email_clean = settings.admin_email.strip().lower()
        existing = db.get_user_by_email(email_clean)
        if existing is None:
            db.create_user(
                {
                    "id": new_id("adm"),
                    "email": email_clean,
                    "name": settings.admin_name.strip() or "Campus Security Admin",
                    "role": "admin",
                    "campus_id": "ADM-001",
                    "password_hash": hash_password(settings.admin_password),
                    "created_at": datetime.now(timezone.utc).isoformat(),
                }
            )
