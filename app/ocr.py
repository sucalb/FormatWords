"""OCR text extraction from exam images."""

from __future__ import annotations

import io
import shutil
from pathlib import Path
from typing import Dict, List, Optional

import pytesseract
from PIL import Image, ImageFilter, ImageOps

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}

TESSERACT_PATHS = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    "/opt/homebrew/bin/tesseract",
    "/usr/local/bin/tesseract",
    "/usr/bin/tesseract",
)

INSTALL_HINT = (
    "Chưa cài Tesseract OCR trên máy. Windows: tải tại "
    "https://github.com/UB-Mannheim/tesseract/wiki (tick Vietnamese + English). "
    "macOS: brew install tesseract tesseract-lang. "
    "Linux: sudo apt install tesseract-ocr tesseract-ocr-vie"
)

# Minimum pixel height that keeps Tesseract accurate on phone photos of exams.
MIN_OCR_HEIGHT = 1400


def _locate_tesseract() -> Optional[str]:
    found = shutil.which("tesseract")
    if found:
        return found
    for path in TESSERACT_PATHS:
        if Path(path).exists():
            pytesseract.pytesseract.tesseract_cmd = path
            return path
    return None


def _ensure_tesseract() -> None:
    if _locate_tesseract() is None:
        raise ValueError(INSTALL_HINT)


def available_languages() -> List[str]:
    try:
        return list(pytesseract.get_languages(config=""))
    except Exception:
        return []


def ocr_status() -> Dict[str, object]:
    """Health check so the UI can warn before the user uploads anything."""
    path = _locate_tesseract()
    if path is None:
        return {"available": False, "message": INSTALL_HINT, "languages": []}

    languages = available_languages()
    missing = [lang for lang in ("vie", "eng") if lang not in languages]
    message = "Tesseract OCR sẵn sàng."
    if missing:
        message = (
            "Tesseract đã cài nhưng thiếu gói ngôn ngữ: "
            + ", ".join(missing)
            + ". OCR vẫn chạy nhưng độ chính xác sẽ thấp hơn."
        )
    return {
        "available": True,
        "path": path,
        "languages": languages,
        "missing": missing,
        "message": message,
    }


def _ocr_language() -> str:
    languages = available_languages()
    wanted = [lang for lang in ("vie", "eng") if lang in languages]
    return "+".join(wanted) if wanted else "eng"


def preprocess(image: Image.Image) -> Image.Image:
    """Deskew-free cleanup that measurably helps photos: grayscale, upscale, sharpen."""
    image = ImageOps.exif_transpose(image)
    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    image = ImageOps.grayscale(image)
    image = ImageOps.autocontrast(image, cutoff=1)

    if image.height < MIN_OCR_HEIGHT:
        scale = min(3.0, MIN_OCR_HEIGHT / max(1, image.height))
        new_size = (int(image.width * scale), int(image.height * scale))
        image = image.resize(new_size, Image.LANCZOS)

    return image.filter(ImageFilter.SHARPEN)


def ocr_image(image: Image.Image) -> List[str]:
    _ensure_tesseract()
    text = pytesseract.image_to_string(preprocess(image), lang=_ocr_language())
    return [line.strip() for line in text.splitlines() if line.strip()]


def extract_text_from_image(data: bytes) -> List[str]:
    lines = ocr_image(Image.open(io.BytesIO(data)))
    if not lines:
        raise ValueError(
            "Không đọc được chữ từ ảnh. Hãy dùng ảnh rõ nét, đủ sáng, chữ không bị mờ."
        )
    return lines
