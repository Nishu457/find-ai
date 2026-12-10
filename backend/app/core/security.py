"""Authentication, RBAC, password hashing, input sanitization, and prompt-injection guards."""

import html
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Optional, TypedDict

import bcrypt
import jwt
from fastapi import Depends, Header, Request

from app.config import get_settings
from app.core.constants import SSE_TICKET_TTL_SECONDS
from app.core.exceptions import ForbiddenError, UnauthorizedError

logger = logging.getLogger(__name__)


class AuthUser(TypedDict, total=False):
    """Authenticated user claims extracted from Firebase or local JWT tokens."""

    sub: str
    email: str
    role: str
    name: str
    auth_provider: str

# Patterns commonly used in prompt injection attempts
_PROMPT_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?(system|developer)\s+prompts?", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(in\s+)?(developer|admin|god)\s+mode", re.IGNORECASE),
    re.compile(r"(reveal|print|output)\s+(the\s+)?(system\s+prompt|private\s+evidence|secret)", re.IGNORECASE),
    re.compile(r"<\s*/?\s*(system|assistant|tool_call)\s*>", re.IGNORECASE),
]

_firebase_app = None


def _get_firebase_auth():
    """Lazily initialize Firebase Admin if credentials are configured."""
    global _firebase_app
    settings = get_settings()
    if not settings.firebase_enabled:
        return None
    import firebase_admin
    from firebase_admin import auth, credentials

    if _firebase_app is None:
        if settings.firebase_service_account_json:
            import json
            cred_dict = json.loads(settings.firebase_service_account_json)
            cred = credentials.Certificate(cred_dict)
        else:
            cred = credentials.Certificate(settings.google_application_credentials)
        _firebase_app = firebase_admin.initialize_app(
            cred,
            {"storageBucket": settings.firebase_storage_bucket} if settings.firebase_storage_bucket else None,
        )
    return auth


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    if not hashed:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def create_access_token(user_id: str, email: str, role: str, name: str) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "name": name,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.findr_token_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.findr_jwt_secret, algorithm=settings.findr_jwt_algorithm)


def create_sse_ticket(user: AuthUser) -> str:
    """Issue a short-lived scoped token for EventSource streams so full JWTs stay out of URLs."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user["sub"],
        "email": user.get("email", ""),
        "role": user.get("role", "student"),
        "name": user.get("name", "User"),
        "purpose": "sse",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=SSE_TICKET_TTL_SECONDS)).timestamp()),
    }
    return jwt.encode(payload, settings.findr_jwt_secret, algorithm=settings.findr_jwt_algorithm)


def decode_token(token: str) -> AuthUser:
    settings = get_settings()
    # Try Firebase ID token verification first when Firebase is configured
    fb_auth = _get_firebase_auth()
    if fb_auth is not None:
        try:
            decoded = fb_auth.verify_id_token(token)
            return {
                "sub": decoded["uid"],
                "email": decoded.get("email", ""),
                "role": decoded.get("role", "student"),
                "name": decoded.get("name", decoded.get("email", "User")),
                "auth_provider": "firebase",
            }
        except Exception as exc:
            logger.debug("Firebase ID token verification skipped, trying local JWT: %s", exc)

    try:
        decoded = jwt.decode(
            token,
            settings.findr_jwt_secret,
            algorithms=[settings.findr_jwt_algorithm],
        )
        decoded["auth_provider"] = "local_jwt"
        return decoded
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Session token has expired. Please log in again.") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Invalid authentication token.") from exc


def get_current_user(
    request: Request,
    authorization: Optional[str] = Header(default=None),
) -> AuthUser:
    """Authenticate Bearer JWT header or scoped SSE query ticket."""
    token: Optional[str] = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    elif "token" in request.query_params:
        # EventSource cannot send custom Authorization headers, so SSE endpoints accept short-lived tickets.
        token = request.query_params.get("token", "").strip()

    if not token:
        raise UnauthorizedError("Missing Bearer authentication token.")
    return decode_token(token)


def require_admin(user: AuthUser = Depends(get_current_user)) -> AuthUser:
    """Enforce server-side administrator role authorization."""
    if user.get("role") != "admin":
        raise ForbiddenError("Administrator privileges required for this action.")
    return user


def sanitize_text(value: str, max_length: int = 2000) -> str:
    """Strip control characters, escape HTML, and bound length."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", value or "")
    cleaned = cleaned.strip()[:max_length]
    return html.escape(cleaned, quote=False)


def guard_prompt_injection(value: str) -> str:
    """Detect and neutralize prompt-injection directives in user-supplied text."""
    sanitized = sanitize_text(value)
    for pattern in _PROMPT_INJECTION_PATTERNS:
        sanitized = pattern.sub("[redacted-directive]", sanitized)
    return sanitized


def contains_prompt_injection(value: str) -> bool:
    return any(pattern.search(value or "") for pattern in _PROMPT_INJECTION_PATTERNS)
