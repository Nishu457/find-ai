"""FINDR AI FastAPI Application Entrypoint."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import admin, auth, investigations, notifications, recovery, reports, verification
from app.config import get_settings
from app.seed_demo import bootstrap_app_defaults
from app.services.database import get_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    db = get_db()
    bootstrap_app_defaults(db)
    yield


settings = get_settings()
app = FastAPI(
    title="FINDR AI — The Lost & Found Detective",
    version="1.0.0",
    lifespan=lifespan,
)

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


@app.get("/api/health")
def health():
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

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        candidate = _DIST_DIR / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_DIST_DIR / "index.html")
