"""Shuffled exam variants and the matching answer key."""

from __future__ import annotations

import copy
import io
import random
import zipfile
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from docx import Document

from app.formatter import _add_run, _configure_document, _configure_paragraph, render
from app.parser import Answer, Block, LABELS
from app.settings import FormatSettings

MAX_VARIANTS = 20


@dataclass
class Variant:
    code: str
    blocks: List[Block]
    key: Dict[str, str] = field(default_factory=dict)


def _relabel(answers: Sequence[Answer]) -> List[Answer]:
    """Re-letter answers A, B, C… in their new order."""
    out: List[Answer] = []
    for index, answer in enumerate(answers):
        label = LABELS[index] if index < len(LABELS) else chr(ord("A") + index)
        out.append(Answer(label=label, content=answer.content, correct=answer.correct))
    return out


def make_variant(
    blocks: Sequence[Block],
    code: str,
    *,
    shuffle_questions: bool,
    shuffle_answers: bool,
    rng: random.Random,
    settings: FormatSettings,
) -> Variant:
    working = [copy.deepcopy(block) for block in blocks]

    if shuffle_questions:
        # Only question blocks move; surrounding instructions stay where they are.
        positions = [i for i, block in enumerate(working) if block.kind == "question"]
        questions = [working[i] for i in positions]
        rng.shuffle(questions)
        for position, question in zip(positions, questions):
            working[position] = question

    if shuffle_answers:
        for block in working:
            if block.kind == "question" and len(block.answers) > 1:
                shuffled = list(block.answers)
                rng.shuffle(shuffled)
                block.answers = _relabel(shuffled)

    key: Dict[str, str] = {}
    ordinal = 0
    for block in working:
        if block.kind != "question":
            continue
        number = block.number
        if settings.renumber or number is None:
            number = settings.start_number + ordinal
        correct = next((answer.label for answer in block.answers if answer.correct), "—")
        key[str(number)] = correct
        ordinal += 1

    return Variant(code=code, blocks=working, key=key)


def build_variants(
    blocks: Sequence[Block],
    settings: FormatSettings,
    *,
    count: int = 4,
    first_code: int = 101,
    shuffle_questions: bool = True,
    shuffle_answers: bool = True,
    seed: Optional[int] = None,
) -> List[Variant]:
    count = max(1, min(MAX_VARIANTS, int(count)))
    rng = random.Random(seed)
    return [
        make_variant(
            blocks,
            str(first_code + index),
            shuffle_questions=shuffle_questions,
            shuffle_answers=shuffle_answers,
            rng=rng,
            settings=settings,
        )
        for index in range(count)
    ]


def render_key_document(variants: Sequence[Variant], settings: FormatSettings) -> bytes:
    doc = Document()
    _configure_document(doc, settings)

    heading = doc.add_paragraph()
    _configure_paragraph(heading, settings, alignment="center")
    _add_run(heading, "BẢNG ĐÁP ÁN", settings, bold=True)

    numbers = sorted({int(n) for variant in variants for n in variant.key if n.isdigit()})
    if not numbers:
        return _save(doc)

    table = doc.add_table(rows=len(numbers) + 1, cols=len(variants) + 1)
    table.style = "Table Grid"

    def write(row: int, column: int, text: str, bold: bool = False) -> None:
        paragraph = table.cell(row, column).paragraphs[0]
        paragraph.text = ""
        _configure_paragraph(paragraph, settings, alignment="center")
        _add_run(paragraph, text, settings, bold=bold)

    write(0, 0, "Câu", bold=True)
    for column, variant in enumerate(variants, start=1):
        write(0, column, "Mã " + variant.code, bold=True)

    for row, number in enumerate(numbers, start=1):
        write(row, 0, str(number), bold=True)
        for column, variant in enumerate(variants, start=1):
            write(row, column, variant.key.get(str(number), "—"))

    return _save(doc)


def _save(doc: Document) -> bytes:
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def package_variants(
    variants: Sequence[Variant],
    settings: FormatSettings,
    *,
    base_name: str = "de-thi",
) -> bytes:
    """Zip every variant plus one combined answer-key document."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for variant in variants:
            variant_settings = FormatSettings.from_payload(
                dict(settings.to_dict(), exam_code=variant.code)
            )
            archive.writestr(
                "{}_ma-de-{}.docx".format(base_name, variant.code),
                render(variant.blocks, variant_settings),
            )
        archive.writestr("_bang-dap-an.docx", render_key_document(variants, settings))
    return buffer.getvalue()
