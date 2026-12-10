"""Gemini multimodal & semantic service with SHA-256 caching, timeouts, retries, and deterministic fallback."""

import asyncio
import json
import re
from typing import Any, Dict, List, Optional, Tuple

from app.config import get_settings
from app.core.security import guard_prompt_injection
from app.models.schemas import VisualAttributes, VisualComparisonResult
from app.services.database import DatabaseService
from app.services.storage import StorageService

_KNOWN_COLORS = [
    "black", "blue", "navy", "red", "green", "white", "gray", "grey",
    "silver", "gold", "brown", "purple", "yellow", "orange", "pink",
]
_KNOWN_BRANDS = [
    "lenovo", "apple", "macbook", "dell", "hp", "asus", "acer", "samsung",
    "sony", "nike", "adidas", "jansport", "north face", "herschel", "casio", "fossil",
]
_FEATURE_PATTERNS = [
    "red keychain", "blue keychain", "silver chain", "keychain", "two front pockets",
    "front pocket", "side pocket", "silver zipper", "black zipper", "sticker",
    "scratch", "dent", "cracked screen", "leather strap", "usb-c", "water bottle",
    "carabiner", "lanyard", "badge", "pattern", "striped",
]


def _extract_deterministic_attributes(
    title: str,
    category: str,
    description: str,
    image_meta: Optional[Dict[str, Any]] = None,
) -> VisualAttributes:
    """Deterministic attribute extraction from validated image metadata and text."""
    combined = f"{title} {category} {description}".lower()

    found_colors = [c for c in _KNOWN_COLORS if re.search(rf"\b{re.escape(c)}\b", combined)]
    primary_color = found_colors[0] if found_colors else (
        str(image_meta.get("dominant_color", "unknown")) if image_meta else "unknown"
    )
    secondary_color = found_colors[1] if len(found_colors) > 1 else "unknown"

    brand = "unknown"
    for b in _KNOWN_BRANDS:
        if re.search(rf"\b{re.escape(b)}\b", combined):
            brand = b.title()
            break

    visible_features = [f for f in _FEATURE_PATTERNS if f in combined and "scratch" not in f and "dent" not in f and "cracked" not in f]
    distinctive_marks = [f for f in _FEATURE_PATTERNS if f in combined and ("scratch" in f or "dent" in f or "cracked" in f)]

    uncertain: List[str] = []
    if brand == "unknown":
        uncertain.append("brand logo")
    if not image_meta:
        uncertain.append("visual confirmation (no image uploaded)")
    elif image_meta.get("quality") == "poor":
        uncertain.append("fine surface details due to low image resolution")

    return VisualAttributes(
        category=category.strip().lower() or "unknown",
        primary_color=primary_color,
        secondary_color=secondary_color,
        brand=brand,
        visible_features=visible_features,
        distinctive_marks=distinctive_marks,
        uncertain_attributes=uncertain,
        image_quality=str(image_meta.get("quality", "none")) if image_meta else "none",
        quality_note="Low resolution or low contrast image; consider uploading a clearer photo."
        if image_meta and image_meta.get("quality") == "poor"
        else None,
        analysis_source="deterministic_fallback",
        image_hash=str(image_meta.get("image_hash")) if image_meta and image_meta.get("image_hash") else None,
    )


def compare_attributes_deterministic(
    lost_attrs: VisualAttributes,
    found_attrs: VisualAttributes,
) -> VisualComparisonResult:
    """Deterministic, non-hallucinating attribute comparison."""
    matching: List[str] = []
    conflicting: List[str] = []
    uncertain: List[str] = []

    score = 0.0
    if lost_attrs.category != "unknown" and found_attrs.category != "unknown":
        if lost_attrs.category.lower() == found_attrs.category.lower():
            matching.append(f"Same item category: {lost_attrs.category}")
            score += 25.0
        else:
            conflicting.append(f"Category mismatch: lost '{lost_attrs.category}' vs found '{found_attrs.category}'")

    if lost_attrs.primary_color != "unknown" and found_attrs.primary_color != "unknown":
        if lost_attrs.primary_color.lower() == found_attrs.primary_color.lower():
            matching.append(f"Matching primary colour: {lost_attrs.primary_color}")
            score += 25.0
        else:
            conflicting.append(
                f"Primary colour differs: lost '{lost_attrs.primary_color}' vs found '{found_attrs.primary_color}'"
            )
    else:
        uncertain.append("Primary colour cannot be confirmed on both items")

    if lost_attrs.brand != "unknown" and found_attrs.brand != "unknown":
        if lost_attrs.brand.lower() == found_attrs.brand.lower():
            matching.append(f"Matching brand: {lost_attrs.brand}")
            score += 15.0
        else:
            conflicting.append(f"Brand differs: lost '{lost_attrs.brand}' vs found '{found_attrs.brand}'")
    else:
        uncertain.append("Brand logo cannot be confirmed on both items")

    lost_feats = {f.lower() for f in (lost_attrs.visible_features + lost_attrs.distinctive_marks)}
    found_feats = {f.lower() for f in (found_attrs.visible_features + found_attrs.distinctive_marks)}
    shared_feats = sorted(lost_feats & found_feats)
    only_lost = sorted(lost_feats - found_feats)
    only_found = sorted(found_feats - lost_feats)

    for feat in shared_feats:
        matching.append(f"Shared distinctive feature: {feat}")
    if shared_feats:
        score += min(35.0, len(shared_feats) * 18.0)

    # Explicit conflict penalty when a distinctive feature (like a chain/keychain) is present on one and absent on the other
    for feat in only_lost:
        conflicting.append(f"Lost item specifies '{feat}', not observed in found item")
        score = max(0.0, score - 12.0)
    for feat in only_found:
        uncertain.append(f"Found item has '{feat}', not mentioned in lost report")

    if lost_attrs.image_quality == "poor" or found_attrs.image_quality == "poor":
        uncertain.append("One or more images have poor quality; clearer image recommended")

    has_any_image = lost_attrs.image_quality != "none" or found_attrs.image_quality != "none"
    return VisualComparisonResult(
        visual_score=round(min(100.0, max(0.0, score)), 2),
        matching_attributes=matching,
        conflicting_attributes=conflicting,
        uncertain_attributes=uncertain,
        summary=(
            f"Found {len(matching)} matching visual cues, {len(conflicting)} conflicts, "
            f"and {len(uncertain)} uncertain attributes."
        ),
        comparison_source="deterministic_fallback" if has_any_image else "no_images",
        needs_better_image=(lost_attrs.image_quality == "poor" or found_attrs.image_quality == "poor"),
    )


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
            except Exception:
                self._client = None

    @property
    def is_available(self) -> bool:
        return self._client is not None

    async def _call_with_retry(self, fn) -> Any:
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
        image_meta: Optional[Dict[str, Any]] = None
        if image_id:
            image_bytes = self._storage.get_image_bytes(image_id)
            if image_bytes:
                _, img_hash, image_meta = self._storage.validate_and_compress(image_bytes, "image/jpeg")
                cached = self._db.get_cached_image_analysis(img_hash)
                if cached:
                    return VisualAttributes(**cached), None

        if not self._client or not image_bytes:
            attrs = _extract_deterministic_attributes(title, category, description, image_meta)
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
            attrs = _extract_deterministic_attributes(title, category, description, image_meta)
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
        except Exception:
            return base

    async def formulate_verification_question(self, prompt_hint: str) -> str:
        """Use Gemini to phrase a natural ownership question without revealing the answer, or deterministic template."""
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
        except Exception:
            return fallback
