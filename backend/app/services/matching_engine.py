"""Hybrid matching engine with configurable 30/25/15/15/15 weights and transparent explanations."""

import math
import re
from datetime import datetime
from typing import Any, Dict, Set, Tuple

from app.config import get_settings
from app.core.constants import (
    SCORE_AGENT_FALLBACK,
    SCORE_CANDIDATE_MIN,
    SCORE_STRONG_MIN,
    SCORE_VERY_STRONG_MIN,
)
from app.models.schemas import ScoreBreakdown

_STOPWORDS = {
    "a", "an", "the", "in", "on", "at", "near", "with", "and", "or", "of", "to",
    "my", "i", "lost", "found", "item", "it", "is", "was", "has", "have", "for",
}


def _tokenize(text: str) -> Set[str]:
    tokens = re.findall(r"[a-z0-9\-]+", (text or "").lower())
    return {t for t in tokens if len(t) > 1 and t not in _STOPWORDS}


def compute_description_score(lost_text: str, found_text: str) -> Tuple[float, str]:
    lost_tokens = _tokenize(lost_text)
    found_tokens = _tokenize(found_text)
    if not lost_tokens or not found_tokens:
        return 0.0, "Insufficient description tokens to compare."
    overlap = lost_tokens & found_tokens
    union = lost_tokens | found_tokens
    jaccard = len(overlap) / len(union)
    # Coverage of lost item's key terms
    coverage = len(overlap) / len(lost_tokens)
    score = round(min(100.0, (0.55 * coverage + 0.45 * jaccard) * 100.0), 2)
    if overlap:
        terms = ", ".join(sorted(overlap)[:6])
        return score, f"Shared description terms ({len(overlap)}): {terms}."
    return 0.0, "No overlapping descriptive keywords found."


def compute_category_score(lost_cat: str, found_cat: str) -> Tuple[float, str]:
    lc = (lost_cat or "").strip().lower()
    fc = (found_cat or "").strip().lower()
    if not lc or not fc or lc == "unknown" or fc == "unknown":
        return 25.0, "Category is unknown on one or both reports (partial uncertainty)."
    if lc == fc:
        return 100.0, f"Exact category match: '{lc}'."
    if lc in fc or fc in lc:
        return 70.0, f"Related category match: '{lc}' vs '{fc}'."
    return 0.0, f"Category conflict: '{lc}' vs '{fc}'."


def _haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def compute_location_score(lost: Dict[str, Any], found: Dict[str, Any]) -> Tuple[float, str]:
    l_lat, l_lon = lost.get("latitude"), lost.get("longitude")
    f_lat, f_lon = found.get("latitude"), found.get("longitude")
    if l_lat is not None and l_lon is not None and f_lat is not None and f_lon is not None:
        dist = _haversine_meters(float(l_lat), float(l_lon), float(f_lat), float(f_lon))
        if dist <= 50:
            return 100.0, f"Within {dist:.0f}m of lost coordinates."
        if dist <= 200:
            return 85.0, f"Close proximity ({dist:.0f}m apart)."
        if dist <= 600:
            return 60.0, f"Moderate campus distance ({dist:.0f}m apart)."
        return 25.0, f"Far apart on campus ({dist:.0f}m)."

    l_loc = (lost.get("location_name") or "").strip().lower()
    f_loc = (found.get("location_name") or "").strip().lower()
    l_zone = (lost.get("campus_zone") or "").strip().lower()
    f_zone = (found.get("campus_zone") or "").strip().lower()

    if l_loc and f_loc and (l_loc == f_loc or l_loc in f_loc or f_loc in l_loc):
        return 92.0, f"Location match: '{lost.get('location_name')}' & '{found.get('location_name')}'."
    if l_zone and f_zone and l_zone == f_zone:
        return 72.0, f"Same campus zone: '{lost.get('campus_zone')}'."
    if not l_loc or not f_loc:
        return 30.0, "Location details incomplete."
    return 25.0, f"Different locations: '{lost.get('location_name')}' vs '{found.get('location_name')}'."


def compute_time_score(lost_iso: str, found_iso: str) -> Tuple[float, str]:
    try:
        t_lost = datetime.fromisoformat(lost_iso.replace("Z", "+00:00"))
        t_found = datetime.fromisoformat(found_iso.replace("Z", "+00:00"))
    except ValueError:
        return SCORE_AGENT_FALLBACK, "Timestamp format could not be parsed cleanly."

    diff_hours = (t_found - t_lost).total_seconds() / 3600.0
    if diff_hours < -2.0:
        return 15.0, f"Found timestamp is {abs(diff_hours):.1f}h BEFORE reported loss time (unlikely)."
    abs_hours = abs(diff_hours)
    if abs_hours <= 1.0:
        return 100.0, f"Found within {abs_hours * 60:.0f} minutes of loss."
    if abs_hours <= 6.0:
        return 85.0, f"Found {abs_hours:.1f}h after loss."
    if abs_hours <= 24.0:
        return 68.0, f"Found within 24 hours ({abs_hours:.1f}h difference)."
    if abs_hours <= 72.0:
        return 45.0, f"Found {abs_hours / 24.0:.1f} days apart."
    return 20.0, f"Large time gap ({abs_hours / 24.0:.1f} days)."


def classify_score(score: float) -> str:
    """Map a 0-100 hybrid match score to a human-readable candidate tier."""
    if score >= SCORE_VERY_STRONG_MIN:
        return "Very strong candidate"
    if score >= SCORE_STRONG_MIN:
        return "Strong candidate"
    if score >= SCORE_CANDIDATE_MIN:
        return "Possible candidate"
    return "Low relevance"


def compute_hybrid_score(
    visual_score: float,
    description_score: float,
    category_score: float,
    location_score: float,
    time_score: float,
    explanations: Dict[str, str],
) -> ScoreBreakdown:
    settings = get_settings()
    final = (
        visual_score * settings.weight_visual
        + description_score * settings.weight_description
        + category_score * settings.weight_category
        + location_score * settings.weight_location
        + time_score * settings.weight_time
    )
    final_rounded = round(min(100.0, max(0.0, final)), 2)
    return ScoreBreakdown(
        visual_score=round(visual_score, 2),
        description_score=round(description_score, 2),
        category_score=round(category_score, 2),
        location_score=round(location_score, 2),
        time_score=round(time_score, 2),
        final_score=final_rounded,
        classification=classify_score(final_rounded),
        explanations=explanations,
    )
