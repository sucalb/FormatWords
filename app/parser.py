"""Turn styled lines into a structured exam: questions, answers and warnings."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.richtext import (
    RichText,
    Span,
    from_dicts,
    merge_rich,
    plain,
    rich,
    slice_rich,
    strip_rich,
    style_ratio,
    to_dicts,
)

LABELS = ("A", "B", "C", "D")

QUESTION_PATTERNS = (
    re.compile(r"^(?P<prefix>Question\s+(?P<num>\d+))\s*[\.\):]?\s*(?P<rest>.*)$", re.IGNORECASE),
    re.compile(r"^(?P<prefix>C[âa]u\s*(?P<num>\d+))\s*[\.\):]?\s*(?P<rest>.*)$", re.IGNORECASE),
    re.compile(r"^(?P<prefix>(?P<num>\d+))\s*[\.\):]\s*(?P<rest>.*)$"),
)

# A label only counts at a line start or after whitespace/bracket. Without that
# guard (and with IGNORECASE) every sentence ending in "…world." was read as
# answer D and the words before it were thrown away.
_ANSWER_BODY = r"(?P<label>{chars})\s*[\.\):]\s*(?P<text>.*?)(?=(?:\s+\(?{chars}\s*[\.\):])|$)"
ANSWER_TOKEN_UPPER = re.compile(r"(?:(?<=^)|(?<=[\s(\[]))" + _ANSWER_BODY.format(chars="[A-D]"))
ANSWER_TOKEN_LOWER = re.compile(r"(?:(?<=^)|(?<=[\s(\[]))" + _ANSWER_BODY.format(chars="[a-d]"))
LOWER_ANSWER_START = re.compile(r"^\(?[a-d]\s*[\.\):]\s")

STYLE_MARKED = 0.6
STYLE_CLEAN = 0.25


@dataclass
class Answer:
    label: str
    content: RichText = field(default_factory=list)
    correct: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {"label": self.label, "content": to_dicts(self.content), "correct": self.correct}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Answer":
        return cls(
            label=str(data.get("label", "A")).upper()[:1] or "A",
            content=from_dicts(data.get("content")),
            correct=bool(data.get("correct")),
        )


@dataclass
class Block:
    kind: str = "text"  # "text" | "question"
    content: RichText = field(default_factory=list)  # plain text, or the question stem
    label: str = ""
    number: Optional[int] = None
    answers: List[Answer] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {"kind": self.kind, "content": to_dicts(self.content)}
        if self.kind == "question":
            data["label"] = self.label
            data["number"] = self.number
            data["answers"] = [answer.to_dict() for answer in self.answers]
            data["warnings"] = list(self.warnings)
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Block":
        kind = "question" if data.get("kind") == "question" else "text"
        block = cls(
            kind=kind,
            content=from_dicts(data.get("content")),
            label=str(data.get("label", "")),
            number=data.get("number") if isinstance(data.get("number"), int) else None,
            answers=[Answer.from_dict(a) for a in data.get("answers", []) or []],
        )
        block.warnings = validate(block)
        return block


def _match_answers(text: str) -> List[re.Match]:
    matches = list(ANSWER_TOKEN_UPPER.finditer(text))
    if not matches and LOWER_ANSWER_START.match(text.lstrip()):
        matches = list(ANSWER_TOKEN_LOWER.finditer(text))
    if not matches:
        return []
    # A single label buried mid-sentence is prose, not an answer row.
    if len(matches) == 1 and matches[0].start() > 0:
        return []
    return matches


def parse_answer_spans(spans: Sequence[Span]) -> List[Tuple[str, RichText]]:
    """Split one styled line into its A/B/C/D answers, keeping run formatting."""
    text = plain(spans)
    found: List[Tuple[str, RichText]] = []
    for match in _match_answers(text):
        label = match.group("label").upper()
        content = strip_rich(slice_rich(spans, match.start("text"), match.end("text")))
        found.append((label, content))
    return found


def looks_like_answers(spans: Sequence[Span]) -> bool:
    return bool(_match_answers(plain(spans)))


def _parse_question(spans: Sequence[Span]) -> Optional[Tuple[str, Optional[int], RichText]]:
    text = plain(spans)
    for pattern in QUESTION_PATTERNS:
        match = pattern.match(text)
        if not match:
            continue
        prefix = match.group("prefix").strip()
        if not prefix.endswith((".", ":", ")")):
            prefix = prefix + "."
        try:
            number = int(match.group("num"))
        except (TypeError, ValueError):
            number = None
        rest = strip_rich(slice_rich(spans, match.start("rest"), len(text)))
        return prefix, number, rest
    return None


def _detect_correct(answers: List[Answer]) -> None:
    """Answer keys are marked by bolding (or underlining) exactly one option."""
    if len(answers) < 2:
        return
    for attr in ("bold", "underline"):
        ratios = [style_ratio(answer.content, attr) for answer in answers]
        marked = [i for i, r in enumerate(ratios) if r >= STYLE_MARKED]
        others_clean = all(r <= STYLE_CLEAN for i, r in enumerate(ratios) if i not in marked)
        if len(marked) == 1 and others_clean:
            answers[marked[0]].correct = True
            return


def validate(block: Block) -> List[str]:
    if block.kind != "question":
        return []

    warnings: List[str] = []
    labels = [answer.label for answer in block.answers]

    if not block.answers:
        warnings.append("Chưa tìm thấy đáp án nào cho câu này.")
    else:
        missing = [label for label in LABELS if label not in labels]
        if missing:
            warnings.append("Thiếu đáp án: " + ", ".join(missing) + ".")
        if len(labels) != len(set(labels)):
            warnings.append("Có nhãn đáp án bị trùng.")
        empty = [answer.label for answer in block.answers if not plain(answer.content).strip()]
        if empty:
            warnings.append("Đáp án rỗng: " + ", ".join(empty) + ".")

    if not plain(block.content).strip():
        warnings.append("Câu hỏi không có nội dung.")

    return warnings


def _finish(block: Block) -> Block:
    block.answers.sort(key=lambda answer: answer.label)
    _detect_correct(block.answers)
    block.warnings = validate(block)
    return block


def parse_blocks(lines: Sequence[Sequence[Span]]) -> List[Block]:
    blocks: List[Block] = []
    current: Optional[Block] = None
    orphan_warned = False

    def close_current() -> None:
        nonlocal current
        if current is not None:
            blocks.append(_finish(current))
            current = None

    for raw in lines:
        spans = strip_rich(raw)
        if not spans:
            continue

        question = _parse_question(spans)
        if question:
            close_current()
            prefix, number, rest = question
            current = Block(kind="question", label=prefix, number=number, content=rest)
            inline = parse_answer_spans(rest)
            if inline:
                first = _match_answers(plain(rest))[0]
                current.content = strip_rich(slice_rich(rest, 0, first.start()))
                for label, content in inline:
                    current.answers.append(Answer(label=label, content=content))
            continue

        answers = parse_answer_spans(spans)
        if answers:
            if current is None:
                if not orphan_warned:
                    orphan_warned = True
                block = Block(kind="text", content=spans)
                block.warnings = ["Dòng đáp án này không thuộc câu hỏi nào."]
                blocks.append(block)
                continue
            known = {answer.label for answer in current.answers}
            for label, content in answers:
                if label in known:
                    # A repeated label means the next question's answers started.
                    close_current()
                    break
            else:
                current.answers.extend(Answer(label=l, content=c) for l, c in answers)
                continue
            block = Block(kind="text", content=spans)
            block.warnings = ["Dòng đáp án này không thuộc câu hỏi nào."]
            blocks.append(block)
            continue

        # Continuation of a long question stem, before any answer was seen.
        if current is not None and not current.answers:
            current.content = merge_rich(current.content + rich(" ") + list(spans))
            continue

        close_current()
        blocks.append(Block(kind="text", content=spans))

    close_current()
    return blocks


def summarize(blocks: Sequence[Block]) -> Dict[str, Any]:
    questions = [b for b in blocks if b.kind == "question"]
    complete = [q for q in questions if len(q.answers) == len(LABELS)]
    with_key = [q for q in questions if any(a.correct for a in q.answers)]
    issues = [
        {"index": i, "label": b.label or plain(b.content)[:40], "warnings": b.warnings}
        for i, b in enumerate(blocks)
        if b.warnings
    ]
    return {
        "questions": len(questions),
        "complete": len(complete),
        "incomplete": len(questions) - len(complete),
        "answer_key": len(with_key),
        "text_blocks": len([b for b in blocks if b.kind == "text"]),
        "issues": issues,
    }
