"""Safe image uploads: size limit, real image check, then re-encode.

Re-encoding removes anything hidden in the file and also the photo's GPS data.
"""
import io
import uuid
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from app import ROOT
from app.core.config import get_settings
from app.core.errors import AppError

UPLOAD_DIR = ROOT / "backend" / "uploads"
Image.MAX_IMAGE_PIXELS = 40_000_000  # refuse "decompression bomb" images


def save_image(data: bytes) -> str:
    limit = get_settings().max_upload_mb
    if len(data) > limit * 1024 * 1024:
        raise AppError("image_too_large", f"The image must be smaller than {limit} MB.", 413)
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in ("JPEG", "PNG", "WEBP"):
                raise AppError("bad_image", "Upload a JPG, PNG or WebP image.", 415)
            clean = ImageOps.exif_transpose(image).convert("RGB")
            clean.thumbnail((1600, 1600))
            name = f"{uuid.uuid4().hex}.jpg"
            UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
            clean.save(UPLOAD_DIR / name, "JPEG", quality=82)
            return name
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise AppError("bad_image", "Upload a JPG, PNG or WebP image.", 415) from exc


def image_path(name: str) -> Path:
    if len(name) != 36 or not name.endswith(".jpg") or not name[:32].isalnum():
        raise AppError("not_found", "Image was not found.", 404)
    path = UPLOAD_DIR / name
    if not path.is_file():
        raise AppError("not_found", "Image was not found.", 404)
    return path
