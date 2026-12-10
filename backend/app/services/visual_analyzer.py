"""Deterministic visual attribute extraction and non-hallucinating attribute comparison."""

import re
from typing import Any, Dict, List, Optional

from app.models.schemas import VisualAttributes, VisualComparisonResult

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


def extract_deterministic_attributes(
    title: str,
    category: str,
    description: str,
    image_meta: Optional[Dict[str, Any]] = None,
) -> VisualAttributes:
    """Extract deterministic visual attributes from validated image metadata and text."""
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

    visible_features = [
        f for f in _FEATURE_PATTERNS
        if f in combined and "scratch" not in f and "dent" not in f and "cracked" not in f
    ]
    distinctive_marks = [
        f for f in _FEATURE_PATTERNS
        if f in combined and ("scratch" in f or "dent" in f or "cracked" in f)
    ]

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
        quality_note=(
            "Low resolution or low contrast image; consider uploading a clearer photo."
            if image_meta and image_meta.get("quality") == "poor"
            else None
        ),
        analysis_source="deterministic_fallback",
        image_hash=str(image_meta.get("image_hash")) if image_meta and image_meta.get("image_hash") else None,
    )


def _compare_scalar_attribute(
    label: str,
    lost_val: str,
    found_val: str,
    weight: float,
    unknown_note: str,
    matching: List[str],
    conflicting: List[str],
    uncertain: List[str],
) -> float:
    """Compare one scalar attribute without penalizing missing evidence as a match."""
    if lost_val == "unknown" or found_val == "unknown":
        if unknown_note:
            uncertain.append(unknown_note)
        return 0.0
    if lost_val.lower() == found_val.lower():
        matching.append(f"Matching {label}: {lost_val}")
        return weight
    conflicting.append(f"{label.capitalize()} differs: lost '{lost_val}' vs found '{found_val}'")
    return 0.0


def compare_attributes_deterministic(
    lost_attrs: VisualAttributes,
    found_attrs: VisualAttributes,
) -> VisualComparisonResult:
    """Compare two VisualAttributes objects deterministically without hallucination."""
    matching: List[str] = []
    conflicting: List[str] = []
    uncertain: List[str] = []

    score = 0.0
    score += _compare_scalar_attribute(
        "item category", lost_attrs.category, found_attrs.category, 25.0, "", matching, conflicting, uncertain
    )
    score += _compare_scalar_attribute(
        "primary colour",
        lost_attrs.primary_color,
        found_attrs.primary_color,
        25.0,
        "Primary colour cannot be confirmed on both items",
        matching,
        conflicting,
        uncertain,
    )
    score += _compare_scalar_attribute(
        "brand",
        lost_attrs.brand,
        found_attrs.brand,
        15.0,
        "Brand logo cannot be confirmed on both items",
        matching,
        conflicting,
        uncertain,
    )

    lost_feats = {f.lower() for f in (lost_attrs.visible_features + lost_attrs.distinctive_marks)}
    found_feats = {f.lower() for f in (found_attrs.visible_features + found_attrs.distinctive_marks)}
    shared_feats = sorted(lost_feats & found_feats)

    for feat in shared_feats:
        matching.append(f"Shared distinctive feature: {feat}")
    if shared_feats:
        score += min(35.0, len(shared_feats) * 18.0)

    # Penalize missing lost-report distinctive cues so similar-looking common items are flagged.
    for feat in sorted(lost_feats - found_feats):
        conflicting.append(f"Lost item specifies '{feat}', not observed in found item")
        score = max(0.0, score - 12.0)
    for feat in sorted(found_feats - lost_feats):
        uncertain.append(f"Found item has '{feat}', not mentioned in lost report")

    if "poor" in (lost_attrs.image_quality, found_attrs.image_quality):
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
        needs_better_image=("poor" in (lost_attrs.image_quality, found_attrs.image_quality)),
    )
