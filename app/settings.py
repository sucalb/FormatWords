"""User-configurable document formatting settings."""

from __future__ import annotations

from dataclasses import dataclass

ALLOWED_FONTS = ("Tahoma", "Times New Roman", "Arial", "Calibri", "Verdana")


@dataclass(frozen=True)
class FormatSettings:
    font_name: str = "Tahoma"
    font_size_pt: float = 11.0
    line_spacing: float = 1.0
    margin_cm: float = 1.27
    tab_a_in: float = 0.5
    tab_b_in: float = 2.0
    tab_c_in: float = 3.5
    tab_d_in: float = 5.0

    @classmethod
    def from_form(
        cls,
        *,
        font_name: str = "Tahoma",
        font_size: float = 11.0,
        line_spacing: float = 1.0,
        margin_cm: float = 1.27,
        tab_a: float = 0.5,
        tab_b: float = 2.0,
        tab_c: float = 3.5,
        tab_d: float = 5.0,
    ) -> FormatSettings:
        name = font_name.strip() or "Tahoma"
        if name not in ALLOWED_FONTS:
            name = "Tahoma"

        return cls(
            font_name=name,
            font_size_pt=_clamp(font_size, 8.0, 24.0),
            line_spacing=_clamp(line_spacing, 0.5, 3.0),
            margin_cm=_clamp(margin_cm, 0.5, 5.0),
            tab_a_in=_clamp(tab_a, 0.0, 7.0),
            tab_b_in=_clamp(tab_b, 0.0, 7.0),
            tab_c_in=_clamp(tab_c, 0.0, 7.0),
            tab_d_in=_clamp(tab_d, 0.0, 7.0),
        )


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, float(value)))
