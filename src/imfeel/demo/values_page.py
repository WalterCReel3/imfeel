"""
The value-control page and the combo page.

`values.py`'s wrappers answer the arrow keys without keyboard navigation (Dear ImGui steps a
slider by arrow key only through navigation, which imfeel keeps off): each is drawn live here
with its keys named. The combo page puts every combo state of every theme in front of the
operator, as specimens drawn from the palette's own colours (hover and held cannot be forced
in Dear ImGui), each with the contrast numbers `theme.combo_contrasts` measures, and a
`list_view` selected row beside them, because a selected row and a selected combo item are
meant to read as the same thing.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from imgui_bundle import imgui

from .. import listview, theme, values, widgets
from ..fonts import em
from ..palette import (
    THEMES,
    Palette,
    composite,
    header_colours,
    to_u32,
)
from .state import Demo, hex_label

ITEMS = ("first item", "second item", "third item", "fourth item")


@dataclass
class ValuesState:
    f: float = 0.5
    i: int = 40
    df: float = 1.0
    di: int = 7
    vf: float = 0.25
    vi: int = 60
    combo: int = 1
    wheel: bool = False
    changes: dict[str, int] = field(default_factory=dict)


def values_page(d: Demo) -> None:
    s = d.store(ValuesState)
    d.heading("value controls answer the arrow keys")
    d.convention(
        "Dear ImGui steps a slider by arrow key only through keyboard navigation, which imfeel "
        "keeps off (a focused button must not be pressed by Space). values.slider_float, "
        "slider_int, drag_float, drag_int, vslider_float, vslider_int and combo wrap imgui's own "
        "and add: Left/Right (Up/Down for a vertical slider or a combo) step the value while the "
        "control is hovered or was the last one clicked; Shift is a coarse step (COARSE), Ctrl a "
        "fine one (FINE). Routed with imgui.internal.shortcut owned by the item, so a text field "
        "being typed in keeps its keys and the control wins a tie with the scroll_area around it."
    )
    d.constants("values", ("COARSE", "FINE", "SLIDER_STEPS"))
    d.line(
        "a slider steps (max - min) / SLIDER_STEPS, an integer one at least 1; a drag steps its "
        "v_speed (one pixel of dragging); step= overrides. Shift x COARSE, Ctrl x FINE. A held "
        "key repeats. Nothing steps while a text field wants the keys, while the control is "
        "being dragged or while it is disabled."
    )
    d.shows("values", "COARSE", "FINE", "SLIDER_STEPS")
    _, s.wheel = imgui.checkbox("wheel=True on the controls below", s.wheel)
    d.line(
        "The mouse wheel does not step a control by default (wheel=False): over a slider in a "
        "scrolling pane the wheel is how the pane scrolls. With wheel=True a hovered control "
        "steps by wheel (Shift COARSE, Ctrl FINE) and the pane scrolls too. "
        "(decision dq-a6ee29d8595b: keep as built)"
    )
    wheel = s.wheel
    imgui.set_next_item_width(em(14.0))
    _, s.f = values.slider_float("slider_float", s.f, 0.0, 1.0, "%.3f", wheel=wheel)
    imgui.set_next_item_width(em(14.0))
    _, s.i = values.slider_int("slider_int", s.i, 0, 100, wheel=wheel)
    imgui.set_next_item_width(em(14.0))
    _, s.df = values.drag_float("drag_float", s.df, 0.1, 0.0, 10.0, wheel=wheel)
    imgui.set_next_item_width(em(14.0))
    _, s.di = values.drag_int("drag_int", s.di, 1.0, 0, 50, wheel=wheel)
    _, s.vf = values.vslider_float("##vf", (em(2.0), em(6.0)), s.vf, 0.0, 1.0, "%.2f", wheel=wheel)
    imgui.same_line()
    _, s.vi = values.vslider_int("##vi", (em(2.0), em(6.0)), s.vi, 0, 100, wheel=wheel)
    imgui.same_line()
    imgui.text("vslider_float and vslider_int: Up raises, Down lowers")
    d.line(
        f"slider_float {s.f:.3f}   slider_int {s.i}   drag_float {s.df:.2f}   drag_int {s.di}   "
        f"vslider_float {s.vf:.2f}   vslider_int {s.vi}   "
        "(each returns (changed, value) as imgui's does)"
    )
    d.shows(
        "values",
        "slider_float",
        "slider_int",
        "drag_float",
        "drag_int",
        "vslider_float",
        "vslider_int",
    )
    d.heading("combo, and the helper under them all")
    d.convention(
        "values.combo(label, current, items) is begin_combo plus a selectable per item, with "
        "Up = previous item and Down = next item (Shift = ten), never wrapping, while hovered "
        "or last clicked and the popup is closed; its popup is outlined and the selected item "
        "has the same 3 px focus bar as a list_view row. `changed` is True only for a different "
        "item (imgui.combo also reports a click on the current one)."
    )
    imgui.set_next_item_width(em(14.0))
    changed, s.combo = values.combo("combo", s.combo, ITEMS, wheel=wheel)
    if changed:
        s.changes["combo"] = s.changes.get("combo", 0) + 1
    d.line(
        f"combo is item {s.combo} ({ITEMS[s.combo]!r}); {s.changes.get('combo', 0)} changes so far"
    )
    d.line(
        "values.key_step(axis, wheel=) is the helper they all call, right after the item: the "
        "signed number of steps the keys ask this frame (Right or Up positive; 1, COARSE, FINE; "
        "0.0 for none), for a control of your own. values.Axis is its 'x' or 'y'."
    )
    d.shows("values", "combo", "key_step", "Axis")
    d.line(
        "A checkbox has no axis to step and is not wrapped: a hovered checkbox ignores Space, "
        "Enter and the arrows with navigation off (Space not activating is safe_button's policy)."
    )
    if widgets.small_button("reset the values"):
        for name, value in ValuesState().__dict__.items():
            setattr(s, name, value)


# -- the combo page -------------------------------------------------------------------------------


@dataclass
class ComboState:
    index: int = 1
    palette_name: str = ""


def _swatch_row(
    dl: imgui.ImDrawList,
    x: float,
    y: float,
    width: float,
    height: float,
    fill: tuple[float, float, float, float] | None,
    text: str,
    ink: tuple[float, float, float, float],
    bar: tuple[float, float, float, float] | None = None,
    border: tuple[float, float, float, float] | None = None,
) -> None:
    lo, hi = imgui.ImVec2(x, y), imgui.ImVec2(x + width, y + height)
    if fill is not None:
        dl.add_rect_filled(lo, hi, to_u32(fill))
    if border is not None:
        dl.add_rect(lo, hi, to_u32(border))
    if bar is not None:
        dl.add_rect_filled(lo, imgui.ImVec2(x + em(0.1875), y + height), to_u32(bar))
    pad = em(0.6)
    dl.add_text(
        imgui.ImVec2(x + pad, y + (height - imgui.get_text_line_height()) / 2), to_u32(ink), text
    )


def combo_specimen(d: Demo, p: Palette) -> None:
    """One theme's combo, state by state, drawn from the colours `apply_style` gives each slot."""
    colours = {slot.name: colour for slot, colour in theme.style_colours(p)}
    head = header_colours(p)
    row = em(1.75)
    width = em(11.0)
    gap = em(0.5)
    dl = imgui.get_window_draw_list()
    origin = imgui.get_cursor_screen_pos()
    height = row * 5 + gap * 5
    imgui.dummy(imgui.ImVec2(width * 3 + gap * 4, height))
    x0, y0 = origin.x, origin.y
    for col, (label, name) in enumerate(
        (
            ("closed, rest", "frame_bg"),
            ("closed, hovered", "frame_bg_hovered"),
            ("closed, held", "frame_bg_active"),
        )
    ):
        x = x0 + col * (width + gap)
        fill = composite(colours[name], p.bg)
        _swatch_row(dl, x, y0, width, row, fill, f"{ITEMS[1]}", p.text)
        arrow = composite(colours["button"], fill)
        _swatch_row(dl, x + width - row, y0, row, row, arrow, "", p.text)
        # The live combo's arrow, not a letter: imgui's own RenderArrow, down, at the frame's
        # vertical padding from the button's corner (BeginCombo draws it the same way).
        pad = imgui.get_style().frame_padding.y
        imgui.internal.render_arrow(
            dl,
            imgui.ImVec2(x + width - row + pad, y0 + pad),
            to_u32(p.text),
            imgui.Dir.down,
            1.0,
        )
        dl.add_text(imgui.ImVec2(x, y0 + row + 2), to_u32(p.text_dim), label)
    popup = colours["popup_bg"]
    y = y0 + row + gap + em(1.0)
    states = (
        ("popup item", None, None),
        ("hovered item", composite(head.hovered, popup), None),
        ("selected item", head.selected, p.focus),
        ("selected, hovered", composite(head.hovered, popup), p.focus),
    )
    px = x0
    dl.add_rect_filled(
        imgui.ImVec2(px, y),
        imgui.ImVec2(px + width, y + row * len(states)),
        to_u32(popup),
    )
    dl.add_rect(
        imgui.ImVec2(px, y),
        imgui.ImVec2(px + width, y + row * len(states)),
        to_u32(colours["border"]),
    )
    for n, (label, item_fill, bar) in enumerate(states):
        _swatch_row(dl, px, y + n * row, width, row, item_fill, label, p.text, bar=bar)
    # beside it, the same colours on a pane: a selected list_view row, and a held one
    rx = x0 + width + gap
    pane = p.panel
    dl.add_rect_filled(imgui.ImVec2(rx, y), imgui.ImVec2(rx + width, y + row * 3), to_u32(pane))
    _swatch_row(dl, rx, y, width, row, None, "list_view row", p.text)
    _swatch_row(dl, rx, y + row, width, row, head.selected, "selected row", p.text, bar=p.focus)
    _swatch_row(dl, rx, y + 2 * row, width, row, composite(head.active, pane), "held row", p.text)
    dl.add_text(imgui.ImVec2(rx, y + 3 * row + 2), to_u32(p.text_dim), "list_view, same fills")


def combo_page(d: Demo) -> None:
    s = d.store(ComboState)
    d.heading("combo box colours, every state, every theme")
    d.convention(
        "the operator asked for the combo's selection colours to be reviewed, without naming a "
        "fault. The audit "
        "(scripts/combo_audit.py, theme.combo_contrasts) measures every pair with imfeel's "
        "contrast_ratio, compositing translucent fills on the surface behind as Dear ImGui "
        "does, and found a selected item 1.12:1 against its popup in pptmstr light and 1.01:1 "
        "against the hover in plain. header_colours(palette) now gives the selected fill (the "
        "palette's selection, stepped only where it must: toward the text colour in a dark theme, "
        "toward the accent in a light one), the hover "
        "and the held fill; values.combo adds the focus bar and an outlined popup. A selected "
        "combo item and a selected list_view row use the same header fill and the same bar."
    )
    d.line("The live combo, in the palette in force:")
    imgui.set_next_item_width(em(14.0))
    changed, s.index = values.combo("combo##live", s.index, ITEMS)
    d.line(
        f"selected item {s.index}; open it and hover another item to see hover against selected; "
        f"the selected one keeps its bar under the pointer; list_view's row bar is "
        f"{listview.ROW_EDGE_BAR_EMS:g} em"
    )
    d.shows("palette", "header_colours", "HeaderColours", "header_surfaces", "composite")
    d.line(
        "palette.header_colours(p) -> HeaderColours(selected, hovered, active); header_surfaces(p) "
        "are what a row stands on (popup fill, pane fill); composite(over, ground) is what a "
        "translucent fill shows as."
    )
    d.constants(
        "palette",
        (
            "FRAME_FLOOR",
            "SELECTED_FLOOR",
            "HOVERED_FLOOR",
            "APART_FLOOR",
            "TEXT_FLOOR",
            "BAR_FLOOR",
            "BAR_ON_FILL_FLOOR",
        ),
    )
    d.line(
        "The floors are calibrated so pptmstr's dark theme passes (no worse than pptmstr), not "
        "as a comfort guarantee; the operator judges the specimens below."
    )
    d.shows(
        "palette",
        "FRAME_FLOOR",
        "SELECTED_FLOOR",
        "HOVERED_FLOOR",
        "APART_FLOOR",
        "TEXT_FLOOR",
        "BAR_FLOOR",
        "BAR_ON_FILL_FLOOR",
    )
    for name, p in THEMES.items():
        imgui.separator()
        d.line(f"theme {name}  ({p.display_name})")
        imgui.push_style_color(imgui.Col_.child_bg, imgui.ImVec4(*p.bg))
        imgui.begin_child(
            f"##combo-{name}",
            imgui.ImVec2(0.0, em(1.75) * 7 + em(2.5)),
            imgui.ChildFlags_.borders,
        )
        combo_specimen(d, p)
        imgui.end_child()
        imgui.pop_style_color()
        h = header_colours(p)
        d.line(
            f"header selected {hex_label(h.selected)}, hovered {hex_label(h.hovered)}, "
            f"held {hex_label(h.active)}; popup fill {hex_label(p.panel_alt)}, "
            f"pane {hex_label(p.panel)}"
        )
        rows = theme.combo_contrasts(p)
        d.text("ratio  floor  result  pair")
        for c in rows:
            floor = "-" if c.floor is None else f"{c.floor:g}"
            mark = "ok  " if c.ok else "FAIL"
            # The pair's name last and wrapped: the longest are a sentence ("not floored: its
            # hue differs"), and a fixed-width column cut them off.
            d.line(f"{c.ratio:5.2f}  {floor:>5}  {mark}  {c.name}")
    d.shows("theme", "combo_contrasts", "Contrast")
    d.line(
        "theme.combo_contrasts(palette) -> tuple of Contrast(name, ratio, floor); a floor of "
        "'-' is reported only (the pair is told apart by hue, as pptmstr's own are)."
    )
