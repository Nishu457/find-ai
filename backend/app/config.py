"""Application configuration with environment-based Google Cloud & fallback detection."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings loaded from environment or .env file."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    findr_env: str = "development"
    findr_jwt_secret: str = "findr-dev-secret-do-not-use-in-prod-2026"
    findr_jwt_algorithm: str = "HS256"
    findr_token_expire_minutes: int = 720
    findr_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000"

    # Google Gemini
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_timeout_seconds: float = 15.0
    gemini_max_retries: int = 2

    # Firebase / Google Cloud
    firebase_project_id: str = ""
    firebase_storage_bucket: str = ""
    google_application_credentials: str = ""
    firebase_service_account_json: str = ""

    # Google OAuth (for "Continue with Google" via Google Cloud Console Client ID)
    google_oauth_client_id: str = ""

    # Optional bootstrap administrator (configured via env vars, never hardcoded)
    admin_email: str = ""
    admin_password: str = ""
    admin_name: str = "Campus Security Admin"

    # Matching engine weights
    weight_visual: float = 0.30
    weight_description: float = 0.25
    weight_category: float = 0.15
    weight_location: float = 0.15
    weight_time: float = 0.15

    # Upload & rate-limit constraints
    max_upload_bytes: int = 5 * 1024 * 1024  # 5 MB
    allowed_image_types: tuple[str, ...] = ("image/jpeg", "image/png", "image/webp")
    sqlite_path: str = str(Path(__file__).resolve().parent.parent / "findr_local.db")
    upload_dir: str = str(Path(__file__).resolve().parent.parent / "uploads")

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.findr_cors_origins.split(",") if o.strip()]

    @property
    def gemini_enabled(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    @property
    def firebase_enabled(self) -> bool:
        return bool(
            self.firebase_project_id
            and (self.google_application_credentials or self.firebase_service_account_json)
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
