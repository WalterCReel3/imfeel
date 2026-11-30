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
  be `Fonts[0]`), then imscribe's faces behind it.

imscribe is imported inside the functions that use it, so this module imports
where imscribe cannot (its data is still readable).
"""

from __future__ import annotations

import enum
import math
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


# -- loading -------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Fonts:
    """
    What `load_fonts` made. Held by the caller: imfeel keeps no font state of its own.

    `body` and `bold` are `None` where the file could not be loaded (a missing
    asset is not fatal: `imgui.push_font(None, size)` keeps the current face).
    `typeset` is whether imscribe's faces loaded (`imscribe.ready()`).
    """

    body: imgui.ImFont | None
    bold: imgui.ImFont | None
    typeset: bool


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
    from a font file), then `imscribe.load_fonts()`. Call it **after** the UI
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
        return bool(imscribe.load_fonts()) and bool(imscribe.ready())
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
    return Fonts(body=body, bold=bold, typeset=typeset)
