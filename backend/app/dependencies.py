"""Singleton service wiring for FastAPI dependency injection."""

from functools import lru_cache

from app.agents.orchestrator import InvestigationOrchestrator
from app.services.database import DatabaseService, get_db
from app.services.gemini_service import GeminiService
from app.services.storage import StorageService, get_storage
from app.services.verification import VerificationService


@lru_cache
def get_gemini_service() -> GeminiService:
    return GeminiService(get_db(), get_storage())


@lru_cache
def get_verification_service() -> VerificationService:
    return VerificationService(get_db(), get_gemini_service())


@lru_cache
def get_orchestrator() -> InvestigationOrchestrator:
    return InvestigationOrchestrator(
        db=get_db(),
        storage=get_storage(),
        gemini=get_gemini_service(),
        verification_service=get_verification_service(),
    )
