"""Image validation, compression, perceptual color inspection, and Firebase Storage / Firestore / local store."""

import base64
import hashlib
import io
from pathlib import Path
from typing import Dict, Optional, Tuple

from PIL import Image, ImageStat

from app.config import get_settings
from app.core.exceptions import ValidationAppError
from app.services.database import get_db, new_id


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
    """Handles image upload validation, Pillow compression, and storage."""

    def __init__(self, upload_dir: Optional[str] = None) -> None:
        self._settings = get_settings()
        self._upload_dir = Path(upload_dir or self._settings.upload_dir)
        self._upload_dir.mkdir(parents=True, exist_ok=True)

    def validate_and_compress(self, raw_bytes: bytes, content_type: Optional[str]) -> Tuple[bytes, str, Dict[str, object]]:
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
                img_format = (img.format or "").upper()
                if img_format not in ("JPEG", "PNG", "WEBP"):
                    raise ValidationAppError("Invalid image file format. Allowed: JPEG, PNG, WebP.")

                width, height = img.size
                rgb_img = img.convert("RGB")
                # Resize large images to max 1280px edge for efficient Gemini & storage usage
                rgb_img.thumbnail((1280, 1280), Image.Resampling.LANCZOS)

                stat = ImageStat.Stat(rgb_img)
                mean_rgb = (stat.mean[0], stat.mean[1], stat.mean[2])
                stddev_rgb = sum(stat.stddev[:3]) / 3.0
                dominant_color = _dominant_color_name(mean_rgb)
                quality = "poor" if (width < 120 or height < 120 or stddev_rgb < 8.0) else ("fair" if width < 320 else "good")

                out_buf = io.BytesIO()
                rgb_img.save(out_buf, format="JPEG", quality=84, optimize=True)
                compressed = out_buf.getvalue()
                # Ensure payload stays compact enough (< 650 KB) for Firestore document persistence
                if len(compressed) > 650_000:
                    rgb_img.thumbnail((960, 960), Image.Resampling.LANCZOS)
                    out_buf = io.BytesIO()
                    rgb_img.save(out_buf, format="JPEG", quality=74, optimize=True)
                    compressed = out_buf.getvalue()
        except ValidationAppError:
            raise
        except Exception as exc:
            raise ValidationAppError("Uploaded file is not a valid image.") from exc

        image_hash = hashlib.sha256(compressed).hexdigest()
        meta = {
            "width": width,
            "height": height,
            "dominant_color": dominant_color,
            "quality": quality,
            "image_hash": image_hash,
        }
        return compressed, image_hash, meta

    def save_image(self, raw_bytes: bytes, content_type: Optional[str]) -> Dict[str, object]:
        compressed, image_hash, meta = self.validate_and_compress(raw_bytes, content_type)
        image_id = f"{new_id('img')}.jpg"

        # Always keep a local copy for fast Gemini multimodal reads on this instance
        target = self._upload_dir / image_id
        target.write_bytes(compressed)

        if self._settings.firebase_enabled and self._settings.firebase_storage_bucket:
            try:
                from firebase_admin import storage as fb_storage
                from app.core.security import _get_firebase_auth

                _get_firebase_auth()
                bucket = fb_storage.bucket(self._settings.firebase_storage_bucket)
                blob = bucket.blob(f"items/{image_id}")
                blob.upload_from_string(compressed, content_type="image/jpeg")
            except Exception:
                pass

        # Persist compact JPEG bytes in Firestore so images survive container restarts without Firebase Blaze Storage
        db = get_db()
        if db._firestore_client is not None and len(compressed) <= 700_000:
            try:
                db._fs_set(
                    "image_blobs",
                    image_id,
                    {
                        "data_b64": base64.b64encode(compressed).decode("ascii"),
                        "content_type": "image/jpeg",
                    },
                )
            except Exception:
                pass

        return {
            "image_id": image_id,
            "image_url": f"/api/reports/images/{image_id}",
            "image_hash": image_hash,
            "meta": meta,
        }

    def get_image_bytes(self, image_id: str) -> Optional[bytes]:
        # Prevent path traversal
        safe_name = Path(image_id).name
        if safe_name != image_id or ".." in image_id:
            return None
        target = self._upload_dir / safe_name
        if target.exists():
            return target.read_bytes()

        if self._settings.firebase_enabled and self._settings.firebase_storage_bucket:
            try:
                from firebase_admin import storage as fb_storage
                from app.core.security import _get_firebase_auth

                _get_firebase_auth()
                bucket = fb_storage.bucket(self._settings.firebase_storage_bucket)
                blob = bucket.blob(f"items/{safe_name}")
                if blob.exists():
                    data = blob.download_as_bytes()
                    target.write_bytes(data)
                    return data
            except Exception:
                pass

        db = get_db()
        if db._firestore_client is not None:
            try:
                doc = db._fs_get("image_blobs", safe_name)
                if doc and doc.get("data_b64"):
                    data = base64.b64decode(doc["data_b64"])
                    target.write_bytes(data)
                    return data
            except Exception:
                return None
        return None


_storage_instance: Optional[StorageService] = None


def get_storage() -> StorageService:
    global _storage_instance
    if _storage_instance is None:
        _storage_instance = StorageService()
    return _storage_instance
