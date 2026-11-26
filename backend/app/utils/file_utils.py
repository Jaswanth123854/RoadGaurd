import io
import re
from pathlib import Path
from typing import Tuple

import numpy as np
from fastapi import HTTPException, status
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import ALLOWED_IMAGE_EXTENSIONS, settings


def sanitize_filename(filename: str | None) -> str:
    """Sanitize an uploaded filename to prevent path traversal and unsafe characters."""
    if not filename:
        return "road_image.jpg"
    base_name = Path(filename).name
    stem = Path(base_name).stem
    ext = Path(base_name).suffix.lower()

    safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._-")
    if not safe_stem:
        safe_stem = "road_image"
    safe_stem = safe_stem[:100]

    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        ext = ".jpg"
    return f"{safe_stem}{ext}"


def validate_safe_storage_filename(filename: str) -> str:
    """Ensure a filename requested via API contains no path traversal."""
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image filename.",
        )
    if not re.match(r"^[A-Za-z0-9._-]+$", filename):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename contains invalid characters.",
        )
    return filename


def validate_and_decode_image(
    file_bytes: bytes,
    filename: str | None,
    content_type: str | None = None,
) -> Tuple[np.ndarray, Image.Image, int, int, str]:
    """Validate file size, extension, integrity, and dimensions, returning RGB numpy array and PIL image."""
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if len(file_bytes) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    raw_ext = Path(filename or "").suffix.lower()
    if raw_ext and raw_ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension '{raw_ext}'. Allowed: JPG, JPEG, PNG, WEBP.",
        )

    if content_type and not content_type.startswith("image/"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid content type '{content_type}'. Please upload a valid image.",
        )

    try:
        with Image.open(io.BytesIO(file_bytes)) as img_check:
            img_check.verify()
        with Image.open(io.BytesIO(file_bytes)) as img_opened:
            pil_image = ImageOps.exif_transpose(img_opened).convert("RGB")
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is corrupted or is not a valid image.",
        ) from exc

    width, height = pil_image.size
    if width < settings.MIN_IMAGE_WIDTH or height < settings.MIN_IMAGE_HEIGHT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Image resolution ({width}x{height}) is too small. "
                f"Minimum required is {settings.MIN_IMAGE_WIDTH}x{settings.MIN_IMAGE_HEIGHT} pixels."
            ),
        )

    if width > settings.MAX_IMAGE_WIDTH or height > settings.MAX_IMAGE_HEIGHT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Image resolution ({width}x{height}) exceeds maximum allowed "
                f"{settings.MAX_IMAGE_WIDTH}x{settings.MAX_IMAGE_HEIGHT} pixels."
            ),
        )

    rgb_array = np.array(pil_image, dtype=np.uint8)
    safe_name = sanitize_filename(filename)
    return rgb_array, pil_image, width, height, safe_name
