"""Convert Word/PDF/image content into a formatted exam-style Word document."""

from __future__ import annotations

import io
import re
from pathlib import Path

import fitz
from docx import Document
from docx.enum.text import WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt
from docx.text.paragraph import Paragraph

from app.ocr import IMAGE_SUFFIXES, extract_text_from_image
from app.settings import FormatSettings

PAGE_WIDTH = Cm(21.0)
PAGE_HEIGHT = Cm(29.7)

QUESTION_PATTERNS = (
    re.compile(
        r"^(?P<prefix>Question\s+(?P<num>\d+))[\.\):]?\s*(?P<rest>.*)$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?P<prefix>C[âa]u\s*(?P<num>\d+))[\.\):]?\s*(?P<rest>.*)$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?P<prefix>(?P<num>\d+))[\.\):]\s*(?P<rest>.*)$",
    ),
)

ANSWER_TOKEN = re.compile(
    r"(?P<label>[ABCD])\s*[\.\):]\s*(?P<text>.*?)(?=(?:\s+[ABCD]\s*[\.\):])|$)",
    re.IGNORECASE,
)

ANSWER_LINE_START = re.compile(
    r"^([ABCD])\s*[\.\):]\s*(.+)$",
    re.IGNORECASE,
)


def extract_text_from_pdf(data: bytes) -> list[str]:
    doc = fitz.open(stream=data, filetype="pdf")
    lines: list[str] = []
    try:
        for page in doc:
            text = page.get_text("text")
            for raw_line in text.splitlines():
                line = raw_line.strip()
                if line:
                    lines.append(line)
    finally:
        doc.close()
    return lines


def extract_text_from_docx(data: bytes) -> list[str]:
    doc = Document(io.BytesIO(data))
    lines: list[str] = []
    for paragraph in doc.paragraphs:
        text = paragraph.text.strip()
        if text:
            lines.append(text)
    return lines


def extract_lines(path: Path, data: bytes) -> list[str]:
    suffix = path.suffix.lower()
    if suffix in IMAGE_SUFFIXES:
        return extract_text_from_image(data)
    if suffix == ".pdf":
        return extract_text_from_pdf(data)
    if suffix in {".docx", ".doc"}:
        if suffix == ".doc":
            raise ValueError("File .doc cũ không được hỗ trợ. Vui lòng lưu lại thành .docx.")
        return extract_text_from_docx(data)
    raise ValueError("Chỉ hỗ trợ file .docx, .pdf hoặc ảnh (.jpg, .png, .webp…).")


def _tab_stops(settings: FormatSettings) -> list[Inches]:
    return [
        Inches(settings.tab_a_in),
        Inches(settings.tab_b_in),
        Inches(settings.tab_c_in),
        Inches(settings.tab_d_in),
    ]


def _configure_document(doc: Document, settings: FormatSettings) -> None:
    margin = Cm(settings.margin_cm)
    section = doc.sections[0]
    section.page_width = PAGE_WIDTH
    section.page_height = PAGE_HEIGHT
    section.top_margin = margin
    section.bottom_margin = margin
    section.left_margin = margin
    section.right_margin = margin

    normal = doc.styles["Normal"]
    normal.font.name = settings.font_name
    normal.font.size = Pt(settings.font_size_pt)
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE

    doc_settings = doc.settings.element
    default_tab = doc_settings.find(qn("w:defaultTabStop"))
    if default_tab is None:
        default_tab = OxmlElement("w:defaultTabStop")
        doc_settings.append(default_tab)
    default_tab.set(qn("w:val"), "7200")


def _configure_paragraph(
    paragraph: Paragraph,
    settings: FormatSettings,
    *,
    with_answer_tabs: bool = False,
) -> None:
    fmt = paragraph.paragraph_format
    fmt.line_spacing_rule = WD_LINE_SPACING.SINGLE
    fmt.line_spacing = settings.line_spacing
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(0)
    fmt.left_indent = Pt(0)
    fmt.first_line_indent = Pt(0)
    fmt.tab_stops.clear_all()
    if with_answer_tabs:
        for position in _tab_stops(settings):
            fmt.tab_stops.add_tab_stop(position, WD_TAB_ALIGNMENT.LEFT)


def _add_run(paragraph: Paragraph, text: str, settings: FormatSettings, *, bold: bool = False) -> None:
    run = paragraph.add_run(text)
    run.font.name = settings.font_name
    run.font.size = Pt(settings.font_size_pt)
    run.bold = bold
    r_pr = run._element.get_or_add_rPr()
    r_fonts = r_pr.get_or_add_rFonts()
    r_fonts.set(qn("w:ascii"), settings.font_name)
    r_fonts.set(qn("w:hAnsi"), settings.font_name)
    r_fonts.set(qn("w:eastAsia"), settings.font_name)


def _parse_question(line: str) -> tuple[str, str] | None:
    for pattern in QUESTION_PATTERNS:
        match = pattern.match(line)
        if not match:
            continue
        prefix = match.group("prefix").strip()
        if not prefix.endswith((".", ":", ")")):
            prefix = f"{prefix}."
        rest = match.group("rest").strip()
        return prefix, rest
    return None


def _parse_answers(text: str) -> list[tuple[str, str]]:
    if not text.strip():
        return []
    answers: list[tuple[str, str]] = []
    seen: set[str] = set()
    for match in ANSWER_TOKEN.finditer(text):
        label = match.group("label").upper()
        if label in seen:
            continue
        seen.add(label)
        answers.append((label, match.group("text").strip()))
    return answers


def _add_question_paragraph(doc: Document, prefix: str, rest: str, settings: FormatSettings) -> None:
    paragraph = doc.add_paragraph()
    _configure_paragraph(paragraph, settings)
    _add_run(paragraph, prefix if prefix.endswith(" ") else f"{prefix} ", settings, bold=True)
    if rest:
        _add_run(paragraph, rest, settings)


def _add_answer_line(doc: Document, answers: list[tuple[str, str]], settings: FormatSettings) -> None:
    ordered = sorted(answers, key=lambda item: item[0])
    paragraph = doc.add_paragraph()
    _configure_paragraph(paragraph, settings, with_answer_tabs=True)

    for label, text in ordered:
        paragraph.add_run("\t")
        _add_run(paragraph, f"{label}.", settings, bold=True)
        if text:
            _add_run(paragraph, f" {text}", settings)


def _add_plain_paragraph(doc: Document, text: str, settings: FormatSettings) -> None:
    paragraph = doc.add_paragraph()
    _configure_paragraph(paragraph, settings)
    _add_run(paragraph, text, settings)


def _flush_answers(doc: Document, pending: dict[str, str], settings: FormatSettings) -> None:
    if not pending:
        return
    answers = [(label, pending[label]) for label in sorted(pending)]
    _add_answer_line(doc, answers, settings)
    pending.clear()


def _is_answer_fragment(line: str) -> bool:
    return bool(ANSWER_LINE_START.match(line) or _parse_answers(line))


def build_formatted_document(lines: list[str], settings: FormatSettings) -> Document:
    doc = Document()
    _configure_document(doc, settings)

    pending_answers: dict[str, str] = {}
    index = 0

    while index < len(lines):
        line = lines[index].strip()
        if not line:
            index += 1
            continue

        question = _parse_question(line)
        if question:
            _flush_answers(doc, pending_answers, settings)
            prefix, rest = question
            inline_answers = _parse_answers(rest)
            if inline_answers:
                question_text = rest
                for label, _ in inline_answers:
                    pos = re.search(rf"\b{label}\s*[\.\):]", question_text, re.IGNORECASE)
                    if pos:
                        question_text = question_text[: pos.start()].strip()
                        break
                _add_question_paragraph(doc, prefix, question_text, settings)
                for label, text in inline_answers:
                    pending_answers[label] = text
                if len(pending_answers) >= 2:
                    _flush_answers(doc, pending_answers, settings)
            else:
                _add_question_paragraph(doc, prefix, rest, settings)
            index += 1
            continue

        answers_in_line = _parse_answers(line)
        if answers_in_line:
            for label, text in answers_in_line:
                pending_answers[label] = text
            if len(pending_answers) >= 4:
                _flush_answers(doc, pending_answers, settings)
            index += 1
            continue

        if pending_answers and not _is_answer_fragment(line):
            _flush_answers(doc, pending_answers, settings)

        _add_plain_paragraph(doc, line, settings)
        index += 1

    _flush_answers(doc, pending_answers, settings)
    return doc


def format_file(path: Path, data: bytes, settings: FormatSettings | None = None) -> bytes:
    cfg = settings or FormatSettings()
    lines = extract_lines(path, data)
    if not lines:
        if path.suffix.lower() == ".pdf":
            raise ValueError(
                "PDF không có text để đọc (có thể là file scan/ảnh). "
                "Hãy chụp ảnh hoặc chuyển sang .docx trước."
            )
        if path.suffix.lower() in IMAGE_SUFFIXES:
            raise ValueError(
                "Không đọc được chữ từ ảnh. Kiểm tra chất lượng ảnh hoặc cài Tesseract OCR."
            )
        raise ValueError("Không đọc được nội dung từ file đã upload.")
    doc = build_formatted_document(lines, cfg)
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
