"""Convert Word/PDF content into a standardized exam-style Word document."""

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

FONT_NAME = "Tahoma"
FONT_SIZE = Pt(11)
NARROW_MARGIN = Cm(1.27)
PAGE_WIDTH = Cm(21.0)
PAGE_HEIGHT = Cm(29.7)

# Tab positions on Word ruler (inches): A=0.5, B=2, C=3.5, D=5
ANSWER_TAB_STOPS = [Inches(0.5), Inches(2.0), Inches(3.5), Inches(5.0)]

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
    if suffix == ".pdf":
        return extract_text_from_pdf(data)
    if suffix in {".docx", ".doc"}:
        if suffix == ".doc":
            raise ValueError("File .doc cũ không được hỗ trợ. Vui lòng lưu lại thành .docx.")
        return extract_text_from_docx(data)
    raise ValueError("Chỉ hỗ trợ file .docx hoặc .pdf.")


def _configure_document(doc: Document) -> None:
    section = doc.sections[0]
    section.page_width = PAGE_WIDTH
    section.page_height = PAGE_HEIGHT
    section.top_margin = NARROW_MARGIN
    section.bottom_margin = NARROW_MARGIN
    section.left_margin = NARROW_MARGIN
    section.right_margin = NARROW_MARGIN

    normal = doc.styles["Normal"]
    normal.font.name = FONT_NAME
    normal.font.size = FONT_SIZE
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE

    # Prevent Word from inserting default tab stops every 0.5"
    settings = doc.settings.element
    default_tab = settings.find(qn("w:defaultTabStop"))
    if default_tab is None:
        default_tab = OxmlElement("w:defaultTabStop")
        settings.append(default_tab)
    default_tab.set(qn("w:val"), "7200")


def _configure_paragraph(paragraph: Paragraph, *, with_answer_tabs: bool = False) -> None:
    fmt = paragraph.paragraph_format
    fmt.line_spacing_rule = WD_LINE_SPACING.SINGLE
    fmt.line_spacing = 1.0
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(0)
    fmt.left_indent = Pt(0)
    fmt.first_line_indent = Pt(0)
    fmt.tab_stops.clear_all()
    if with_answer_tabs:
        for position in ANSWER_TAB_STOPS:
            fmt.tab_stops.add_tab_stop(position, WD_TAB_ALIGNMENT.LEFT)


def _add_run(paragraph: Paragraph, text: str, *, bold: bool = False) -> None:
    run = paragraph.add_run(text)
    run.font.name = FONT_NAME
    run.font.size = FONT_SIZE
    run.bold = bold
    r_pr = run._element.get_or_add_rPr()
    r_fonts = r_pr.get_or_add_rFonts()
    r_fonts.set(qn("w:ascii"), FONT_NAME)
    r_fonts.set(qn("w:hAnsi"), FONT_NAME)
    r_fonts.set(qn("w:eastAsia"), FONT_NAME)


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


def _add_question_paragraph(doc: Document, prefix: str, rest: str) -> None:
    paragraph = doc.add_paragraph()
    _configure_paragraph(paragraph)
    _add_run(paragraph, prefix if prefix.endswith(" ") else f"{prefix} ", bold=True)
    if rest:
        _add_run(paragraph, rest)


def _add_answer_line(doc: Document, answers: list[tuple[str, str]]) -> None:
    ordered = sorted(answers, key=lambda item: item[0])
    paragraph = doc.add_paragraph()
    _configure_paragraph(paragraph, with_answer_tabs=True)

    for index, (label, text) in enumerate(ordered):
        paragraph.add_run("\t")
        _add_run(paragraph, f"{label}.", bold=True)
        if text:
            _add_run(paragraph, f" {text}")


def _add_plain_paragraph(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph()
    _configure_paragraph(paragraph)
    _add_run(paragraph, text)


def _flush_answers(doc: Document, pending: dict[str, str]) -> None:
    if not pending:
        return
    answers = [(label, pending[label]) for label in sorted(pending)]
    _add_answer_line(doc, answers)
    pending.clear()


def _is_answer_fragment(line: str) -> bool:
    return bool(ANSWER_LINE_START.match(line) or _parse_answers(line))


def build_formatted_document(lines: list[str]) -> Document:
    doc = Document()
    _configure_document(doc)

    pending_answers: dict[str, str] = {}
    index = 0

    while index < len(lines):
        line = lines[index].strip()
        if not line:
            index += 1
            continue

        question = _parse_question(line)
        if question:
            _flush_answers(doc, pending_answers)
            prefix, rest = question
            inline_answers = _parse_answers(rest)
            if inline_answers:
                question_text = rest
                for label, _ in inline_answers:
                    token = f"{label}."
                    pos = re.search(rf"\b{label}\s*[\.\):]", question_text, re.IGNORECASE)
                    if pos:
                        question_text = question_text[: pos.start()].strip()
                        break
                _add_question_paragraph(doc, prefix, question_text)
                for label, text in inline_answers:
                    pending_answers[label] = text
                if len(pending_answers) >= 2:
                    _flush_answers(doc, pending_answers)
            else:
                _add_question_paragraph(doc, prefix, rest)
            index += 1
            continue

        answers_in_line = _parse_answers(line)
        if answers_in_line:
            for label, text in answers_in_line:
                pending_answers[label] = text
            if len(pending_answers) >= 4:
                _flush_answers(doc, pending_answers)
            index += 1
            continue

        if pending_answers and not _is_answer_fragment(line):
            _flush_answers(doc, pending_answers)

        _add_plain_paragraph(doc, line)
        index += 1

    _flush_answers(doc, pending_answers)
    return doc


def format_file(path: Path, data: bytes) -> bytes:
    lines = extract_lines(path, data)
    if not lines:
        if path.suffix.lower() == ".pdf":
            raise ValueError(
                "PDF không có text để đọc (có thể là file scan/ảnh). "
                "Hãy dùng OCR hoặc chuyển sang file Word (.docx) trước."
            )
        raise ValueError("Không đọc được nội dung từ file đã upload.")
    doc = build_formatted_document(lines)
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
