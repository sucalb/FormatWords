"""Text spans that carry bold / italic / underline through the whole pipeline.

Exam papers rely on inline formatting to mean something — English pronunciation
questions underline the syllable being compared, and answer keys are marked by
bolding the correct option — so the parser works on spans instead of plain text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Sequence

WHITESPACE = re.compile(r"[ \t ]+")


@dataclass
class Span:
    text: str
    bold: bool = False
    italic: bool = False
    underline: bool = False

    def styled(self, text: str) -> "Span":
        return Span(text, self.bold, self.italic, self.underline)

    def same_style(self, other: "Span") -> bool:
        return (
            self.bold == other.bold
            and self.italic == other.italic
            and self.underline == other.underline
        )

    def to_dict(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {"text": self.text}
        if self.bold:
            data["b"] = True
        if self.italic:
            data["i"] = True
        if self.underline:
            data["u"] = True
        return data

    @classmethod
    def from_dict(cls, data: Any) -> "Span":
        if isinstance(data, str):
            return cls(data)
        if not isinstance(data, dict):
            return cls(str(data))
        return cls(
            str(data.get("text", "")),
            bool(data.get("b")),
            bool(data.get("i")),
            bool(data.get("u")),
        )


RichText = List[Span]


def rich(text: str, **style: bool) -> RichText:
    return [Span(text, **style)] if text else []


def plain(spans: Sequence[Span]) -> str:
    return "".join(span.text for span in spans)


def is_empty(spans: Sequence[Span]) -> bool:
    return not plain(spans).strip()


def slice_rich(spans: Sequence[Span], start: int, end: int) -> RichText:
    """Slice by character offset over the concatenated plain text."""
    out: RichText = []
    pos = 0
    for span in spans:
        span_start = pos
        span_end = pos + len(span.text)
        pos = span_end
        if span_end <= start or span_start >= end:
            continue
        lo = max(0, start - span_start)
        hi = min(len(span.text), end - span_start)
        piece = span.text[lo:hi]
        if piece:
            out.append(span.styled(piece))
    return out


def strip_rich(spans: Sequence[Span]) -> RichText:
    text = plain(spans)
    start = len(text) - len(text.lstrip())
    end = len(text.rstrip())
    if start >= end:
        return []
    return slice_rich(spans, start, end)


def merge_rich(spans: Sequence[Span]) -> RichText:
    """Collapse adjacent spans that share a style, dropping empty ones."""
    out: RichText = []
    for span in spans:
        if not span.text:
            continue
        if out and out[-1].same_style(span):
            out[-1] = out[-1].styled(out[-1].text + span.text)
        else:
            out.append(span.styled(span.text))
    return out


def squeeze_spaces(spans: Sequence[Span]) -> RichText:
    """Collapse runs of spaces/tabs, which PDF extraction produces in bulk."""
    out: RichText = []
    for span in spans:
        out.append(span.styled(WHITESPACE.sub(" ", span.text)))
    return merge_rich(out)


def to_dicts(spans: Sequence[Span]) -> List[Dict[str, Any]]:
    return [span.to_dict() for span in merge_rich(spans)]


def from_dicts(data: Any) -> RichText:
    if data is None:
        return []
    if isinstance(data, str):
        return rich(data)
    if not isinstance(data, list):
        return []
    return merge_rich([Span.from_dict(item) for item in data])


def style_ratio(spans: Sequence[Span], attr: str) -> float:
    """Share of non-space characters carrying `attr` — used to spot answer keys."""
    total = 0
    marked = 0
    for span in spans:
        length = len(span.text.replace(" ", ""))
        if not length:
            continue
        total += length
        if getattr(span, attr):
            marked += length
    return marked / total if total else 0.0
