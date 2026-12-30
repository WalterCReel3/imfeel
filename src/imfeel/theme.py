"""
`apply_style` and the palette context.

**`apply_style(palette)` pushes a palette into `ImGuiStyle`, once.** ImGuiStyle is
global mutable state that persists across frames, unlike almost everything else
in immediate mode: set it at startup and when the theme changes, never per
frame. It needs an ImGui context (call it from a hello_imgui callback), not a
frame.

**Keyboard navigation is not touched, on purpose.** pptmstr keeps it off because
Space or Enter on a focused button would press Approve or Run; `apply_style`
never writes `io.config_flags`, so whatever the host chose stands (Dear ImGui's
default is off). The nav cursor is still coloured, for hosts that turn it on.

**The current palette is a context variable, not a module global.** A panel asks
`current_palette()`; an app (or a test) sets it for a scope with
`use_palette(palette)`. Every component also takes an explicit `palette=`, and
that wins. There is no `P` for panels to import: pptmstr and orbital both have
one, and both had to build a proxy object to make a theme switch reach modules
that had already imported it.

Metrics are in ems of the UI font (`fonts.BASE_FONT_PX`, 16 px) and converted at
`scale`: at `scale=1.0` they are exactly pptmstr's pixels (docs/DEFAULTS.md 3.3).

**An app supplies its own metrics beside its palette:** `apply_style(palette, metrics=...)`
takes a `StyleMetrics`, a frozen value (`METRICS` is pptmstr's, the default;
`ORBITAL_METRICS` is orbital's; `METRIC_SETS` names both). `StyleMetrics.with_` makes a
variant. Metrics are data like a palette: nothing reads them from a global, and they
never touch `io.config_flags`.
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from types import MappingProxyType

from imgui_bundle import imgui

from .fonts import BASE_FONT_PX
from .palette import (
    APART_FLOOR,
    BAR_FLOOR,
    BAR_ON_FILL_FLOOR,
    DEFAULT_PALETTE,
    FRAME_FLOOR,
    HOVERED_FLOOR,
    RGBA,
    SELECTED_FLOOR,
    TEXT_FLOOR,
    Palette,
    button_colours,
    composite,
    contrast_ratio,
    header_colours,
    header_surfaces,
    link_inks,
    mix,
    scrollbar_alphas,
    to_imvec4,
    with_alpha,
)

# -- metrics, in ems -------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class StyleMetrics:
    """
    The `ImGuiStyle` sizes imfeel sets, in ems of the UI font (pixels at 16 in
    the comments). A frozen value, so it is hashable and the demo prints exactly what is
    applied; `with_` makes a changed copy. The defaults are pptmstr's (`METRICS`).
    """

    window_padding: tuple[float, float] = (0.5, 0.5)  # (8, 8)
    frame_padding: tuple[float, float] = (0.5625, 0.375)  # (9, 6): a button is 28 px tall
    item_spacing: tuple[float, float] = (0.5, 0.375)  # (8, 6)
    cell_padding: tuple[float, float] = (0.375, 0.1875)  # (6, 3)
    frame_rounding: float = 0.3125  # 5 (also grab and tab rounding, unless set below)
    popup_rounding: float = 0.25  # 4
    scrollbar_rounding: float = 0.5  # 8
    scrollbar_size: float = 1.0  # 16
    scrollbar_padding: float = 0.1875  # 3
    grab_min_size: float = 0.625  # 10
    window_border_size: float = 1.0  # px, not ems: a hairline stays a hairline
    child_border_size: float = 1.0  # px; `outlined` palettes: 2
    child_border_size_outlined: float = 2.0
    outline_size: float = 1.0  # px: frame and popup border on an `outlined` palette
    # Added after 0.1.0, so after every 0.1.0 field: a positional `StyleMetrics(...)` written
    # against 0.1.0 keeps its meaning.
    grab_rounding: float = 0.3125  # 5
    tab_rounding: float = 0.3125  # 5
    frame_border_size: float = 0.0  # px; an `outlined` palette raises it to `outline_size`
    popup_border_size: float = 0.0  # px; likewise

    def with_(self, **changes: object) -> StyleMetrics:
        """A copy with `changes` (field names as keywords); an unknown name is a `TypeError`."""
        return replace(self, **changes)  # type: ignore[arg-type]


METRICS = StyleMetrics()
"""pptmstr's metrics: what `apply_style` applies unless given others."""

ORBITAL_METRICS = StyleMetrics(
    window_padding=(0.5, 0.5),  # orbital.theme:apply_style window_padding ImVec2(8, 8)
    frame_padding=(0.4375, 0.25),  # frame_padding ImVec2(7, 4)
    item_spacing=(0.5, 0.3125),  # item_spacing ImVec2(8, 5)
    cell_padding=(0.375, 0.1875),  # cell_padding ImVec2(6, 3)
    frame_rounding=0.125,  # frame_rounding 2.0
    grab_rounding=0.125,  # grab_rounding 2.0
    tab_rounding=0.0,  # tab_rounding 0.0
    popup_rounding=0.1875,  # not set by orbital: 3 px from hello_imgui's default theme
    scrollbar_rounding=0.0,  # scrollbar_rounding 0.0
    scrollbar_size=0.75,  # scrollbar_size 12.0
    scrollbar_padding=0.125,  # not set by orbital: the same, 2
    grab_min_size=0.625,  # grab_min_size 10.0
    window_border_size=1.0,  # window_border_size 1.0
    frame_border_size=1.0,  # frame_border_size 1.0
    popup_border_size=1.0,  # not set by orbital: the same, 1
    child_border_size=1.0,  # not set by orbital: the same, 1
)
"""
orbital's metrics, in ems of imfeel's 16 px UI font (so exactly orbital's pixels at
`scale=1.0`). Source: `orbital/theme.py: apply_style` (`~/Source/orbital`, read only), which
sets window_rounding 0, child_rounding 0, frame_rounding 2, grab_rounding 2, tab_rounding 0,
scrollbar_rounding 0, window_border_size 1, frame_border_size 1, window_padding (8, 8),
frame_padding (7, 4), item_spacing (8, 5), cell_padding (6, 3), scrollbar_size 12 and
grab_min_size 10. What it leaves unset (popup_rounding, scrollbar_padding, popup_border_size,
child_border_size) it gets from hello_imgui, which orbital runs under with its default
`RunnerParams` (`orbital/app.py` never sets `imgui_window_params.tweaked_theme`, so the theme is
`ImGuiTheme_.darcula_darker`). Measured headless on imgui-bundle 1.92.900
(`hello_imgui.apply_tweaked_theme(RunnerParams().imgui_window_params.tweaked_theme)` on a fresh
context): popup_rounding 3, scrollbar_padding 2, popup_border_size 1, child_border_size 1. The
last three are also Dear ImGui's own defaults; popup_rounding is not (stock 0). Not measured:
orbital itself running (that hello_imgui applies the theme before orbital's `post_init` styles
over it is read, not run). orbital's are pixels with no font behind them; here they are ems of
imfeel's 16 px base font (`BASE_FONT_PX`), so they are orbital's pixels exactly at
`scale=1.0`, whatever font the app's text uses.
"""

METRIC_SETS: Mapping[str, StyleMetrics] = MappingProxyType(
    {"pptmstr": METRICS, "orbital": ORBITAL_METRICS}
)
"""The shipped metrics by name, as `palette.THEMES` is the shipped palettes."""

MODAL_DIM = (0.0, 0.0, 0.0, 0.45)
"""
The dim behind a modal: literal black at 0.45, the one colour here that is not a
palette role. A dim has to darken in every theme, and any role taken from the
palette is the page colour, which on a light theme would wash the page out.
"""

TRANSPARENT = (0.0, 0.0, 0.0, 0.0)


def _px(ems: float, scale: float) -> float:
    """`ems` of the base font as whole pixels at `scale` (half-up, as ImGui rounds)."""
    return float(math.floor(ems * BASE_FONT_PX * scale + 0.5))


def style_colours(palette: Palette) -> tuple[tuple[imgui.Col_, RGBA], ...]:
    """
    Every `Col_` slot `apply_style` sets, with the colour it gets. Pure: no context needed.

    `dim(c, a)` is the colour with alpha `a`; `button*` come from `button_tint`
    (`palette.button_colours`); the scrollbar's track and grab are translucent
    (`palette.scrollbar_alphas`); `text_link` is the link's rest ink.
    """
    c = imgui.Col_
    p = palette
    track, grab = scrollbar_alphas(p)
    buttons = button_colours(p)
    header = header_colours(p)
    return (
        (c.text, p.text),
        (c.text_disabled, p.text_dim),
        (c.window_bg, p.bg),
        (c.child_bg, p.panel),
        (c.popup_bg, p.panel_alt),
        (c.modal_window_dim_bg, MODAL_DIM),
        (c.border, p.border),
        (c.border_shadow, TRANSPARENT),
        (c.frame_bg, p.dock_well),
        (c.frame_bg_hovered, with_alpha(p.accent, 0.18)),
        (c.frame_bg_active, with_alpha(p.accent, 0.28)),
        (c.title_bg, p.panel),
        (c.title_bg_active, p.panel_alt),
        (c.title_bg_collapsed, p.panel),
        (c.menu_bar_bg, p.panel),
        (c.scrollbar_bg, with_alpha(p.text, track)),
        (c.scrollbar_grab, with_alpha(p.text_dim, grab)),
        (c.scrollbar_grab_hovered, with_alpha(p.accent, 0.5)),
        (c.scrollbar_grab_active, p.accent),
        (c.check_mark, p.accent),
        (c.text_link, link_inks(p).rest),
        (c.slider_grab, p.accent),
        (c.slider_grab_active, p.focus),
        (c.button, buttons.rest),
        (c.button_hovered, buttons.hovered),
        (c.button_active, buttons.active),
        (c.header, header.selected),
        (c.header_hovered, header.hovered),
        (c.header_active, header.active),
        (c.separator, p.border),
        (c.separator_hovered, p.accent),
        (c.separator_active, p.focus),
        (c.resize_grip, with_alpha(p.border, 0.6)),
        (c.resize_grip_hovered, p.accent),
        (c.resize_grip_active, p.focus),
        (c.tab, p.panel),
        (c.tab_hovered, with_alpha(p.accent, 0.3)),
        (c.tab_selected, p.panel_alt),
        (c.tab_dimmed, p.panel),
        (c.tab_dimmed_selected, p.panel_alt),
        (c.table_header_bg, p.panel_alt),
        (c.table_border_strong, p.border),
        (c.table_border_light, with_alpha(p.border, 0.5)),
        (c.table_row_bg, TRANSPARENT),
        (c.table_row_bg_alt, with_alpha(p.panel_alt, 0.35)),
        (c.text_selected_bg, with_alpha(p.focus, 0.35)),
        (c.nav_cursor, p.focus),
        (c.docking_preview, with_alpha(p.accent, 0.5)),
        (c.docking_empty_bg, p.bg),
    )


def apply_style(
    palette: Palette,
    *,
    metrics: StyleMetrics = METRICS,
    scale: float = 1.0,
    scale_fonts: bool | None = None,
    style: imgui.Style | None = None,
) -> None:
    """
    Push `palette` and `metrics` into `ImGuiStyle` (the current context's, or `style`), once.

    `metrics` defaults to pptmstr's (`METRICS`); `ORBITAL_METRICS` or a `with_` copy is how an
    app supplies its own. Rounding is flat frames at 0.3125 em with popups at 0.25,
    scrollbars 0.5; no rounding on windows and children. An `outlined` palette (high
    contrast) keeps an outline of `metrics.outline_size` on frames and popups and a 2 px child
    border; a frame or popup border the metrics ask for themselves (`frame_border_size`,
    `popup_border_size`: orbital's) is kept, the larger of the two. The others have
    none, and tell a field from its pane by `dock_well` and a button by its tint.

    `scale` multiplies every em value (1.0 is pptmstr's pixels at a 16 px font) **and the
    fonts**, by `scale_fonts`: `None` (the default) sets `style.font_scale_main` to `scale`
    only when `scale != 1.0`, so `apply_style(palette)` leaves a `font_scale_main` the host set
    (a "Font scale" slider, say) alone, as 0.1.0 did; `True` always sets it (how an app goes
    from 2.0 back to 1.0); `False` never does. When it is set,
    Dear ImGui's own text (labels, `fonts.em`, `small_button`'s 0.875 em text, anything pushed
    with `push_font(None, size)`) grows with the padding it sits in. It
    **leaves typeset text alone**: an imscribe view sets its text at the sizes of the
    `Theme` it is given, in Dear ImGui's units, and does not follow `font_scale_main`
    (imscribe `theme` module docstring, "Which size a theme expects"); a host scales it by
    building `imscribe_theme(RenderingConfig(scale=scale))` again. `scale_fonts=False`
    scales sizes only. `scale` is **not** the DPI factor. hello_imgui applies that to fonts
    through `style.font_scale_dpi`, which multiplies with `font_scale_main`; it also calls
    `ScaleAllSizes(dpi)` on the style, and `apply_style` then overwrites those sizes with its
    own unscaled pixels, so on a HiDPI display the sizes lose that factor while the fonts keep
    it (a limitation from 0.1.0, not fixed here). To keep them in step, call
    `apply_style(palette, scale=dpi, scale_fonts=False)`: the sizes follow the DPI and the
    fonts are left to hello_imgui. Do **not** pass the DPI in `scale` with the default
    `scale_fonts`: that sets `font_scale_main` to the DPI as well, and Dear ImGui multiplies it
    with `font_scale_dpi` (`GetFontSize() == FontSizeBase * FontScaleMain * FontScaleDpi`, the
    `imgui/__init__.pyi` stub), so text comes out at the DPI squared. Read from the stubs, not
    verified on a real HiDPI display.

    Does not touch `io.config_flags`, so keyboard navigation stays as the host
    chose it (off by default; pptmstr keeps it off on purpose).
    """
    if not scale > 0.0:
        raise ValueError(f"scale must be positive, got {scale!r}")
    target = imgui.get_style() if style is None else style
    m = metrics
    outlined = palette.outlined

    def px2(pair: tuple[float, float]) -> imgui.ImVec2:
        return imgui.ImVec2(_px(pair[0], scale), _px(pair[1], scale))

    target.window_rounding = 0.0
    target.child_rounding = 0.0
    target.frame_rounding = _px(m.frame_rounding, scale)
    target.grab_rounding = _px(m.grab_rounding, scale)
    target.tab_rounding = _px(m.tab_rounding, scale)
    target.popup_rounding = _px(m.popup_rounding, scale)
    target.scrollbar_rounding = _px(m.scrollbar_rounding, scale)
    target.window_border_size = m.window_border_size
    target.popup_border_size = max(m.popup_border_size, m.outline_size if outlined else 0.0)
    target.frame_border_size = max(m.frame_border_size, m.outline_size if outlined else 0.0)
    target.child_border_size = m.child_border_size_outlined if outlined else m.child_border_size
    target.window_padding = px2(m.window_padding)
    target.frame_padding = px2(m.frame_padding)
    target.item_spacing = px2(m.item_spacing)
    target.cell_padding = px2(m.cell_padding)
    target.scrollbar_size = _px(m.scrollbar_size, scale)
    target.scrollbar_padding = _px(m.scrollbar_padding, scale)
    target.grab_min_size = _px(m.grab_min_size, scale)
    if scale_fonts or (scale_fonts is None and scale != 1.0):
        target.font_scale_main = scale

    for slot, colour in style_colours(palette):
        target.set_color_(slot, to_imvec4(colour))


# -- the combo audit --------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Contrast:
    """One measured pair of the combo audit: `ratio` against `floor` (None: reported only)."""

    name: str
    ratio: float
    floor: float | None

    @property
    def ok(self) -> bool:
        return self.floor is None or self.ratio >= self.floor


def combo_contrasts(palette: Palette) -> tuple[Contrast, ...]:
    """
    Every colour pair of a combo, measured from what `style_colours` sets, as Dear ImGui draws
    it (a translucent fill composited on the surface behind it): the closed frame at rest and
    hovered, the arrow button, the popup, and a selected, hovered and held item.

    `floor` is the least the pair may read at (the `*_FLOOR` constants of `imfeel.palette`);
    `None` marks a pair reported for the audit and not held to a floor, with the reason in
    the name. "Worst" is over the surfaces a combo stands on: `bg` and `panel` for the
    frame, `header_surfaces` (the popup's fill and a pane's) for the items.
    """
    colours = {slot.name: colour for slot, colour in style_colours(palette)}

    def fill(name: str, ground: RGBA) -> RGBA:
        return composite(colours[name], ground)

    frame_grounds = (palette.bg, palette.panel)
    item_grounds = header_surfaces(palette)
    frame = colours["frame_bg"]
    popup = colours["popup_bg"]
    arrow = colours["button"]

    def worst(pairs: list[float]) -> float:
        return min(pairs)

    out: list[Contrast] = []

    def add(name: str, ratio: float, floor: float | None) -> None:
        out.append(Contrast(name, ratio, floor))

    add("frame rest / window", contrast_ratio(frame, palette.bg), FRAME_FLOOR)
    add("frame rest / pane", contrast_ratio(frame, palette.panel), FRAME_FLOOR)
    add(
        "frame hovered / worst surface",
        worst([contrast_ratio(fill("frame_bg_hovered", g), g) for g in frame_grounds]),
        1.25,
    )
    add(
        "frame hovered / frame rest (not floored: its hue differs)",
        worst([contrast_ratio(fill("frame_bg_hovered", g), frame) for g in frame_grounds]),
        None,
    )
    add("arrow button / frame", contrast_ratio(arrow, frame), 1.1)
    add("text / arrow button", contrast_ratio(palette.text, arrow), TEXT_FLOOR)
    add("text / frame", contrast_ratio(palette.text, frame), TEXT_FLOOR)
    add(
        "text / frame hovered",
        worst([contrast_ratio(palette.text, fill("frame_bg_hovered", g)) for g in frame_grounds]),
        TEXT_FLOOR,
    )
    add("popup / window (the combo outlines its popup)", contrast_ratio(popup, palette.bg), None)
    add("popup / pane (the combo outlines its popup)", contrast_ratio(popup, palette.panel), None)
    add("popup border / popup", contrast_ratio(palette.border, popup), 1.3)
    selected = colours["header"]
    add(
        "selected item / worst surface",
        worst([contrast_ratio(selected, g) for g in item_grounds]),
        SELECTED_FLOOR,
    )
    add(
        "hovered item / worst surface",
        worst([contrast_ratio(fill("header_hovered", g), g) for g in item_grounds]),
        HOVERED_FLOOR,
    )
    add(
        "held item / worst surface",
        worst([contrast_ratio(fill("header_active", g), g) for g in item_grounds]),
        HOVERED_FLOOR,
    )
    add(
        "selected item / hovered item (a light theme's is not floored: its hover is the stronger)",
        worst([contrast_ratio(selected, fill("header_hovered", g)) for g in item_grounds]),
        APART_FLOOR if palette.is_dark else None,
    )
    add(
        "held item / hovered item (not floored: its hue differs)",
        worst(
            [
                contrast_ratio(fill("header_active", g), fill("header_hovered", g))
                for g in item_grounds
            ]
        ),
        None,
    )
    add("text / selected item", contrast_ratio(palette.text, selected), TEXT_FLOOR)
    add(
        "text / hovered item",
        worst([contrast_ratio(palette.text, fill("header_hovered", g)) for g in item_grounds]),
        TEXT_FLOOR,
    )
    add(
        "text / held item",
        worst([contrast_ratio(palette.text, fill("header_active", g)) for g in item_grounds]),
        TEXT_FLOOR,
    )
    add("edge bar (focus) / popup", contrast_ratio(palette.focus, popup), BAR_FLOOR)
    add(
        "edge bar (focus) / selected item",
        contrast_ratio(palette.focus, selected),
        BAR_ON_FILL_FLOOR,
    )
    return tuple(out)


# -- the palette in force ---------------------------------------------------------------

_PALETTE: ContextVar[Palette] = ContextVar("imfeel_palette", default=DEFAULT_PALETTE)


def current_palette() -> Palette:
    """The palette set by the innermost `use_palette`, or the default (pptmstr's)."""
    return _PALETTE.get()


def resolve_palette(palette: Palette | None) -> Palette:
    """What a component draws with: its explicit `palette=` if given, else `current_palette()`."""
    return palette if palette is not None else _PALETTE.get()


@contextmanager
def use_palette(palette: Palette) -> Iterator[Palette]:
    """
    Make `palette` the current one for the `with` block (nests; restored on any exit).

        with use_palette(THEMES["pptmstr_light"]):
            imfeel.button("Go")           # drawn in the light palette

    A context variable, so it is per-thread and per-asyncio-task and nothing is
    shared between two apps in one process. It sets what *components* read; it does
    not touch `ImGuiStyle` (that is `apply_style`'s, and runs once).
    """
    token = _PALETTE.set(palette)
    try:
        yield palette
    finally:
        _PALETTE.reset(token)


__all__ = [
    "METRICS",
    "METRIC_SETS",
    "ORBITAL_METRICS",
    "Contrast",
    "MODAL_DIM",
    "StyleMetrics",
    "apply_style",
    "combo_contrasts",
    "current_palette",
    "mix",
    "resolve_palette",
    "style_colours",
    "use_palette",
]
