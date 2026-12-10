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


def compare_attributes_deterministic(
    lost_attrs: VisualAttributes,
    found_attrs: VisualAttributes,
) -> VisualComparisonResult:
    """Compare two VisualAttributes objects deterministically without hallucination."""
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
