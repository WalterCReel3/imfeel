"""
Fonts, sizes in ems, and imscribe's default rendering, as pptmstr configures it.

Three things live here, none of which is state:

- `em(n)`: a UI size in ems of the font in force, in whole pixels (every size
  imfeel sets is an em value; docs/DEFAULTS.md inconsistency I9).
- The **default rendering of text** as data: which face and size each role of
  text is set in, line pitch, the heading scale and the gaps between blocks
  (`RenderingConfig`, `DEFAULT_RENDERING`). Plus the two functions that turn that
  data and a `Palette` into imscribe's `Theme` and `Palette` (`imscribe_theme`,
  `imscribe_palette`). Text is not imfeel's job: imscribe views draw it, imtypeset
  sets it, and this is only how imfeel *configures* them. The values are
  pptmstr's `ui/typeset/roles.py` and `themes.py`.
- Font **loading** (`load_fonts`), in pptmstr's order: the UI font first (it must
  be `Fonts[0]`), then imscribe's faces behind it, the math face included.
- **Formulas on by default** (`read_markdown`): `$...$`, `$$...$$` and a ```math
  fence are typeset, display formulas at pptmstr's scale (`FORMULA_SCALE`,
  `FORMULA_LINES`). imscribe's own `parse_markdown` has formulas off.

imscribe is imported inside the functions that use it, so this module imports
where imscribe cannot (its data is still readable).
"""

from __future__ import annotations

import enum
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from .palette import RGBA, Palette, to_u32, with_alpha

if TYPE_CHECKING:  # pragma: no cover - imported for types only
    from imgui_bundle import imgui

UI_FONT_PX = 16.0
"""The UI font's size. Every em value is relative to it (pptmstr `theme._FONT_SIZE`)."""

BASE_FONT_PX = UI_FONT_PX
"""The size the em metrics were designed at: `apply_style` converts ems at this size."""

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
BOLD_FILE = ASSETS_DIR / "fonts" / "Inconsolata-Bold.ttf"
"""
Inconsolata Bold, vendored (SIL OFL 1.1; the licence is beside it). imscribe backs
bold code with a proportional bold unless a host registers a monospace one, and
bold code then stops being monospace. The imgui-bundle wheel ships Inconsolata
Medium but no bold.
"""

UI_FONT_ASSET = "fonts/Inconsolata-Medium.ttf"
"""The UI font, in the imgui-bundle wheel's assets (found through hello_imgui)."""

BOLD_FONT_ASSET = "fonts/Inconsolata-Bold.ttf"
"""The same bold file by hello_imgui asset path (`ASSETS_DIR` is added to its search path)."""


def em(ems: float, font_px: float | None = None) -> float:
    """
    `ems` of the font as whole pixels: `round(ems * font_px)` (pptmstr's `_px`).

    Whole pixels because a fractional padding blurs the frame borders drawn
    against it. `font_px` defaults to the font in force (`imgui.get_font_size()`),
    so call it inside a frame; pass it to compute without a context.
    """
    if font_px is None:
        from imgui_bundle import imgui

        font_px = float(imgui.get_font_size())
    return float(round(ems * font_px))


def _half_up(value: float) -> float:
    """ImGui's `IM_ROUND`, which is not Python's `round` at a half."""
    return float(math.floor(value + 0.5))


# -- roles -------------------------------------------------------------------------------


class Slot(enum.Enum):
    """Which family a role is set in: proportional (Roboto) or monospace (Inconsolata)."""

    PROPORTIONAL = "proportional"
    MONOSPACE = "monospace"


class Role(enum.Enum):
    """
    What a run of text is, which is what its face and size are chosen by.

    - `PROSE`: paragraphs, list items and quotes. `HEADING`: the six levels, which
      keep their scale between them. `INLINE_CODE`: a span inside prose.
      `CODE_BLOCK`: a fence. `DIFF`: the rows of a diff. `LITERAL`: text that is
      not markdown (tool output). `ARGUMENT`: a call's argument names and values.
      `TABLE`: the cells of a table. `LABEL`: a native ImGui line in a typeset face.
    """

    PROSE = "prose"
    HEADING = "heading"
    INLINE_CODE = "inline-code"
    CODE_BLOCK = "code-block"
    DIFF = "diff"
    LITERAL = "literal"
    ARGUMENT = "argument"
    TABLE = "table"
    LABEL = "label"


@dataclass(frozen=True, slots=True)
class RoleStyle:
    """A role's family slot and its size step: whole pixels over the body size."""

    slot: Slot
    step: int = 0


ROLE_DEFAULTS: Mapping[Role, RoleStyle] = MappingProxyType(
    {
        Role.PROSE: RoleStyle(Slot.PROPORTIONAL),
        Role.HEADING: RoleStyle(Slot.PROPORTIONAL),
        Role.INLINE_CODE: RoleStyle(Slot.MONOSPACE),
        Role.CODE_BLOCK: RoleStyle(Slot.MONOSPACE),
        Role.DIFF: RoleStyle(Slot.MONOSPACE),
        Role.LITERAL: RoleStyle(Slot.MONOSPACE),
        Role.ARGUMENT: RoleStyle(Slot.MONOSPACE),
        Role.TABLE: RoleStyle(Slot.PROPORTIONAL),
        Role.LABEL: RoleStyle(Slot.PROPORTIONAL),
    }
)
"""
Every role's style. "Inline code at step 0 is Inconsolata at the chrome's own
pixel height inside prose of the same height, so a code span is the size of the
same word in the chrome." (pptmstr `roles.DEFAULTS`.)
"""

LEADING: Mapping[Role, float] = MappingProxyType(
    {
        Role.PROSE: 17 / 16,
        Role.HEADING: 1.0,
        Role.CODE_BLOCK: 17 / 16,
        Role.DIFF: 18 / 16,
        Role.LITERAL: 17 / 16,
        Role.ARGUMENT: 17 / 16,
        Role.TABLE: 17 / 16,
    }
)
"""
Line spacing per role: the distance between baselines as a multiple of the role's
own **pixel height** ("17 px a line at a 16 px size"), taken to a whole pixel
(`role_pitch`). A heading's is of its own size. Inline code and a label have no
line of their own and are not here.
"""

PROSE_FAMILY = "Roboto"
"""The proportional family (imscribe's four faces); pptmstr's Droid Sans option is not adopted."""

SIZE_STEPS: tuple[int, ...] = (-2, -1, 0, 1, 2, 3, 4)
"""The pixel steps over the body a role may be given (pptmstr `roles.STEPS`)."""

TEXT_SCALES: tuple[float, ...] = (0.875, 1.0, 1.125, 1.25)
"""The text sizes offered, as multiples of the UI font's: 14, 16, 18, 20 px at 16."""


@dataclass(frozen=True, slots=True)
class Heading:
    """
    One heading level: its size as a multiple of the heading role's pixel height,
    and the air above and below it in ems of its own size.

    A pane's scale and not a page's: imscribe's own runs 1.25 a level, to 31 px
    over a 16 px body. The sizes are whole pixels at a 16 px body (22, 19, 17),
    because ImGui bakes at a whole pixel; below the third level the size is the
    body's and the levels are told apart by face (`face`: the name of imscribe's
    `Face` member for a proportional heading).
    """

    level: int
    scale: float
    above: float
    below: float
    face: str = "PROSE_BOLD"


HEADINGS: tuple[Heading, ...] = (
    Heading(1, 22 / 16, 0.70, 0.30),
    Heading(2, 19 / 16, 0.70, 0.30),
    Heading(3, 17 / 16, 0.60, 0.25),
    Heading(4, 1.00, 0.50, 0.20),
    Heading(5, 1.00, 0.50, 0.20, "PROSE_BOLD_ITALIC"),
    Heading(6, 1.00, 0.50, 0.20, "PROSE_ITALIC"),
)

PARAGRAPH_GAP_EM = 0.45
"""Space below a paragraph, in ems of the paragraph's font size (and below a table)."""

CODE_GAP_EM = 0.40
"""Space above and below a fenced block, and above a table."""

SELECTION_ALPHA = 0.35
"""imscribe's `highlight` (a selection): `focus` at this alpha."""

FILL_ALPHA = 0.10
"""A diff's added/removed band, and a diff header's fill: the role at this alpha."""

EMPHASIS_ALPHA = 0.20
"""A diff's changed-word emphasis: the role at this alpha."""


@dataclass(frozen=True, slots=True)
class RenderingConfig:
    """
    How text is set: the whole of imfeel's imscribe default, as data.

    `body_px` is the UI font's size times `scale` (half-up), and every role's
    pixel height is that plus its step. `align` and `spacing` are imscribe's
    `Align` and `Spacing` member names: **pptmstr overrides imscribe's defaults**
    (`JUSTIFY`, `EXTRA_SPACE_ONLY`) with `LEFT` and `FRENCH`, and so does imfeel.
    """

    body_px: float = UI_FONT_PX
    scale: float = 1.0
    roles: tuple[tuple[Role, RoleStyle], ...] = tuple(ROLE_DEFAULTS.items())
    align: str = "LEFT"
    spacing: str = "FRENCH"

    def style(self, role: Role) -> RoleStyle:
        for key, value in self.roles:
            if key is role:
                return value
        return ROLE_DEFAULTS[role]

    @property
    def live_body_px(self) -> float:
        """The pixel height of running text: the UI font's, times the scale."""
        if self.scale == 1.0:
            return self.body_px
        return max(1.0, _half_up(self.body_px * self.scale))


DEFAULT_RENDERING = RenderingConfig()


def role_px(role: Role, config: RenderingConfig = DEFAULT_RENDERING) -> float:
    """The pixel height a role's text is set at: the body's, plus the role's step."""
    return max(1.0, config.live_body_px + config.style(role).step)


def role_pitch(
    role: Role, config: RenderingConfig = DEFAULT_RENDERING, tall: float | None = None
) -> float:
    """
    A role's line pitch in whole pixels: `LEADING` times the role's pixel height.

    `tall` is the height to take it of, for a heading level's own size.
    """
    return max(1.0, _half_up((role_px(role, config) if tall is None else tall) * LEADING[role]))


def heading_px(heading: Heading, config: RenderingConfig = DEFAULT_RENDERING) -> float:
    """A heading level's pixel height: the heading role's, times the level's scale, half-up."""
    return max(1.0, _half_up(role_px(Role.HEADING, config) * heading.scale))


# -- imscribe, configured ----------------------------------------------------------------


def imscribe_palette(palette: Palette, *, ink: RGBA | None = None) -> Any:
    """
    imscribe's `Palette` for an imfeel one, role for role (pptmstr `themes.build_palette`).

    page = `panel`; ink = `text`; rule = `border`; highlight (selection) = `focus`
    at 0.35; link = `accent`; headings = `accent`; quote = `text_dim`; code =
    `diff_context`. In a diff: add / remove / context / meta from `diff_add` /
    `diff_remove` / `diff_context` / `text`; the bands behind added and removed
    lines are the same two colours at 0.10 and their emphasis at 0.20; the `+`/`-`
    gutter is `text` (one ink for both, which is what tells them apart without
    hue); headers and the current match are `accent` (header fill at 0.10);
    warnings `warn`.

    With `ink`, every block is drawn in that one colour; links, rules and the
    diff colours stay.
    """
    from imscribe import BlockKind, DiffPalette
    from imscribe import Palette as ScribePalette

    def packed(colour: RGBA, alpha: float | None = None) -> int:
        return to_u32(colour if alpha is None else with_alpha(colour, alpha))

    base = ScribePalette(
        page=packed(palette.panel),
        ink=packed(palette.text),
        rule=packed(palette.border),
        highlight=packed(palette.focus, SELECTION_ALPHA),
        link=packed(palette.accent),
        diff=DiffPalette(
            add=packed(palette.diff_add),
            remove=packed(palette.diff_remove),
            context=packed(palette.diff_context),
            meta=packed(palette.text),
            add_fill=packed(palette.diff_add, FILL_ALPHA),
            remove_fill=packed(palette.diff_remove, FILL_ALPHA),
            add_emphasis=packed(palette.diff_add, EMPHASIS_ALPHA),
            remove_emphasis=packed(palette.diff_remove, EMPHASIS_ALPHA),
            gutter=packed(palette.text),
            header=packed(palette.accent),
            header_fill=packed(palette.accent, FILL_ALPHA),
            warning=packed(palette.warn),
            current=packed(palette.accent),
        ),
    )
    roles_ink = {BlockKind[f"HEADING_{h.level}"]: packed(palette.accent) for h in HEADINGS}
    roles_ink[BlockKind.QUOTE] = packed(palette.text_dim)
    roles_ink[BlockKind.CODE] = packed(palette.diff_context)
    scribe = base.with_roles(roles_ink)
    if ink is not None:
        scribe = replace(scribe, ink=packed(ink), roles=())
    return scribe


def _bold_monospace() -> bool:
    """Whether imscribe was given a bold monospace file; without one bold code loses its columns."""
    from imscribe import Face, registered_fonts

    return Face.CODE_BOLD in registered_fonts()


def _faces(slot: Slot) -> Any:
    """The face table of a theme whose running text is in `slot`."""
    from imscribe import Face, Faces

    bold = Face.CODE_BOLD if _bold_monospace() else Face.CODE
    return Faces.mono(bold=bold) if slot is Slot.MONOSPACE else Faces(code_bold=bold)


def _sized(style: Any, face: Any, tall: float, pitch: float) -> Any:
    """A block style in `face`, `tall` pixels high, baselines `pitch` pixels apart."""
    from imscribe import em_size_for_pixel_height, sp_from_px

    size = sp_from_px(em_size_for_pixel_height(face, tall))
    return replace(style, font=replace(style.font, face=face, size=size), leading=sp_from_px(pitch))


def imscribe_theme(config: RenderingConfig = DEFAULT_RENDERING) -> Any:
    """
    imscribe's `Theme` for a markdown document set as `config` says (pptmstr `themes._build`).

    The library builds a theme from one body size and one face table, and reads a
    block's family off the block's own face; so each block kind is given the face
    of its role's slot, which is what lets a monospace heading stand over
    proportional prose in one document. Fenced code is set at its own role's pixel
    height (sized in ems of proportional prose it would come out shorter than the
    chrome beside it). The theme's face table is the proportional one whatever
    prose is set in: a code span in a proportional block is then the monospace.

    What the library does not take from a role: an inline code span has no size of
    its own, and a line holding a taller glyph is taller than its neighbours, so a
    pitch here is what the library is asked for and not a promise about every line.
    """
    from imscribe import Align, BlockKind, Face, Spacing, Theme

    prose = config.style(Role.PROSE)
    base = Theme.at_pixel_height(
        role_px(Role.PROSE, config),
        faces=_faces(prose.slot),
        align=Align[config.align],
        spacing=Spacing[config.spacing],
    )
    blocks = dict(base.blocks)
    em_size = blocks[BlockKind.PARAGRAPH].font.size
    for kind in (
        BlockKind.PARAGRAPH,
        BlockKind.BULLET_ITEM,
        BlockKind.ORDERED_ITEM,
        BlockKind.QUOTE,
        BlockKind.RULE,
    ):
        blocks[kind] = _sized(
            blocks[kind],
            blocks[kind].font.face,
            role_px(Role.PROSE, config),
            role_pitch(Role.PROSE, config),
        )
    blocks[BlockKind.PARAGRAPH] = replace(
        blocks[BlockKind.PARAGRAPH], space_below=round(em_size * PARAGRAPH_GAP_EM)
    )

    heading_slot = config.style(Role.HEADING).slot
    for heading in HEADINGS:
        kind = BlockKind[f"HEADING_{heading.level}"]
        tall = heading_px(heading, config)
        if heading_slot is Slot.PROPORTIONAL:
            face = Face[heading.face]
        else:
            face = Face.CODE_BOLD if heading.level < 6 and _bold_monospace() else Face.CODE
        sized = _sized(blocks[kind], face, tall, role_pitch(Role.HEADING, config, tall))
        size = sized.font.size
        blocks[kind] = replace(
            sized, space_above=round(size * heading.above), space_below=round(size * heading.below)
        )

    blocks[BlockKind.CODE] = replace(
        _sized(
            blocks[BlockKind.CODE],
            Face.CODE,
            role_px(Role.CODE_BLOCK, config),
            role_pitch(Role.CODE_BLOCK, config),
        ),
        space_above=round(em_size * CODE_GAP_EM),
        space_below=round(em_size * CODE_GAP_EM),
    )

    cell = Face.CODE if config.style(Role.TABLE).slot is Slot.MONOSPACE else Face.PROSE
    blocks[BlockKind.TABLE] = replace(
        _sized(
            blocks[BlockKind.TABLE],
            cell,
            role_px(Role.TABLE, config),
            role_pitch(Role.TABLE, config),
        ),
        space_above=round(em_size * CODE_GAP_EM),
        space_below=round(em_size * PARAGRAPH_GAP_EM),
    )
    return replace(base, blocks=blocks, faces=_faces(Slot.PROPORTIONAL))


# -- formulas ------------------------------------------------------------------------------

FORMULA_SCALE = 2.0
"""
How many times its text's size a display formula is set at when nothing stops it
(pptmstr `ui/typeset/views.py:FORMULA_SCALE`: formulas set at the body's size read as
undersized next to how legible math glyphs are on screen, a finding the operator
reported on 2026-10-22).
"""

FORMULA_LINES = 5.0
"""
The tallest a display formula is set, in lines of its theme's paragraphs, unless that
is less than its height at 1 (pptmstr `views.FORMULA_LINES`).
"""

FORMULA_AIR = 0.5
"""Space above and below a display formula at 1, in lines of its style (pptmstr `FORMULA_AIR`)."""

FORMULA_AIR_PER_SCALE = 0.25
"""Lines of air gained per step of scale over 1 (pptmstr `FORMULA_AIR_PER_SCALE`)."""

FORMULA_SCALE_STEPS = 8
"""A scale is a whole number of eighths, rounded down (pptmstr `_SCALE_STEPS`)."""

_MEASURE_WIDTH_PX = 100_000.0
"""The measure a formula is measured at: wide enough that it is never wrapped."""

_FENCE = re.compile(r"^( {0,3})(`{3,}|~{3,})[ \t]*([^\n]*?)[ \t]*$")


def formula_scale(size: tuple[float, float, float], measure: float | None = None) -> float:
    """
    The scale a display formula is set at: `FORMULA_SCALE`, stepped down until it is
    no wider than `measure` and no taller than `FORMULA_LINES` of its theme's lines,
    and never below 1 (pptmstr `views.formula_scale`, same arithmetic).

    `size` is its width and height at scale 1 and the line height, in pixels. One not
    measured (a zero width or height) is set at 1. A formula already wider than the
    measure at 1 is set at 1 and runs past it. `measure=None` fits to nothing.
    """
    wide, tall, line = size
    if not (wide > 0.0 and tall > 0.0):
        return 1.0
    scale = FORMULA_SCALE
    if line > 0.0:
        scale = min(scale, FORMULA_LINES * line / tall)
    if measure is not None:
        scale = min(scale, measure / wide)
    return max(1.0, math.floor(scale * FORMULA_SCALE_STEPS) / FORMULA_SCALE_STEPS)


def math_fences_as_display(source: str) -> str:
    """
    `source` with each top-level ```` ```math ```` fence written as a `$$` block.

    imscribe reads `$$...$$` and `$...$` once math is on, but a ```` ```math ````
    fence is a code block to it, and pptmstr's apps write math as fences. A fence whose
    info string is exactly `math` (a backtick or tilde fence, indented at most three
    spaces) becomes `$$`, its body, `$$`, **line for line**, so the line numbers
    `MarkdownDocument.sources` records are the author's. A fence that is inside another
    fence, a quote or a list item is left alone (it is code there, as CommonMark has it),
    and so is one whose body has a line that is only `$$` (it would end the block early).
    An unclosed fence is closed at the end of the text, as CommonMark closes it.
    """
    lines = source.splitlines(keepends=True)
    out: list[str] = []
    index = 0
    while index < len(lines):
        opening = _FENCE.match(lines[index].rstrip("\r\n"))
        if opening is None or (opening.group(2)[0] == "`" and "`" in opening.group(3)):
            out.append(lines[index])
            index += 1
            continue
        indent, marker, info = opening.groups()
        end = index + 1
        while end < len(lines):
            closing = _FENCE.match(lines[end].rstrip("\r\n"))
            if (
                closing is not None
                and closing.group(2)[0] == marker[0]
                and len(closing.group(2)) >= len(marker)
                and not closing.group(3)
            ):
                break
            end += 1
        body = lines[index + 1 : end]
        closed = end < len(lines)
        stop = end + 1 if closed else end
        if info != "math" or any(line.strip() == "$$" for line in body):
            out.extend(lines[index:stop])
        else:
            newline = "\r\n" if lines[index].endswith("\r\n") else "\n"
            out.append(f"{indent}$${newline}")
            out.extend(body)
            if body and not body[-1].endswith(("\n", "\r")):
                out.append(newline)
            tail = lines[end][len(lines[end].rstrip("\r\n")) :] if closed else ""
            out.append(f"{indent}$${tail}")
        index = stop
    return "".join(out)


def _formula_size(block: Any, theme: Any) -> tuple[float, float, float] | None:
    """
    A display-formula block's width and height at scale 1 and its theme's paragraph line
    height, in pixels, as imscribe's own typesetter lays it out. `None` where the library
    is not ready (nothing is drawn then either) or cannot say.
    """
    try:
        from imscribe import BlockKind, px_from_sp, typesetter

        if not typesetter.ready():
            return None
        native = typesetter.module()
        if native is None:
            return None
        runs = [native.Run(*run) for run in block.runs]
        with native.Paragraph() as paragraph:
            paragraph.set_text(block.text, runs)
            paragraph.layout(_MEASURE_WIDTH_PX, typesetter.base_style(theme))
            lines = paragraph.lines()
        line = float(px_from_sp(theme.style(BlockKind.PARAGRAPH).leading, theme.px_per_inch))
    except Exception:
        return None
    if not lines:
        return None
    left = min(float(row.min[0]) for row in lines)
    right = max(float(row.max[0]) for row in lines)
    top = min(float(row.min[1]) for row in lines)
    foot = max(float(row.max[1]) for row in lines)
    return right - left, foot - top, line


def _is_display_formula(block: Any) -> bool:
    """Whether a block is nothing but one display formula that was set."""
    found: Any = getattr(block, "formulas", ())
    return (
        len(found) == 1
        and found[0].display
        and found[0].state == "set"
        and (found[0].start, found[0].end) == (0, len(block.text))
    )


def read_markdown(
    source: str,
    theme: Any,
    *,
    measure: float | None = None,
    reader: Any = None,
    references: bool = True,
) -> Any:
    """
    imscribe's `parse_markdown` with imfeel's defaults: **formulas on**.

    The convention for reading a markdown document an app hands to a `TypesetView`:
    `$...$` (inline) and `$$...$$` (display) are typeset, so is a ```` ```math ````
    fence (`math_fences_as_display`), and a display formula is set at `FORMULA_SCALE`
    times its text, stepped down to fit `FORMULA_LINES` lines and, with `measure`, a
    width in pixels (`formula_scale`). The air above and below a scaled formula grows
    with its scale (`FORMULA_AIR`, `FORMULA_AIR_PER_SCALE`).

    imscribe sets a formula in `Face.MATH`, which `load_fonts` loads. A formula the
    library refuses is shown as its source, in the code face (the library's rule).
    Scaling needs imscribe ready (it measures with the library's typesetter): where it
    is not, formulas are read and left at scale 1. `reader` and `references` are
    imscribe's, unchanged. Returns imscribe's `MarkdownDocument`.

    Not covered: a `math` fence inside a quote or list item stays code; a formula's
    scale is fitted to `measure` when this is called, so a pane that is later resized
    keeps the scale it was read with. A mermaid fence is code (no imscribe or imtypeset
    renderer).
    """
    from imscribe import parse_markdown

    document = parse_markdown(
        math_fences_as_display(source), theme, math=True, references=references, reader=reader
    )
    blocks = tuple(_scaled(block, theme, measure) for block in document.blocks)
    return replace(document, blocks=blocks)


def _scaled(block: Any, theme: Any, measure: float | None) -> Any:
    """A display-formula block set at its `formula_scale`; any other block unchanged."""
    if not _is_display_formula(block):
        return block
    size = _formula_size(block, theme)
    if size is None:
        return block
    scale = formula_scale(size, measure)
    air = round(block.style.leading * (FORMULA_AIR + FORMULA_AIR_PER_SCALE * (scale - 1.0)))
    style = replace(block.style, space_above=air, space_below=block.style.space_below + air)
    runs = tuple(run._replace(scale=scale) for run in block.runs)
    return replace(block, runs=runs, style=style)


# -- loading -------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Fonts:
    """
    What `load_fonts` made. Held by the caller: imfeel keeps no font state of its own.

    `body` and `bold` are `None` where the file could not be loaded (a missing
    asset is not fatal: `imgui.push_font(None, size)` keeps the current face).
    `typeset` is whether imscribe's faces loaded (`imscribe.ready()`), `math` whether
    the math face is among them (`math_ready`): formulas need it.
    """

    body: imgui.ImFont | None
    bold: imgui.ImFont | None
    typeset: bool
    math: bool = False


def load_ui_fonts() -> tuple[imgui.ImFont | None, imgui.ImFont | None]:
    """
    The chrome's faces, through hello_imgui: Inconsolata Medium at 16 px with
    FontAwesome 6 icons merged, then the vendored Inconsolata Bold with none.
    Returns `(body, bold)`, each `None` if its load failed.

    **Call it from hello_imgui's `load_additional_fonts` callback**, not from
    `main()` (fonts are built after the backend exists and before the first
    frame) and never from `post_init` (the runner empties the atlas before that
    callback). **The body face must load first**: `Fonts[0]` is the application
    default at `NewFrame`, so whichever loads first becomes the UI font
    everywhere. hello_imgui applies the DPI factor, so nothing here hard-codes 2x.

    FontAwesome 6 is selected explicitly: the merge defaults to FontAwesome 4,
    which stops near U+F2E0 and renders newer icons as tofu.
    """
    from imgui_bundle import hello_imgui

    hello_imgui.add_assets_search_path(str(ASSETS_DIR))
    hello_imgui.get_runner_params().callbacks.default_icon_font = (
        hello_imgui.DefaultIconFont.font_awesome6
    )
    body = _load_face(UI_FONT_ASSET, icons=True)
    bold = _load_face(BOLD_FONT_ASSET, icons=False)
    return body, bold


def _load_face(asset: str, *, icons: bool) -> imgui.ImFont | None:
    from imgui_bundle import hello_imgui

    try:
        if icons:
            return hello_imgui.load_font_ttf_with_font_awesome_icons(asset, UI_FONT_PX)
        return hello_imgui.load_font_ttf(asset, UI_FONT_PX)
    except Exception:
        return None


def load_typeset_fonts(bold: Path | None = BOLD_FILE) -> bool:
    """
    Give imscribe its faces in the current ImGui context. True when it can draw.

    Registers the vendored bold monospace as `Face.CODE_BOLD` (only where the
    registry does not already say so: a registration drops what the library read
    from a font file), then `imscribe.load_fonts` for **every** `Face`, `Face.MATH`
    included (that is the library's default too; it is named here because formulas
    are on by default, `read_markdown`, and `math_ready` tells whether the face is
    there). Call it **after** the UI
    font, at the end of the same callback: imscribe puts a proportional face and
    a second Inconsolata without icons on the atlas, and either one as `Fonts[0]`
    would become the font of every widget.

    Never raises: an imscribe that is absent or refuses answers `False`.
    """
    try:
        import imscribe
        from imscribe import Face, register_font, registered_fonts

        if bold is not None and bold.is_file():
            held = registered_fonts()
            if held.get(Face.CODE_BOLD) != bold.resolve():
                register_font(Face.CODE_BOLD, bold.resolve())
        return bool(imscribe.load_fonts(faces=tuple(Face))) and bool(imscribe.ready())
    except Exception:
        return False


def math_ready() -> bool:
    """
    Whether imscribe has a font for `Face.MATH` in the current ImGui context: what a
    formula is set in. `False` where imscribe is not ready.
    """
    try:
        from imscribe import Face, typesetter

        return bool(typesetter.ready()) and typesetter.font(Face.MATH) is not None
    except Exception:
        return False


def load_fonts() -> Fonts:
    """
    The whole load, in pptmstr's order: the UI faces (`load_ui_fonts`), then
    imscribe's (`load_typeset_fonts`, only behind a body face that loaded).

    Call it from hello_imgui's `load_additional_fonts` callback. Loaded whatever
    the app later does with typeset text: pptmstr measured 21 ms under Xvfb and
    llvmpipe, so switching typeset text on is a setting and not a load into an
    atlas in use.
    """
    body, bold = load_ui_fonts()
    typeset = load_typeset_fonts() if body is not None else False
    return Fonts(body=body, bold=bold, typeset=typeset, math=typeset and math_ready())
