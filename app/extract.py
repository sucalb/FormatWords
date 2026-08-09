"""Read .docx / .pdf / images into styled lines of text."""

from __future__ import annotations

import io
from pathlib import Path
from typing import List, Tuple

import fitz
from docx import Document
from docx.oxml.ns import qn
from PIL import Image

from app.ocr import IMAGE_SUFFIXES, ocr_image
from app.richtext import RichText, Span, plain, squeeze_spaces, strip_rich

# PyMuPDF span flags
PDF_FLAG_ITALIC = 1 << 1
PDF_FLAG_BOLD = 1 << 4

# Below this many characters per page a PDF is treated as a scan and sent to OCR.
SCAN_TEXT_THRESHOLD = 40
OCR_RENDER_DPI = 300


def _run_underlined(run) -> bool:
    # python-docx returns None (inherit), True, or a WD_UNDERLINE member.
    return bool(run.underline)


def _paragraph_to_rich(paragraph) -> RichText:
    spans: RichText = []
    for run in paragraph.runs:
        if not run.text:
            continue
        spans.append(
            Span(
                run.text,
                bold=bool(run.bold),
                italic=bool(run.italic),
                underline=_run_underlined(run),
            )
        )
    return strip_rich(squeeze_spaces(spans))


def lines_from_docx(data: bytes) -> List[RichText]:
    """Walk the document body in order so text inside tables keeps its place."""
    document = Document(io.BytesIO(data))
    body = document.element.body
    paragraph_map = {p._element: p for p in document.paragraphs}
    table_map = {t._element: t for t in document.tables}

    lines: List[RichText] = []

    def collect_paragraph(element) -> None:
        paragraph = paragraph_map.get(element)
        if paragraph is None:
            return
        spans = _paragraph_to_rich(paragraph)
        if spans:
            lines.append(spans)

    for child in body.iterchildren():
        if child.tag == qn("w:p"):
            collect_paragraph(child)
        elif child.tag == qn("w:tbl"):
            table = table_map.get(child)
            if table is None:
                continue
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        spans = _paragraph_to_rich(paragraph)
                        if spans:
                            lines.append(spans)
    return lines


def _pdf_line_to_rich(line: dict) -> RichText:
    spans: RichText = []
    for span in line.get("spans", []):
        text = span.get("text", "")
        if not text:
            continue
        flags = int(span.get("flags", 0))
        font = str(span.get("font", "")).lower()
        bold = bool(flags & PDF_FLAG_BOLD) or "bold" in font or "black" in font
        italic = bool(flags & PDF_FLAG_ITALIC) or "italic" in font or "oblique" in font
        spans.append(Span(text, bold=bold, italic=italic))
    return strip_rich(squeeze_spaces(spans))


def lines_from_pdf(data: bytes) -> Tuple[List[RichText], bool]:
    """Return (lines, used_ocr). Falls back to OCR when the PDF has no text layer."""
    document = fitz.open(stream=data, filetype="pdf")
    try:
        lines: List[RichText] = []
        char_count = 0
        for page in document:
            page_dict = page.get_text("dict")
            for block in page_dict.get("blocks", []):
                for line in block.get("lines", []):
                    spans = _pdf_line_to_rich(line)
                    if spans:
                        lines.append(spans)
                        char_count += len(plain(spans))

        if char_count >= SCAN_TEXT_THRESHOLD * document.page_count:
            return lines, False

        # No usable text layer — render each page and OCR it.
        ocr_lines: List[RichText] = []
        zoom = OCR_RENDER_DPI / 72
        for page in document:
            pixmap = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
            image = Image.open(io.BytesIO(pixmap.tobytes("png")))
            for text in ocr_image(image):
                ocr_lines.append([Span(text)])
        return ocr_lines, True
    finally:
        document.close()


def lines_from_image(data: bytes) -> List[RichText]:
    return [[Span(text)] for text in ocr_image(Image.open(io.BytesIO(data)))]


def extract_lines(path: Path, data: bytes) -> Tuple[List[RichText], bool]:
    """Return (lines, used_ocr) for any supported file type."""
    suffix = path.suffix.lower()

    if suffix in IMAGE_SUFFIXES:
        lines = lines_from_image(data)
        if not lines:
            raise ValueError(
                "Không đọc được chữ từ ảnh. Hãy dùng ảnh rõ nét, đủ sáng, chữ không bị mờ."
            )
        return lines, True

    if suffix == ".pdf":
        lines, used_ocr = lines_from_pdf(data)
        if not lines:
            raise ValueError(
                "PDF không có text và OCR cũng không đọc được chữ. "
                "Hãy kiểm tra chất lượng bản scan."
            )
        return lines, used_ocr

    if suffix == ".doc":
        raise ValueError(
            "File .doc cũ không được hỗ trợ. Mở bằng Word rồi chọn Save As → .docx."
        )

    if suffix == ".docx":
        lines = lines_from_docx(data)
        if not lines:
            raise ValueError("File Word không có nội dung text nào để đọc.")
        return lines, False

    raise ValueError("Chỉ hỗ trợ file .docx, .pdf hoặc ảnh (.jpg, .png, .webp…).")
