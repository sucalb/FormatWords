"""User-configurable document formatting settings."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, Tuple

ALLOWED_FONTS = (
    "Tahoma",
    "Times New Roman",
    "Arial",
    "Calibri",
    "Verdana",
    "Cambria",
    "Georgia",
    "Segoe UI",
)

# name -> (width_cm, height_cm)
PAGE_SIZES: Dict[str, Tuple[float, float]] = {
    "A4": (21.0, 29.7),
    "A5": (14.8, 21.0),
    "Letter": (21.59, 27.94),
    "Legal": (21.59, 35.56),
}

ALIGNMENTS = ("left", "center", "right", "justify")
LABEL_STYLES = ("keep", "question", "cau", "number")
ANSWER_LABEL_STYLES = ("dot", "paren", "bracket")
ORIENTATIONS = ("portrait", "landscape")


def _clamp(value: Any, low: float, high: float, fallback: float) -> float:
    try:
        return max(low, min(high, float(value)))
    except (TypeError, ValueError):
        return fallback


def _clamp_int(value: Any, low: int, high: int, fallback: int) -> int:
    try:
        return max(low, min(high, int(float(value))))
    except (TypeError, ValueError):
        return fallback


def _choice(value: Any, allowed: Tuple[str, ...], fallback: str) -> str:
    text = str(value).strip() if value is not None else ""
    return text if text in allowed else fallback


def _flag(value: Any, fallback: bool) -> bool:
    if value is None:
        return fallback
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in ("1", "true", "yes", "on"):
        return True
    if text in ("0", "false", "no", "off", ""):
        return False
    return fallback


def _text(value: Any, limit: int = 120) -> str:
    if value is None:
        return ""
    return str(value).strip()[:limit]


@dataclass(frozen=True)
class FormatSettings:
    # Page
    page_size: str = "A4"
    orientation: str = "portrait"
    margin_top_cm: float = 1.27
    margin_bottom_cm: float = 1.27
    margin_left_cm: float = 1.27
    margin_right_cm: float = 1.27

    # Type
    font_name: str = "Tahoma"
    font_size_pt: float = 11.0

    # Paragraph
    line_spacing: float = 1.0
    space_before_pt: float = 0.0
    space_after_pt: float = 0.0
    question_gap_pt: float = 0.0
    question_alignment: str = "left"
    answer_alignment: str = "left"
    text_alignment: str = "justify"
    first_line_indent_cm: float = 0.0
    question_indent_cm: float = 0.0
    answer_indent_cm: float = 0.0

    # Questions
    label_style: str = "keep"
    renumber: bool = False
    start_number: int = 1
    bold_question_label: bool = True
    bold_question_text: bool = False

    # Answers
    answer_columns: int = 0  # 0 = auto
    tab_a_in: float = 0.5
    tab_b_in: float = 2.0
    tab_c_in: float = 3.5
    tab_d_in: float = 5.0
    bold_answer_label: bool = True
    answer_label_style: str = "dot"

    # Content handling
    keep_source_formatting: bool = True
    mark_correct_answer: bool = False
    include_answer_key: bool = False

    # Header / footer
    header_text: str = ""
    footer_text: str = ""
    exam_code: str = ""
    show_page_numbers: bool = False

    @property
    def page_dimensions(self) -> Tuple[float, float]:
        width, height = PAGE_SIZES.get(self.page_size, PAGE_SIZES["A4"])
        if self.orientation == "landscape":
            return height, width
        return width, height

    @property
    def usable_width_in(self) -> float:
        width_cm = self.page_dimensions[0] - self.margin_left_cm - self.margin_right_cm
        return max(1.0, width_cm / 2.54)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_payload(cls, payload: Dict[str, Any]) -> "FormatSettings":
        data = payload or {}
        defaults = cls()

        def num(key: str, low: float, high: float) -> float:
            return _clamp(data.get(key), low, high, getattr(defaults, key))

        margin_all = data.get("margin_cm")
        if margin_all is not None:
            for side in ("margin_top_cm", "margin_bottom_cm", "margin_left_cm", "margin_right_cm"):
                data.setdefault(side, margin_all)

        font = _text(data.get("font_name"), 60) or defaults.font_name
        if font not in ALLOWED_FONTS:
            font = defaults.font_name

        return cls(
            page_size=_choice(data.get("page_size"), tuple(PAGE_SIZES), defaults.page_size),
            orientation=_choice(data.get("orientation"), ORIENTATIONS, defaults.orientation),
            margin_top_cm=num("margin_top_cm", 0.0, 6.0),
            margin_bottom_cm=num("margin_bottom_cm", 0.0, 6.0),
            margin_left_cm=num("margin_left_cm", 0.0, 6.0),
            margin_right_cm=num("margin_right_cm", 0.0, 6.0),
            font_name=font,
            font_size_pt=num("font_size_pt", 6.0, 36.0),
            line_spacing=num("line_spacing", 0.5, 3.0),
            space_before_pt=num("space_before_pt", 0.0, 48.0),
            space_after_pt=num("space_after_pt", 0.0, 48.0),
            question_gap_pt=num("question_gap_pt", 0.0, 48.0),
            question_alignment=_choice(data.get("question_alignment"), ALIGNMENTS, defaults.question_alignment),
            answer_alignment=_choice(data.get("answer_alignment"), ALIGNMENTS, defaults.answer_alignment),
            text_alignment=_choice(data.get("text_alignment"), ALIGNMENTS, defaults.text_alignment),
            first_line_indent_cm=num("first_line_indent_cm", -3.0, 5.0),
            question_indent_cm=num("question_indent_cm", 0.0, 6.0),
            answer_indent_cm=num("answer_indent_cm", 0.0, 6.0),
            label_style=_choice(data.get("label_style"), LABEL_STYLES, defaults.label_style),
            renumber=_flag(data.get("renumber"), defaults.renumber),
            start_number=_clamp_int(data.get("start_number"), 1, 999, defaults.start_number),
            bold_question_label=_flag(data.get("bold_question_label"), defaults.bold_question_label),
            bold_question_text=_flag(data.get("bold_question_text"), defaults.bold_question_text),
            answer_columns=_clamp_int(data.get("answer_columns"), 0, 4, defaults.answer_columns),
            tab_a_in=num("tab_a_in", 0.0, 9.0),
            tab_b_in=num("tab_b_in", 0.0, 9.0),
            tab_c_in=num("tab_c_in", 0.0, 9.0),
            tab_d_in=num("tab_d_in", 0.0, 9.0),
            bold_answer_label=_flag(data.get("bold_answer_label"), defaults.bold_answer_label),
            answer_label_style=_choice(
                data.get("answer_label_style"), ANSWER_LABEL_STYLES, defaults.answer_label_style
            ),
            keep_source_formatting=_flag(data.get("keep_source_formatting"), defaults.keep_source_formatting),
            mark_correct_answer=_flag(data.get("mark_correct_answer"), defaults.mark_correct_answer),
            include_answer_key=_flag(data.get("include_answer_key"), defaults.include_answer_key),
            header_text=_text(data.get("header_text")),
            footer_text=_text(data.get("footer_text")),
            exam_code=_text(data.get("exam_code"), 30),
            show_page_numbers=_flag(data.get("show_page_numbers"), defaults.show_page_numbers),
        )
