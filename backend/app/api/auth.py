"""Authentication & user profile routes."""

from fastapi import APIRouter, Depends, Request

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.rate_limit import rate_limiter
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    sanitize_text,
    verify_password,
)
from app.models.schemas import AuthResponse, LoginRequest, RegisterRequest, UserPublic, UserRole
from app.services.database import DatabaseService, get_db, new_id, utc_now_iso

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponse, status_code=201)
def register(payload: RegisterRequest, request: Request, db: DatabaseService = Depends(get_db)) -> AuthResponse:
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"auth_reg:{client_ip}", max_requests=20, window_seconds=60)

    email = payload.email.strip().lower()
    if db.get_user_by_email(email):
        raise ConflictError("An account with this email already exists.")

    user_id = new_id("usr")
    now = utc_now_iso()
    user = {
        "id": user_id,
        "email": email,
        "name": sanitize_text(payload.name, 80),
        "role": UserRole.STUDENT.value,
        "campus_id": sanitize_text(payload.campus_id or "", 40) or None,
        "password_hash": hash_password(payload.password),
        "created_at": now,
    }
    db.create_user(user)
    db.add_audit_log(user_id, user["role"], "user_registered", "user", user_id, {"email": email})
    token = create_access_token(user_id, email, user["role"], user["name"])
    return AuthResponse(
        access_token=token,
        user=UserPublic(
            id=user["id"],
            name=user["name"],
            email=user["email"],
            role=UserRole(user["role"]),
            campus_id=user["campus_id"],
            created_at=user["created_at"],
        ),
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, db: DatabaseService = Depends(get_db)) -> AuthResponse:
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"auth_login:{client_ip}", max_requests=30, window_seconds=60)

    email = payload.email.strip().lower()
    user = db.get_user_by_email(email)
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise UnauthorizedError("Invalid email or password.")

    token = create_access_token(user["id"], user["email"], user["role"], user["name"])
    return AuthResponse(
        access_token=token,
        user=UserPublic(
            id=user["id"],
            name=user["name"],
            email=user["email"],
            role=UserRole(user["role"]),
            campus_id=user.get("campus_id"),
            created_at=user["created_at"],
        ),
    )


@router.get("/me", response_model=UserPublic)
def me(current_user: dict = Depends(get_current_user), db: DatabaseService = Depends(get_db)) -> UserPublic:
    user = db.get_user_by_id(current_user["sub"])
    if not user:
        return UserPublic(
            id=current_user["sub"],
            name=current_user.get("name", "User"),
            email=current_user.get("email", ""),
            role=UserRole(current_user.get("role", "student")),
            created_at=utc_now_iso(),
        )
    return UserPublic(
        id=user["id"],
        name=user["name"],
        email=user["email"],
        role=UserRole(user["role"]),
        campus_id=user.get("campus_id"),
        created_at=user["created_at"],
    )
