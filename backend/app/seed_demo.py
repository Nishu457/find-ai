"""Bootstrap defaults (campus locations & env-configured admin) plus isolated test-only seed data."""

from datetime import datetime, timedelta, timezone

from app.config import get_settings
from app.core.security import hash_password
from app.models.schemas import RecoveryStatus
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


def seed_demo_data(db: DatabaseService) -> None:
    """Idempotently seed demo users, campus locations, and Scenarios A/B/C."""
    if db.get_user_by_email("student@campus.edu") is not None:
        return

    now = datetime.now(timezone.utc)

    # 1. Users
    db.create_user(
        {
            "id": "usr_student_1",
            "email": "student@campus.edu",
            "name": "Aarav Sharma",
            "role": "student",
            "campus_id": "STU-2026-041",
            "password_hash": hash_password("StudentPass123!"),
            "created_at": now.isoformat(),
        }
    )
    db.create_user(
        {
            "id": "usr_student_2",
            "email": "finder@campus.edu",
            "name": "Maya Patel",
            "role": "student",
            "campus_id": "STU-2026-118",
            "password_hash": hash_password("FinderPass123!"),
            "created_at": now.isoformat(),
        }
    )
    db.create_user(
        {
            "id": "usr_admin_1",
            "email": "admin@campus.edu",
            "name": "Chief Campus Security",
            "role": "admin",
            "campus_id": "ADM-001",
            "password_hash": hash_password("AdminPass123!"),
            "created_at": now.isoformat(),
        }
    )

    # 2. Campus Locations
    locations = [
        {"id": "loc_lib", "name": "Central Library", "zone": "Academic North", "latitude": 12.9716, "longitude": 77.5946, "handover_desk": True},
        {"id": "loc_cafe", "name": "Student Union Cafeteria", "zone": "Central Quad", "latitude": 12.9722, "longitude": 77.5951, "handover_desk": False},
        {"id": "loc_eng", "name": "Engineering Block B", "zone": "Tech Wing", "latitude": 12.9735, "longitude": 77.5965, "handover_desk": False},
        {"id": "loc_sec", "name": "Central Campus Security Desk", "zone": "Main Gate", "latitude": 12.9710, "longitude": 77.5940, "handover_desk": True},
    ]
    for loc in locations:
        db.upsert_campus_location(loc)

    # 3. Scenario A — Successful Match (Blue Backpack with Red Keychain)
    t_lost_a = (now - timedelta(hours=3)).isoformat()
    t_found_a = (now - timedelta(hours=2, minutes=25)).isoformat()
    db.create_report(
        {
            "id": "rep_lost_a",
            "report_type": "lost",
            "reporter_id": "usr_student_1",
            "reporter_name": "Aarav Sharma",
            "title": "Blue Backpack with Red Keychain",
            "category": "backpack",
            "description": "Blue backpack with black trim, two front pockets, silver zipper, and a small red keychain attached.",
            "location_name": "Central Library",
            "campus_zone": "Academic North",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "occurred_at": t_lost_a,
            "image_id": None,
            "image_url": None,
            "visual_attributes": None,
            "private_evidence": [],
            "status": RecoveryStatus.REPORTED.value,
            "created_at": now.isoformat(),
        }
    )
    db.create_report(
        {
            "id": "rep_found_a",
            "report_type": "found",
            "reporter_id": "usr_student_2",
            "reporter_name": "Maya Patel",
            "title": "Blue Backpack Found Near Library Steps",
            "category": "backpack",
            "description": "Found a blue backpack with two front pockets, silver zipper, and a red keychain near Central Library.",
            "location_name": "Near Central Library",
            "campus_zone": "Academic North",
            "latitude": 12.9717,
            "longitude": 77.5947,
            "occurred_at": t_found_a,
            "image_id": None,
            "image_url": None,
            "visual_attributes": None,
            "private_evidence": [
                {"prompt_hint": "Notebook colour inside front pocket", "expected_answer": "yellow spiral notebook"},
                {"prompt_hint": "Keychain charm shape", "expected_answer": "red rocket"},
            ],
            "status": RecoveryStatus.REPORTED.value,
            "created_at": now.isoformat(),
        }
    )

    # 4. Scenario B — False Match Prevention (Black Wallet with Silver Chain vs without)
    db.create_report(
        {
            "id": "rep_lost_b",
            "report_type": "lost",
            "reporter_id": "usr_student_1",
            "reporter_name": "Aarav Sharma",
            "title": "Black Wallet with Silver Chain",
            "category": "wallet",
            "description": "Black leather wallet with a distinctive silver chain attached on the side.",
            "location_name": "Student Union Cafeteria",
            "campus_zone": "Central Quad",
            "latitude": 12.9722,
            "longitude": 77.5951,
            "occurred_at": (now - timedelta(hours=5)).isoformat(),
            "image_id": None,
            "image_url": None,
            "visual_attributes": None,
            "private_evidence": [],
            "status": RecoveryStatus.REPORTED.value,
            "created_at": now.isoformat(),
        }
    )
    db.create_report(
        {
            "id": "rep_found_b",
            "report_type": "found",
            "reporter_id": "usr_student_2",
            "reporter_name": "Maya Patel",
            "title": "Plain Black Wallet",
            "category": "wallet",
            "description": "Plain black leather wallet found on a table. No chain or strap.",
            "location_name": "Engineering Block B",
            "campus_zone": "Tech Wing",
            "latitude": 12.9735,
            "longitude": 77.5965,
            "occurred_at": (now - timedelta(hours=4)).isoformat(),
            "image_id": None,
            "image_url": None,
            "visual_attributes": None,
            "private_evidence": [
                {"prompt_hint": "Card brand visible in top slot", "expected_answer": "metro transit card"}
            ],
            "status": RecoveryStatus.REPORTED.value,
            "created_at": now.isoformat(),
        }
    )

    # 5. Scenario C — Multiple Candidates (Black Lenovo Laptop vs 3 Black Laptops)
    db.create_report(
        {
            "id": "rep_lost_c",
            "report_type": "lost",
            "reporter_id": "usr_student_1",
            "reporter_name": "Aarav Sharma",
            "title": "Black Lenovo ThinkPad Laptop",
            "category": "laptop",
            "description": "Black Lenovo ThinkPad laptop with a sticker on the lid and a small scratch near the trackpad.",
            "location_name": "Engineering Block B",
            "campus_zone": "Tech Wing",
            "latitude": 12.9735,
            "longitude": 77.5965,
            "occurred_at": (now - timedelta(hours=6)).isoformat(),
            "image_id": None,
            "image_url": None,
            "visual_attributes": None,
            "private_evidence": [],
            "status": RecoveryStatus.REPORTED.value,
            "created_at": now.isoformat(),
        }
    )
    db.create_report(
        {
            "id": "rep_found_c1",
            "report_type": "found",
            "reporter_id": "usr_student_2",
            "reporter_name": "Maya Patel",
            "title": "Black Lenovo Laptop (Lab 204)",
            "category": "laptop",
            "description": "Black Lenovo laptop with sticker on lid and scratch near keyboard.",
            "location_name": "Engineering Block B",
            "campus_zone": "Tech Wing",
            "latitude": 12.9736,
            "longitude": 77.5964,
            "occurred_at": (now - timedelta(hours=5, minutes=30)).isoformat(),
            "image_id": None,
            "image_url": None,
            "visual_attributes": None,
            "private_evidence": [
                {"prompt_hint": "Sticker on the laptop lid", "expected_answer": "nasa sticker"},
                {"prompt_hint": "Wallpaper colour on lock screen", "expected_answer": "dark purple mountain"},
            ],
            "status": RecoveryStatus.REPORTED.value,
            "created_at": now.isoformat(),
        }
    )
    db.create_report(
        {
            "id": "rep_found_c2",
            "report_type": "found",
            "reporter_id": "usr_student_2",
            "reporter_name": "Maya Patel",
            "title": "Black Dell Laptop (Cafeteria)",
            "category": "laptop",
            "description": "Black Dell laptop left near coffee counter.",
            "location_name": "Student Union Cafeteria",
            "campus_zone": "Central Quad",
            "latitude": 12.9722,
            "longitude": 77.5951,
            "occurred_at": (now - timedelta(hours=2)).isoformat(),
            "image_id": None,
            "image_url": None,
            "visual_attributes": None,
            "private_evidence": [
                {"prompt_hint": "Asset tag colour on bottom", "expected_answer": "silver"}
            ],
            "status": RecoveryStatus.REPORTED.value,
            "created_at": now.isoformat(),
        }
    )
