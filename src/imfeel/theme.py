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
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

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
    the comments). A frozen value so the demo prints exactly what is applied.
    """

    window_padding: tuple[float, float] = (0.5, 0.5)  # (8, 8)
    frame_padding: tuple[float, float] = (0.5625, 0.375)  # (9, 6): a button is 28 px tall
    item_spacing: tuple[float, float] = (0.5, 0.375)  # (8, 6)
    cell_padding: tuple[float, float] = (0.375, 0.1875)  # (6, 3)
    frame_rounding: float = 0.3125  # 5 (also grab and tab rounding)
    popup_rounding: float = 0.25  # 4
    scrollbar_rounding: float = 0.5  # 8
    scrollbar_size: float = 1.0  # 16
    scrollbar_padding: float = 0.1875  # 3
    grab_min_size: float = 0.625  # 10
    window_border_size: float = 1.0  # px, not ems: a hairline stays a hairline
    child_border_size: float = 1.0  # px; `outlined` palettes: 2
    child_border_size_outlined: float = 2.0
    outline_size: float = 1.0  # px: frame and popup border on an `outlined` palette


METRICS = StyleMetrics()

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


def apply_style(palette: Palette, *, scale: float = 1.0, style: imgui.Style | None = None) -> None:
    """
    Push `palette` into `ImGuiStyle` (the current context's, or `style`), once.

    Rounding is flat frames at 0.3125 em with popups at 0.25, scrollbars 0.5; no
    rounding on windows and children. An `outlined` palette (high contrast) keeps
    a 1 px outline on frames and popups and a 2 px child border; the others have
    none, and tell a field from its pane by `dock_well` and a button by its tint.

    `scale` multiplies every em value (1.0 is pptmstr's pixels at a 16 px font).
    It is **not** the DPI factor: hello_imgui applies that to fonts itself.

    Does not touch `io.config_flags`, so keyboard navigation stays as the host
    chose it (off by default; pptmstr keeps it off on purpose).
    """
    if not scale > 0.0:
        raise ValueError(f"scale must be positive, got {scale!r}")
    target = imgui.get_style() if style is None else style
    m = METRICS
    outlined = palette.outlined

    def px2(pair: tuple[float, float]) -> imgui.ImVec2:
        return imgui.ImVec2(_px(pair[0], scale), _px(pair[1], scale))

    target.window_rounding = 0.0
    target.child_rounding = 0.0
    target.frame_rounding = _px(m.frame_rounding, scale)
    target.grab_rounding = _px(m.frame_rounding, scale)
    target.tab_rounding = _px(m.frame_rounding, scale)
    target.popup_rounding = _px(m.popup_rounding, scale)
    target.scrollbar_rounding = _px(m.scrollbar_rounding, scale)
    target.window_border_size = m.window_border_size
    target.popup_border_size = m.outline_size if outlined else 0.0
    target.frame_border_size = m.outline_size if outlined else 0.0
    target.child_border_size = m.child_border_size_outlined if outlined else m.child_border_size
    target.window_padding = px2(m.window_padding)
    target.frame_padding = px2(m.frame_padding)
    target.item_spacing = px2(m.item_spacing)
    target.cell_padding = px2(m.cell_padding)
    target.scrollbar_size = _px(m.scrollbar_size, scale)
    target.scrollbar_padding = _px(m.scrollbar_padding, scale)
    target.grab_min_size = _px(m.grab_min_size, scale)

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
