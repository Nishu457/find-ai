"""Structured domain exceptions and central FastAPI error handlers."""

import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base domain exception mapped centrally to structured HTTP JSON responses."""

    def __init__(self, status_code: int, detail: str, code: str = "APP_ERROR") -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.code = code


class UnauthorizedError(AppError):
    """Raised when authentication credentials are missing, invalid, or expired."""

    def __init__(self, detail: str = "Authentication required") -> None:
        super().__init__(status.HTTP_401_UNAUTHORIZED, detail, "UNAUTHORIZED")


class ForbiddenError(AppError):
    """Raised when an authenticated user lacks permission for a resource or action."""

    def __init__(self, detail: str = "Insufficient permissions") -> None:
        super().__init__(status.HTTP_403_FORBIDDEN, detail, "FORBIDDEN")


class NotFoundError(AppError):
    """Raised when a requested entity does not exist."""

    def __init__(self, detail: str = "Resource not found") -> None:
        super().__init__(status.HTTP_404_NOT_FOUND, detail, "NOT_FOUND")


class ValidationAppError(AppError):
    """Raised when domain validation fails beyond schema syntax checks."""

    def __init__(self, detail: str) -> None:
        super().__init__(status.HTTP_400_BAD_REQUEST, detail, "VALIDATION_ERROR")


class RateLimitError(AppError):
    """Raised when a client exceeds a sliding-window rate limit."""

    def __init__(self, detail: str = "Rate limit exceeded. Please wait before retrying.") -> None:
        super().__init__(status.HTTP_429_TOO_MANY_REQUESTS, detail, "RATE_LIMITED")


class ConflictError(AppError):
    """Raised on invalid state transitions, duplicate records, or replay attempts."""

    def __init__(self, detail: str) -> None:
        super().__init__(status.HTTP_409_CONFLICT, detail, "CONFLICT")


def register_exception_handlers(app: FastAPI) -> None:
    """Register centralized exception handlers so API errors return consistent JSON shapes."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "code": exc.code},
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        # Log full traceback server-side while hiding internal details from API clients.
        logger.exception("Unhandled server exception: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An internal server error occurred.", "code": "INTERNAL_ERROR"},
        )
