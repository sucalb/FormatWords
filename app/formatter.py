"""Render a parsed exam into a formatted Word document."""

from __future__ import annotations

import io
from typing import List, Optional, Sequence, Tuple

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt
from docx.text.paragraph import Paragraph

from app.parser import Answer, Block
from app.richtext import Span, plain
from app.settings import FormatSettings

ALIGNMENT_MAP = {
    "left": WD_ALIGN_PARAGRAPH.LEFT,
    "center": WD_ALIGN_PARAGRAPH.CENTER,
    "right": WD_ALIGN_PARAGRAPH.RIGHT,
    "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
}

# Average glyph width as a fraction of point size, used to pick a column count.
CHAR_WIDTH_RATIO = 0.52
AUTO_LEFT_OFFSET_IN = 0.35


def answer_label_text(label: str, style: str) -> str:
    if style == "paren":
        return "{})".format(label)
    if style == "bracket":
        return "({})".format(label)
    return "{}.".format(label)


def _configure_document(doc: Document, settings: FormatSettings) -> None:
    width_cm, height_cm = settings.page_dimensions
    section = doc.sections[0]
    if settings.orientation == "landscape":
        section.orientation = WD_ORIENT.LANDSCAPE
    section.page_width = Cm(width_cm)
    section.page_height = Cm(height_cm)
    section.top_margin = Cm(settings.margin_top_cm)
    section.bottom_margin = Cm(settings.margin_bottom_cm)
    section.left_margin = Cm(settings.margin_left_cm)
    section.right_margin = Cm(settings.margin_right_cm)

    normal = doc.styles["Normal"]
    normal.font.name = settings.font_name
    normal.font.size = Pt(settings.font_size_pt)
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    r_fonts = normal.element.get_or_add_rPr().get_or_add_rFonts()
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        r_fonts.set(qn(attr), settings.font_name)

    doc_settings = doc.settings.element
    default_tab = doc_settings.find(qn("w:defaultTabStop"))
    if default_tab is None:
        default_tab = OxmlElement("w:defaultTabStop")
        doc_settings.append(default_tab)
    default_tab.set(qn("w:val"), "720")


def _configure_paragraph(
    paragraph: Paragraph,
    settings: FormatSettings,
    *,
    alignment: str = "left",
    indent_cm: float = 0.0,
    first_line_cm: float = 0.0,
    tab_positions: Optional[Sequence[float]] = None,
    space_after_pt: Optional[float] = None,
) -> None:
    fmt = paragraph.paragraph_format
    fmt.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    fmt.line_spacing = settings.line_spacing
    fmt.space_before = Pt(settings.space_before_pt)
    fmt.space_after = Pt(settings.space_after_pt if space_after_pt is None else space_after_pt)
    fmt.left_indent = Cm(indent_cm)
    fmt.first_line_indent = Cm(first_line_cm)
    fmt.alignment = ALIGNMENT_MAP.get(alignment, WD_ALIGN_PARAGRAPH.LEFT)
    fmt.tab_stops.clear_all()
    for position in tab_positions or ():
        fmt.tab_stops.add_tab_stop(Inches(position))


def _add_run(
    paragraph: Paragraph,
    text: str,
    settings: FormatSettings,
    *,
    bold: bool = False,
    italic: bool = False,
    underline: bool = False,
) -> None:
    if not text:
        return
    run = paragraph.add_run(text)
    run.font.name = settings.font_name
    run.font.size = Pt(settings.font_size_pt)
    run.bold = bold
    run.italic = italic
    run.underline = underline
    r_fonts = run._element.get_or_add_rPr().get_or_add_rFonts()
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        r_fonts.set(qn(attr), settings.font_name)


def _add_rich(
    paragraph: Paragraph,
    spans: Sequence[Span],
    settings: FormatSettings,
    *,
    force_bold: bool = False,
) -> None:
    keep = settings.keep_source_formatting
    for span in spans:
        _add_run(
            paragraph,
            span.text,
            settings,
            bold=force_bold or (keep and span.bold),
            italic=keep and span.italic,
            underline=keep and span.underline,
        )


def _answer_layout(answers: Sequence[Answer], settings: FormatSettings) -> Tuple[int, List[float]]:
    """Pick a column count and the tab stops that keep the columns aligned."""
    manual = {
        1: [settings.tab_a_in],
        2: [settings.tab_a_in, settings.tab_c_in],
        4: [settings.tab_a_in, settings.tab_b_in, settings.tab_c_in, settings.tab_d_in],
    }
    if settings.answer_columns in manual:
        columns = settings.answer_columns
        if columns == 4 and len(answers) < 4:
            columns = max(1, len(answers))
            return columns, manual.get(columns, manual[1])[:columns]
        return columns, manual[columns][:columns]
    if settings.answer_columns == 3:
        step = (settings.usable_width_in - AUTO_LEFT_OFFSET_IN) / 3
        return 3, [AUTO_LEFT_OFFSET_IN + i * step for i in range(3)]

    # Auto: widest answer decides how many fit on one line.
    longest = 0
    for answer in answers:
        label = answer_label_text(answer.label, settings.answer_label_style)
        longest = max(longest, len(label) + 1 + len(plain(answer.content)))
    char_width = settings.font_size_pt * CHAR_WIDTH_RATIO / 72
    needed = (longest + 2) * char_width
    usable = settings.usable_width_in - AUTO_LEFT_OFFSET_IN

    columns = 1
    for candidate in (4, 2):
        if candidate <= len(answers) and needed * candidate <= usable:
            columns = candidate
            break
    step = usable / columns
    return columns, [AUTO_LEFT_OFFSET_IN + i * step for i in range(columns)]


def _question_label(block: Block, settings: FormatSettings, ordinal: int) -> str:
    number = block.number
    if settings.renumber or number is None:
        number = settings.start_number + ordinal

    if settings.label_style == "question":
        return "Question {}.".format(number)
    if settings.label_style == "cau":
        return "Câu {}.".format(number)
    if settings.label_style == "number":
        return "{}.".format(number)

    label = block.label or "{}.".format(number)
    if settings.renumber:
        import re as _re

        label = _re.sub(r"\d+", str(number), label, count=1)
    return label


def _add_question(doc: Document, block: Block, settings: FormatSettings, ordinal: int) -> None:
    paragraph = doc.add_paragraph()
    _configure_paragraph(
        paragraph,
        settings,
        alignment=settings.question_alignment,
        indent_cm=settings.question_indent_cm,
        first_line_cm=settings.first_line_indent_cm,
    )
    label = _question_label(block, settings, ordinal)
    _add_run(paragraph, label + " ", settings, bold=settings.bold_question_label)
    _add_rich(paragraph, block.content, settings, force_bold=settings.bold_question_text)

    if not block.answers:
        return

    columns, positions = _answer_layout(block.answers, settings)
    rows = [block.answers[i : i + columns] for i in range(0, len(block.answers), columns)]

    for row_index, row in enumerate(rows):
        is_last = row_index == len(rows) - 1
        paragraph = doc.add_paragraph()
        _configure_paragraph(
            paragraph,
            settings,
            alignment=settings.answer_alignment,
            indent_cm=settings.answer_indent_cm,
            tab_positions=positions,
            space_after_pt=(settings.space_after_pt + settings.question_gap_pt) if is_last else None,
        )
        for answer in row:
            paragraph.add_run("\t")
            highlight = settings.mark_correct_answer and answer.correct
            _add_run(
                paragraph,
                answer_label_text(answer.label, settings.answer_label_style),
                settings,
                bold=settings.bold_answer_label or highlight,
                underline=highlight,
            )
            if plain(answer.content):
                _add_run(paragraph, " ", settings)
                _add_rich(paragraph, answer.content, settings, force_bold=highlight)


def _add_text_block(doc: Document, block: Block, settings: FormatSettings) -> None:
    paragraph = doc.add_paragraph()
    _configure_paragraph(
        paragraph,
        settings,
        alignment=settings.text_alignment,
        first_line_cm=settings.first_line_indent_cm,
    )
    _add_rich(paragraph, block.content, settings)


def _add_field(paragraph: Paragraph, instruction: str, settings: FormatSettings) -> None:
    run = paragraph.add_run()
    run.font.name = settings.font_name
    run.font.size = Pt(max(8.0, settings.font_size_pt - 1))
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), instruction)
    inner = OxmlElement("w:r")
    text = OxmlElement("w:t")
    text.text = "1"
    inner.append(text)
    field.append(inner)
    paragraph._p.append(field)


def _configure_header_footer(doc: Document, settings: FormatSettings) -> None:
    section = doc.sections[0]

    header_parts = [part for part in (settings.header_text, settings.exam_code and "Mã đề: " + settings.exam_code) if part]
    if header_parts:
        paragraph = section.header.paragraphs[0]
        paragraph.text = ""
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _add_run(paragraph, "   ·   ".join(header_parts), settings, bold=True)

    if settings.footer_text or settings.show_page_numbers:
        paragraph = section.footer.paragraphs[0]
        paragraph.text = ""
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if settings.footer_text:
            _add_run(paragraph, settings.footer_text, settings)
        if settings.show_page_numbers:
            if settings.footer_text:
                _add_run(paragraph, "   ·   ", settings)
            _add_run(paragraph, "Trang ", settings)
            _add_field(paragraph, " PAGE ", settings)
            _add_run(paragraph, "/", settings)
            _add_field(paragraph, " NUMPAGES ", settings)


def _add_answer_key(doc: Document, blocks: Sequence[Block], settings: FormatSettings) -> None:
    questions = [b for b in blocks if b.kind == "question"]
    keyed = [
        (
            _question_label(block, settings, index),
            next((a.label for a in block.answers if a.correct), "—"),
        )
        for index, block in enumerate(questions)
    ]
    if not keyed:
        return

    doc.add_page_break()
    heading = doc.add_paragraph()
    _configure_paragraph(heading, settings, alignment="center")
    title = "ĐÁP ÁN"
    if settings.exam_code:
        title += " — MÃ ĐỀ " + settings.exam_code
    _add_run(heading, title, settings, bold=True)

    columns = 6
    rows = (len(keyed) + columns - 1) // columns
    table = doc.add_table(rows=rows * 2, cols=columns)
    table.style = "Table Grid"

    for index, (label, answer) in enumerate(keyed):
        row = (index // columns) * 2
        column = index % columns
        question_cell = table.cell(row, column)
        answer_cell = table.cell(row + 1, column)
        for cell, text, bold in ((question_cell, label, False), (answer_cell, answer, True)):
            paragraph = cell.paragraphs[0]
            paragraph.text = ""
            _configure_paragraph(paragraph, settings, alignment="center")
            _add_run(paragraph, text, settings, bold=bold)


def build_document(blocks: Sequence[Block], settings: FormatSettings) -> Document:
    doc = Document()
    _configure_document(doc, settings)
    _configure_header_footer(doc, settings)

    ordinal = 0
    for block in blocks:
        if block.kind == "question":
            _add_question(doc, block, settings, ordinal)
            ordinal += 1
        else:
            _add_text_block(doc, block, settings)

    if settings.include_answer_key:
        _add_answer_key(doc, blocks, settings)

    return doc


def render(blocks: Sequence[Block], settings: FormatSettings) -> bytes:
    buffer = io.BytesIO()
    build_document(blocks, settings).save(buffer)
    return buffer.getvalue()
