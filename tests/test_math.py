"""
Formulas on by default: `fonts.read_markdown`, `math_fences_as_display`, `formula_scale`, and the
math face. Headless: a context with no window, imscribe's faces loaded into it (as
`tests/test_theme.py` does). What the spans are is imscribe's; what these tests hold is that
imfeel asks for them, in the shape pptmstr sets them in.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from typing import Any

import pytest

from harness import Sim
from imfeel import fonts
from imfeel.fonts import (
    FORMULA_AIR,
    FORMULA_AIR_PER_SCALE,
    FORMULA_LINES,
    FORMULA_SCALE,
    formula_scale,
    load_typeset_fonts,
    math_fences_as_display,
    math_ready,
    read_markdown,
)

SOURCE = (
    "Inline $x^2+y^2$ here.\n\n"
    "$$\n\\int_0^1 x\\,dx\n$$\n\n"
    "```math\n\\frac{a}{b}\n```\n\n"
    "```python\nprint('$not math$')\n```\n"
)


@pytest.fixture
def typeset(sim: Sim) -> Iterator[Any]:
    """imscribe's faces in the sim's context, the process-wide registry put back, the theme."""
    import imscribe
    from imscribe import Face, typesetter, unregister_font

    had = imscribe.registered_fonts().get(Face.CODE_BOLD)
    try:
        assert load_typeset_fonts()
        yield fonts.imscribe_theme()
    finally:
        typesetter.unload()
        if had is None:
            unregister_font(Face.CODE_BOLD)


def _formulas(document: Any) -> list[Any]:
    return [span for block in document.blocks for span in getattr(block, "formulas", ())]


def test_constants_are_pptmstrs() -> None:
    """pptmstr `ui/typeset/views.py`: FORMULA_SCALE 2.0, FORMULA_LINES 5.0, air 0.5 + 0.25/step."""
    assert (FORMULA_SCALE, FORMULA_LINES) == (2.0, 5.0)
    assert (FORMULA_AIR, FORMULA_AIR_PER_SCALE) == (0.5, 0.25)


def test_the_math_face_is_loaded(typeset: Any) -> None:
    """`load_typeset_fonts` leaves a font for `Face.MATH`, and `math_ready` says so."""
    from imscribe import Face, typesetter

    assert math_ready()
    assert typesetter.font(Face.MATH) is not None


def test_math_is_not_ready_without_fonts(sim: Sim) -> None:
    assert math_ready() is False


def test_inline_and_display_math_are_both_on(typeset: Any) -> None:
    """`$..$`, `$$..$$` and a math fence are formulas that were set; imscribe's default is none."""
    from imscribe import parse_markdown

    assert _formulas(parse_markdown(SOURCE, typeset)) == []
    spans = _formulas(read_markdown(SOURCE, typeset))
    assert [(s.source, s.display, s.state) for s in spans] == [
        ("x^2+y^2", False, "set"),
        ("\\int_0^1 x\\,dx", True, "set"),
        ("\\frac{a}{b}", True, "set"),
    ]


def test_a_python_fence_is_still_code_and_dollars_in_it_are_not_math(typeset: Any) -> None:
    from imscribe import MarkdownCode

    document = read_markdown(SOURCE, typeset)
    codes = [b for b in document.blocks if isinstance(b, MarkdownCode)]
    assert [c.language for c in codes] == ["python"]
    assert "$not math$" in codes[0].text


def test_display_formulas_are_scaled_inline_ones_are_not(typeset: Any) -> None:
    document = read_markdown(SOURCE, typeset)
    scales = [
        {run.scale for run in block.runs}
        for block in document.blocks
        if getattr(block, "formulas", ()) and block.formulas[0].display
    ]
    assert len(scales) == 2
    for found in scales:
        assert found and all(1.0 <= scale <= FORMULA_SCALE for scale in found)
    assert max(max(found) for found in scales) == FORMULA_SCALE
    inline = next(
        b for b in document.blocks if getattr(b, "formulas", ()) and not b.formulas[0].display
    )
    assert all(run.scale == 0.0 for run in inline.runs)


def test_a_scaled_formula_has_more_air(typeset: Any) -> None:
    """The air above and below a display formula is `FORMULA_AIR` + 0.25 a step, in lines."""
    from imscribe import parse_markdown

    plain = next(b for b in parse_markdown("$$\nx\n$$\n", typeset, math=True).blocks)
    scaled = read_markdown("$$\nx\n$$\n", typeset).blocks[0]
    scale = scaled.runs[0].scale
    air = round(plain.style.leading * (FORMULA_AIR + FORMULA_AIR_PER_SCALE * (scale - 1.0)))
    assert scale == FORMULA_SCALE
    assert scaled.style.space_above == plain.style.space_above + air
    assert scaled.style.space_below == plain.style.space_below + air


def test_a_tall_formula_is_capped_at_formula_lines(typeset: Any) -> None:
    """Fractions nested three deep are set below 2: `FORMULA_LINES` lines of the text around it."""
    tall = "\\frac{\\frac{\\frac{1}{2}}{\\frac{3}{4}}}{\\frac{\\frac{5}{6}}{\\frac{7}{8}}}"
    block = read_markdown(f"$$\n{tall}\n$$\n", typeset).blocks[0]
    at_one = replace(block, runs=tuple(r._replace(scale=0.0) for r in block.runs))
    size = fonts._formula_size(at_one, typeset)
    assert size is not None
    wide, high, line = size
    scale = block.runs[0].scale
    assert scale == formula_scale((wide, high, line))
    assert 1.0 <= scale < FORMULA_SCALE
    assert scale * high <= FORMULA_LINES * line + 1e-6 or scale == 1.0


def test_measure_narrows_the_scale(typeset: Any) -> None:
    wide_one = read_markdown(
        "$$\n" + " + ".join(f"x_{i}" for i in range(12)) + "\n$$\n", typeset, measure=10_000.0
    )
    narrow = read_markdown(
        "$$\n" + " + ".join(f"x_{i}" for i in range(12)) + "\n$$\n", typeset, measure=200.0
    )
    assert wide_one.blocks[0].runs[0].scale == FORMULA_SCALE
    assert 1.0 <= narrow.blocks[0].runs[0].scale < FORMULA_SCALE


def test_without_fonts_formulas_are_read_and_left_at_one(sim: Sim) -> None:
    """Not ready: nothing to measure with, so the spans are there and the scale is the library's."""
    from imscribe import Theme

    document = read_markdown("$$\nx\n$$\n", Theme.at_pixel_height(16.0))
    assert [s.state for s in _formulas(document)] == ["set"]
    assert all(run.scale == 0.0 for run in document.blocks[0].runs)


@pytest.mark.parametrize(
    ("size", "measure", "want"),
    [
        ((0.0, 10.0, 17.0), None, 1.0),  # not measured
        ((95.0, 37.0, 17.0), None, 2.0),  # 2.2 lines: keeps its 2
        ((95.0, 46.0, 17.0), None, 1.75),  # 2.7 lines: 5*17/46 = 1.85 -> 1.75 (pptmstr says 1.75)
        ((95.0, 37.0, 17.0), 100.0, 1.0),  # 100/95 = 1.05 -> 1.0
        ((95.0, 37.0, 17.0), 150.0, 1.5),  # 150/95 = 1.57 -> 1.5
        ((95.0, 37.0, 17.0), 50.0, 1.0),  # already wider than the measure: stays at 1
        ((95.0, 200.0, 17.0), None, 1.0),  # taller than five lines at 1: never below 1
    ],
)
def test_formula_scale_arithmetic(
    size: tuple[float, float, float], measure: float | None, want: float
) -> None:
    assert formula_scale(size, measure) == want


@pytest.mark.parametrize(
    ("source", "want"),
    [
        ("```math\nx\n```\n", "$$\nx\n$$\n"),
        ("~~~math\nx\n~~~\n", "$$\nx\n$$\n"),
        ("  ```math\n  x\n  ```\n", "  $$\n  x\n  $$\n"),
        ("```math\r\nx\r\n```\r\n", "$$\r\nx\r\n$$\r\n"),
        ("```math\nx", "$$\nx\n$$"),  # unclosed: closed at the end, as CommonMark does
        ("```math\nx\n$$\n```\n", "```math\nx\n$$\n```\n"),  # a body line `$$` would end it early
        ("```mathematica\nx\n```\n", "```mathematica\nx\n```\n"),
        ("```python\n```math\nx\n```\n", "```python\n```math\nx\n```\n"),  # inside another fence
        ("> ```math\n> x\n> ```\n", "> ```math\n> x\n> ```\n"),  # in a quote: left as code
        ("````\n```math\nx\n```\n````\n", "````\n```math\nx\n```\n````\n"),
        ("no fence at all", "no fence at all"),
    ],
)
def test_math_fences_as_display(source: str, want: str) -> None:
    assert math_fences_as_display(source) == want


def test_fence_rewrite_keeps_line_numbers() -> None:
    """Line for line, so imscribe's `sources` are the author's lines."""
    source = "a\n\n```math\nx\ny\n```\n\nb\n"
    assert math_fences_as_display(source).count("\n") == source.count("\n")


def test_fonts_result_carries_math() -> None:
    """`Fonts.math` defaults False, so a `Fonts(...)` made without it still works."""
    assert fonts.Fonts(body=None, bold=None, typeset=False).math is False
