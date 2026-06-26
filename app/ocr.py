"""OCR text extraction from exam images."""

from __future__ import annotations

import io
import shutil
from pathlib import Path

import pytesseract
from PIL import Image, ImageOps

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}

TESSERACT_PATHS = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
)


def _ensure_tesseract() -> None:
    if shutil.which("tesseract"):
        return
    for path in TESSERACT_PATHS:
        if Path(path).exists():
            pytesseract.pytesseract.tesseract_cmd = path
            return
    raise ValueError(
        "Chưa cài Tesseract OCR trên máy. "
        "Tải và cài tại https://github.com/UB-Mannheim/tesseract/wiki — "
        "chọn thêm gói ngôn ngữ Vietnamese và English."
    )


def extract_text_from_image(data: bytes) -> list[str]:
    _ensure_tesseract()
    image = Image.open(io.BytesIO(data))
    image = ImageOps.exif_transpose(image)
    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")

    text = pytesseract.image_to_string(image, lang="vie+eng")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        raise ValueError(
            "Không đọc được chữ từ ảnh. Hãy dùng ảnh rõ nét, đủ sáng, chữ không bị mờ."
        )
    return lines
