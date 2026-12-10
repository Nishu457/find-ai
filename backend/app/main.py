"""FINDR AI FastAPI Application Entrypoint."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import admin, auth, investigations, notifications, recovery, reports, verification
from app.bootstrap import bootstrap_app_defaults
from app.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.services.database import get_db

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize repository defaults and warn on insecure production configuration."""
    settings_local = get_settings()
    if settings_local.findr_env == "production" and "dev-secret" in settings_local.findr_jwt_secret:
        logger.warning("FINDR_JWT_SECRET is using the default dev value in production; rotate it immediately.")
    bootstrap_app_defaults(get_db())
    yield


settings = get_settings()
app = FastAPI(
    title="FINDR AI — The Lost & Found Detective",
    version="1.0.0",
    lifespan=lifespan,
)
register_exception_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(reports.router)
app.include_router(investigations.router)
app.include_router(verification.router)
app.include_router(notifications.router)
app.include_router(recovery.router)
app.include_router(admin.router)


@app.api_route("/api/health", methods=["GET", "HEAD"])
def health() -> Dict[str, object]:
    """Return service health and active Google service/database mode."""
    db = get_db()
    return {
        "status": "ok",
        "service": "findr-ai",
        "gemini_enabled": settings.gemini_enabled,
        "firebase_enabled": settings.firebase_enabled,
        "database_mode": db.backend_mode,
    }


# Serve built React SPA in production (Cloud Run single-container deployment)
_DIST_DIR = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if _DIST_DIR.exists():
    _assets_dir = _DIST_DIR / "assets"
    if _assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="spa-assets")

    _dist_root = _DIST_DIR.resolve()

    @app.api_route("/{full_path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def serve_spa(full_path: str) -> FileResponse:
        """Serve static SPA files safely with index.html fallback for client routes."""
        candidate = (_dist_root / full_path).resolve()
        if full_path and candidate.is_relative_to(_dist_root) and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_dist_root / "index.html")
