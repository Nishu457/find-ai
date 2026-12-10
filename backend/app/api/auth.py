"""Authentication & user profile routes."""

from fastapi import APIRouter, Depends, Request

from app.config import get_settings
from app.core.constants import RATE_LIMIT_AUTH_LOGIN, RATE_LIMIT_AUTH_REGISTER
from app.core.exceptions import ConflictError, UnauthorizedError, ValidationAppError
from app.core.rate_limit import rate_limiter
from app.core.security import (
    AuthUser,
    create_access_token,
    create_sse_ticket,
    get_current_user,
    hash_password,
    sanitize_text,
    verify_password,
)
from app.models.schemas import AuthResponse, GoogleAuthRequest, LoginRequest, RegisterRequest, UserPublic, UserRole
from app.services.database import DatabaseService, get_db, new_id, utc_now_iso

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponse, status_code=201)
def register(payload: RegisterRequest, request: Request, db: DatabaseService = Depends(get_db)) -> AuthResponse:
    """Register a new student account and return a signed access token."""
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"auth_reg:{client_ip}", *RATE_LIMIT_AUTH_REGISTER)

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
    """Verify user credentials and issue a signed access token."""
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"auth_login:{client_ip}", *RATE_LIMIT_AUTH_LOGIN)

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


@router.get("/config")
def auth_config() -> dict[str, str]:
    """Return public authentication configuration (Google OAuth Client ID if set)."""
    settings = get_settings()
    return {"google_client_id": settings.google_oauth_client_id.strip()}


@router.post("/sse-ticket")
def issue_sse_ticket(current_user: AuthUser = Depends(get_current_user)) -> dict[str, str]:
    """Issue a short-lived 60-second ticket for EventSource SSE streams."""
    return {"ticket": create_sse_ticket(current_user)}


@router.post("/google", response_model=AuthResponse)
def google_signin(
    payload: GoogleAuthRequest,
    request: Request,
    db: DatabaseService = Depends(get_db),
) -> AuthResponse:
    """Verify a Google Identity Services ID token and sign in or create the student account."""
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"auth_google:{client_ip}", *RATE_LIMIT_AUTH_LOGIN)

    settings = get_settings()
    client_id = settings.google_oauth_client_id.strip()
    if not client_id:
        raise ValidationAppError("Google Sign-In is not configured on the server (GOOGLE_OAUTH_CLIENT_ID missing).")

    try:
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token

        idinfo = id_token.verify_oauth2_token(
            payload.credential,
            google_requests.Request(),
            client_id,
        )
    except (ValueError, KeyError) as exc:
        raise UnauthorizedError("Invalid or expired Google credential token.") from exc
    except Exception as exc:
        raise UnauthorizedError("Unable to verify Google credential token.") from exc

    if not idinfo.get("email_verified") or not idinfo.get("email"):
        raise UnauthorizedError("Google account email must be verified.")

    email = str(idinfo["email"]).strip().lower()
    name = sanitize_text(str(idinfo.get("name") or email.split("@")[0]), 80)

    user = db.get_user_by_email(email)
    if user is None:
        user_id = new_id("usr")
        now = utc_now_iso()
        user = {
            "id": user_id,
            "email": email,
            "name": name,
            "role": UserRole.STUDENT.value,
            "campus_id": None,
            "password_hash": "",
            "created_at": now,
        }
        db.create_user(user)
        db.add_audit_log(user_id, user["role"], "user_registered_google", "user", user_id, {"email": email})
    else:
        db.add_audit_log(user["id"], user["role"], "user_login_google", "user", user["id"], {"email": email})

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
def me(current_user: AuthUser = Depends(get_current_user), db: DatabaseService = Depends(get_db)) -> UserPublic:
    """Return the authenticated user's profile."""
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
