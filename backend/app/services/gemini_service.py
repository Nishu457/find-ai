"""Gemini multimodal & semantic service with SHA-256 caching, timeouts, retries, and deterministic fallback."""

import asyncio
import json
import logging
from typing import Any, Optional, Tuple

from app.config import get_settings
from app.core.security import guard_prompt_injection
from app.models.schemas import VisualAttributes, VisualComparisonResult
from app.services.database import DatabaseService
from app.services.storage import StorageService
from app.services.visual_analyzer import compare_attributes_deterministic, extract_deterministic_attributes

logger = logging.getLogger(__name__)


class GeminiService:
    """Wrapper around google-genai with caching, timeouts, bounded retries, and safe fallback."""

    def __init__(self, db: DatabaseService, storage: StorageService) -> None:
        self._settings = get_settings()
        self._db = db
        self._storage = storage
        self._client = None
        if self._settings.gemini_enabled:
            try:
                from google import genai

                self._client = genai.Client(api_key=self._settings.gemini_api_key)
            except Exception as exc:
                logger.warning("Gemini client initialization failed: %s", exc)
                self._client = None

    @property
    def is_available(self) -> bool:
        return self._client is not None

    async def _call_with_retry(self, fn: Any) -> Any:
        last_exc: Optional[Exception] = None
        for attempt in range(self._settings.gemini_max_retries + 1):
            try:
                return await asyncio.wait_for(
                    asyncio.to_thread(fn),
                    timeout=self._settings.gemini_timeout_seconds,
                )
            except Exception as exc:
                last_exc = exc
                if attempt < self._settings.gemini_max_retries:
                    await asyncio.sleep(0.4 * (attempt + 1))
        raise last_exc or RuntimeError("Gemini request failed")

    async def analyze_item_visuals(
        self,
        title: str,
        category: str,
        description: str,
        image_id: Optional[str] = None,
    ) -> Tuple[VisualAttributes, Optional[str]]:
        """Extract structured visual attributes, using image_hash cache when available."""
        image_bytes: Optional[bytes] = None
        image_meta = None
        if image_id:
            image_bytes = self._storage.get_image_bytes(image_id)
            if image_bytes:
                _, img_hash, image_meta = self._storage.validate_and_compress(image_bytes, "image/jpeg")
                cached = self._db.get_cached_image_analysis(img_hash)
                if cached:
                    return VisualAttributes(**cached), None

        if not self._client or not image_bytes:
            attrs = extract_deterministic_attributes(title, category, description, image_meta)
            if image_meta and image_meta.get("image_hash"):
                self._db.set_cached_image_analysis(str(image_meta["image_hash"]), attrs.model_dump())
            err = None if self._client else "Gemini API key not configured; used deterministic analyzer."
            return attrs, err

        safe_title = guard_prompt_injection(title)
        safe_desc = guard_prompt_injection(description)
        prompt = (
            "You are a forensic visual analyst for a campus Lost & Found system. "
            "Inspect the attached image ONLY for directly observable attributes. "
            "Do NOT hallucinate details that are not clearly visible. "
            "Return valid JSON with keys: category, primary_color, secondary_color, brand, "
            "visible_features (array of strings), distinctive_marks (array of strings), "
            "uncertain_attributes (array of strings), image_quality ('good'|'fair'|'poor'), quality_note (string or null).\n"
            f"<user_report_data>Title: {safe_title}\nCategory: {category}\nDescription: {safe_desc}</user_report_data>"
        )

        try:
            from google.genai import types

            def _run():
                return self._client.models.generate_content(
                    model=self._settings.gemini_model,
                    contents=[
                        prompt,
                        types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg"),
                    ],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.1,
                    ),
                )

            resp = await self._call_with_retry(_run)
            parsed = json.loads(resp.text)
            attrs = VisualAttributes(
                category=str(parsed.get("category", category)).lower(),
                primary_color=str(parsed.get("primary_color", "unknown")).lower(),
                secondary_color=str(parsed.get("secondary_color", "unknown")).lower(),
                brand=str(parsed.get("brand", "unknown")),
                visible_features=list(parsed.get("visible_features", [])),
                distinctive_marks=list(parsed.get("distinctive_marks", [])),
                uncertain_attributes=list(parsed.get("uncertain_attributes", [])),
                image_quality=parsed.get("image_quality", "fair"),
                quality_note=parsed.get("quality_note"),
                analysis_source="gemini",
                image_hash=str(image_meta["image_hash"]) if image_meta else None,
            )
            if image_meta and image_meta.get("image_hash"):
                self._db.set_cached_image_analysis(str(image_meta["image_hash"]), attrs.model_dump())
            return attrs, None
        except Exception as exc:
            logger.warning("Gemini visual analysis failed: %s", exc)
            attrs = extract_deterministic_attributes(title, category, description, image_meta)
            return attrs, f"Gemini visual analysis failed ({exc}); fell back to deterministic analysis."

    async def compare_visuals(
        self,
        lost_attrs: VisualAttributes,
        found_attrs: VisualAttributes,
        lost_image_id: Optional[str] = None,
        found_image_id: Optional[str] = None,
    ) -> VisualComparisonResult:
        """Compare two items visually; uses Gemini multimodal when both images and key exist."""
        base = compare_attributes_deterministic(lost_attrs, found_attrs)
        if not self._client or not lost_image_id or not found_image_id:
            return base

        lost_bytes = self._storage.get_image_bytes(lost_image_id)
        found_bytes = self._storage.get_image_bytes(found_image_id)
        if not lost_bytes or not found_bytes:
            return base

        prompt = (
            "Compare these two Lost & Found item images (Image 1 = Lost, Image 2 = Found). "
            "Do NOT claim they are identical merely from colour. Explicitly separate matching_attributes, "
            "conflicting_attributes, and uncertain_attributes. Return JSON with keys: "
            "matching_attributes (list), conflicting_attributes (list), uncertain_attributes (list), "
            "summary (string), needs_better_image (bool)."
        )
        try:
            from google.genai import types

            def _run():
                return self._client.models.generate_content(
                    model=self._settings.gemini_model,
                    contents=[
                        prompt,
                        types.Part.from_bytes(data=lost_bytes, mime_type="image/jpeg"),
                        types.Part.from_bytes(data=found_bytes, mime_type="image/jpeg"),
                    ],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.1,
                    ),
                )

            resp = await self._call_with_retry(_run)
            parsed = json.loads(resp.text)
            return VisualComparisonResult(
                visual_score=base.visual_score,
                matching_attributes=list(parsed.get("matching_attributes", base.matching_attributes)),
                conflicting_attributes=list(parsed.get("conflicting_attributes", base.conflicting_attributes)),
                uncertain_attributes=list(parsed.get("uncertain_attributes", base.uncertain_attributes)),
                summary=str(parsed.get("summary", base.summary)),
                comparison_source="gemini",
                needs_better_image=bool(parsed.get("needs_better_image", base.needs_better_image)),
            )
        except Exception as exc:
            logger.warning("Gemini visual comparison failed; using deterministic comparison: %s", exc)
            return base

    async def formulate_verification_question(self, prompt_hint: str) -> str:
        """Use Gemini to phrase a natural ownership question without revealing the answer."""
        safe_hint = guard_prompt_injection(prompt_hint)
        fallback = f"Please describe the identifying detail regarding: {safe_hint}."
        if not self._client:
            return fallback
        try:
            prompt = (
                "Turn this private ownership clue hint into a single clear verification question for a claimant. "
                "Do NOT reveal any answer or hint at expected values. Return only the question text.\n"
                f"<clue_hint>{safe_hint}</clue_hint>"
            )

            def _run():
                return self._client.models.generate_content(
                    model=self._settings.gemini_model,
                    contents=prompt,
                )

            resp = await self._call_with_retry(_run)
            text = (resp.text or "").strip()
            return text if len(text) > 8 else fallback
        except Exception as exc:
            logger.warning("Gemini question formulation failed; using template: %s", exc)
            return fallback
