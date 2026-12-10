"""Image validation, compression, perceptual color inspection, and Firebase Storage / Firestore / local store."""

import base64
import hashlib
import io
import logging
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from PIL import Image, ImageStat

from app.config import get_settings
from app.core.constants import (
    COMPACT_IMAGE_EDGE_PX,
    FIRESTORE_BLOB_HARD_LIMIT_BYTES,
    FIRESTORE_BLOB_TARGET_BYTES,
    JPEG_QUALITY_COMPACT,
    JPEG_QUALITY_PRIMARY,
    MAX_IMAGE_EDGE_PX,
)
from app.core.exceptions import ValidationAppError
from app.services.database import get_db, new_id

logger = logging.getLogger(__name__)


def _dominant_color_name(rgb: Tuple[float, float, float]) -> str:
    r, g, b = rgb
    brightness = (r + g + b) / 3.0
    if brightness < 45:
        return "black"
    if brightness > 215 and max(r, g, b) - min(r, g, b) < 25:
        return "white"
    if max(r, g, b) - min(r, g, b) < 22:
        return "gray"
    if b > r + 25 and b > g + 15:
        return "blue"
    if r > g + 30 and r > b + 30:
        return "red"
    if g > r + 20 and g > b + 20:
        return "green"
    if r > 170 and g > 140 and b < 90:
        return "yellow"
    if r > 110 and g > 70 and b < 70:
        return "brown"
    if r > 120 and b > 120 and g < 100:
        return "purple"
    return "multicolor"


class StorageService:
    """Handles image upload validation, Pillow compression, and multi-tier persistence."""

    def __init__(self, upload_dir: Optional[str] = None) -> None:
        self._settings = get_settings()
        self._upload_dir = Path(upload_dir or self._settings.upload_dir)
        self._upload_dir.mkdir(parents=True, exist_ok=True)

    def _get_firebase_bucket(self) -> Optional[Any]:
        """Return configured Firebase Storage bucket, or None when disabled/unavailable."""
        if not (self._settings.firebase_enabled and self._settings.firebase_storage_bucket):
            return None
        from firebase_admin import storage as fb_storage

        from app.core.security import _get_firebase_auth

        _get_firebase_auth()
        return fb_storage.bucket(self._settings.firebase_storage_bucket)

    def validate_and_compress(self, raw_bytes: bytes, content_type: Optional[str]) -> Tuple[bytes, str, Dict[str, object]]:
        """Validate file type/size, compute quality/color metadata, and compress to JPEG."""
        if not raw_bytes:
            raise ValidationAppError("Uploaded image is empty.")
        if len(raw_bytes) > self._settings.max_upload_bytes:
            raise ValidationAppError(
                f"Image exceeds maximum allowed size of {self._settings.max_upload_bytes // (1024 * 1024)} MB."
            )
        if content_type and content_type.lower() not in self._settings.allowed_image_types:
            raise ValidationAppError("Unsupported image type. Allowed types: JPEG, PNG, WebP.")

        try:
            with Image.open(io.BytesIO(raw_bytes)) as img:
                if (img.format or "").upper() not in ("JPEG", "PNG", "WEBP"):
                    raise ValidationAppError("Invalid image file format. Allowed: JPEG, PNG, WebP.")

                width, height = img.size
                rgb_img = img.convert("RGB")
                rgb_img.thumbnail((MAX_IMAGE_EDGE_PX, MAX_IMAGE_EDGE_PX), Image.Resampling.LANCZOS)

                stat = ImageStat.Stat(rgb_img)
                mean_rgb = (stat.mean[0], stat.mean[1], stat.mean[2])
                stddev_rgb = sum(stat.stddev[:3]) / 3.0
                dominant_color = _dominant_color_name(mean_rgb)
                quality = "poor" if (width < 120 or height < 120 or stddev_rgb < 8.0) else ("fair" if width < 320 else "good")

                out_buf = io.BytesIO()
                rgb_img.save(out_buf, format="JPEG", quality=JPEG_QUALITY_PRIMARY, optimize=True)
                compressed = out_buf.getvalue()

                # Keep base64 blob safely below Firestore's 1 MiB document size cap.
                if len(compressed) > FIRESTORE_BLOB_TARGET_BYTES:
                    rgb_img.thumbnail((COMPACT_IMAGE_EDGE_PX, COMPACT_IMAGE_EDGE_PX), Image.Resampling.LANCZOS)
                    out_buf = io.BytesIO()
                    rgb_img.save(out_buf, format="JPEG", quality=JPEG_QUALITY_COMPACT, optimize=True)
                    compressed = out_buf.getvalue()
        except ValidationAppError:
            raise
        except Exception as exc:
            raise ValidationAppError("Uploaded file is not a valid image.") from exc

        image_hash = hashlib.sha256(compressed).hexdigest()
        meta: Dict[str, object] = {
            "width": width,
            "height": height,
            "dominant_color": dominant_color,
            "quality": quality,
            "image_hash": image_hash,
        }
        return compressed, image_hash, meta

    def save_image(self, raw_bytes: bytes, content_type: Optional[str]) -> Dict[str, object]:
        """Save compressed image locally, to Firebase Storage (if configured), and to repository blobs."""
        compressed, image_hash, meta = self.validate_and_compress(raw_bytes, content_type)
        image_id = f"{new_id('img')}.jpg"

        target = self._upload_dir / image_id
        target.write_bytes(compressed)

        try:
            bucket = self._get_firebase_bucket()
            if bucket is not None:
                # Skip legacy ACL make_public() so Uniform Bucket-Level Access buckets stay compatible.
                bucket.blob(f"items/{image_id}").upload_from_string(compressed, content_type="image/jpeg")
        except Exception as exc:
            logger.warning("Firebase Storage upload skipped for %s: %s", image_id, exc)

        if len(compressed) <= FIRESTORE_BLOB_HARD_LIMIT_BYTES:
            try:
                get_db().save_image_blob(image_id, base64.b64encode(compressed).decode("ascii"))
            except Exception as exc:
                logger.warning("Repository image blob save failed for %s: %s", image_id, exc)

        return {
            "image_id": image_id,
            "image_url": f"/api/reports/images/{image_id}",
            "image_hash": image_hash,
            "meta": meta,
        }

    def get_image_bytes(self, image_id: str) -> Optional[bytes]:
        """Fetch image bytes safely from local cache, Firebase Storage, or repository blob storage."""
        safe_name = Path(image_id).name
        if safe_name != image_id or ".." in image_id:
            return None
        target = self._upload_dir / safe_name
        if target.exists():
            return target.read_bytes()

        try:
            bucket = self._get_firebase_bucket()
            if bucket is not None:
                blob = bucket.blob(f"items/{safe_name}")
                if blob.exists():
                    data = blob.download_as_bytes()
                    target.write_bytes(data)
                    return data
        except Exception as exc:
            logger.warning("Firebase Storage download failed for %s: %s", safe_name, exc)

        try:
            data_b64 = get_db().get_image_blob(safe_name)
            if data_b64:
                data = base64.b64decode(data_b64)
                target.write_bytes(data)
                return data
        except Exception as exc:
            logger.warning("Repository image blob read failed for %s: %s", safe_name, exc)
        return None


_storage_instance: Optional[StorageService] = None


def get_storage() -> StorageService:
    """Return the singleton StorageService instance."""
    global _storage_instance
    if _storage_instance is None:
        _storage_instance = StorageService()
    return _storage_instance
