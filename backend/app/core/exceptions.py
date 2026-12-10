"""Structured domain exceptions for FINDR AI."""

from fastapi import HTTPException, status


class AppError(HTTPException):
    """Base HTTP application error with consistent JSON shape."""

    def __init__(self, status_code: int, detail: str, code: str = "APP_ERROR") -> None:
        super().__init__(status_code=status_code, detail=detail)
        self.code = code


class UnauthorizedError(AppError):
    def __init__(self, detail: str = "Authentication required") -> None:
        super().__init__(status.HTTP_401_UNAUTHORIZED, detail, "UNAUTHORIZED")


class ForbiddenError(AppError):
    def __init__(self, detail: str = "Insufficient permissions") -> None:
        super().__init__(status.HTTP_403_FORBIDDEN, detail, "FORBIDDEN")


class NotFoundError(AppError):
    def __init__(self, detail: str = "Resource not found") -> None:
        super().__init__(status.HTTP_404_NOT_FOUND, detail, "NOT_FOUND")


class ValidationAppError(AppError):
    def __init__(self, detail: str) -> None:
        super().__init__(status.HTTP_400_BAD_REQUEST, detail, "VALIDATION_ERROR")


class RateLimitError(AppError):
    def __init__(self, detail: str = "Rate limit exceeded. Please wait before retrying.") -> None:
        super().__init__(status.HTTP_429_TOO_MANY_REQUESTS, detail, "RATE_LIMITED")


class ConflictError(AppError):
    def __init__(self, detail: str) -> None:
        super().__init__(status.HTTP_409_CONFLICT, detail, "CONFLICT")
