"""The first components: return values, sizes, colours, disabled handling, safe_button's rule."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from imgui_bundle import imgui

from harness import Sim
from imfeel import (
    apply_style,
    button_colours,
    link_inks,
    to_u32,
    use_palette,
    well_colours,
)
from imfeel import widgets as w
from imfeel.fonts import em
from imfeel.palette import PPTMSTR, PPTMSTR_LIGHT
from imfeel.shortcuts import escape_closes

NAV = imgui.ConfigFlags_.nav_enable_keyboard.value
CLICK = (20.0, 20.0)  # inside the first item of the host window (window padding 8 at 16 px)


@pytest.fixture
def ui(sim: Sim) -> Iterator[Sim]:
    """A sim at a 16 px font under pptmstr's style, as the demo and pptmstr run."""
    imgui.get_style().font_size_base = 16.0
    apply_style(PPTMSTR)
    yield sim


def vec(v: imgui.ImVec4) -> tuple[float, float, float, float]:
    """A copy: `Style.color_` returns a view that follows later pushes and pops."""
    return (v.x, v.y, v.z, v.w)


def colours_drawn(body: Callable[[], Any]) -> set[int]:
    """The vertex colours `body` added to the current window's draw list."""
    draw = imgui.get_window_draw_list()
    before = len(draw.vtx_buffer)
    body()
    return {draw.vtx_buffer[i].col for i in range(before, len(draw.vtx_buffer))}


def rect(body: Callable[[], Any]) -> tuple[imgui.ImVec2, imgui.ImVec2]:
    body()
    return imgui.get_item_rect_min(), imgui.get_item_rect_size()


# -- button -------------------------------------------------------------------------------------


def test_button_is_true_on_the_frame_it_is_clicked(ui: Sim) -> None:
    seen: list[bool] = []

    def body() -> bool:
        pressed = w.button("Go")
        seen.append(pressed)
        return pressed

    ui.frame(body)
    seen.clear()
    assert ui.click(CLICK, body)
    assert seen == [False, False, True]  # hover, press, release


def test_button_elsewhere_is_false(ui: Sim) -> None:
    ui.frame(lambda: w.button("Go"))
    assert not ui.click((500.0, 400.0), lambda: w.button("Go"))


def test_button_is_28_px_tall_and_takes_a_width_in_ems(ui: Sim) -> None:
    sizes: list[tuple[float, float]] = []

    def body() -> None:
        for width in (None, w.BUTTON_WIDTH_PRIMARY_EMS, w.BUTTON_WIDTH_SECONDARY_EMS):
            _, size = rect(lambda width=width: w.button("Go", width=width))  # type: ignore[misc]
            sizes.append((size.x, size.y))

    ui.frame(body)
    assert sizes == [(36.0, 28.0), (110.0, 28.0), (90.0, 28.0)]
    assert w.BUTTON_WIDTH_PRIMARY_EMS * 16 == 110.0 and w.BUTTON_WIDTH_SECONDARY_EMS * 16 == 90.0


def test_button_width_follows_the_font(ui: Sim) -> None:
    imgui.get_style().font_size_base = 20.0
    sizes: list[float] = []

    def body() -> None:
        sizes.append(rect(lambda: w.button("Go", width=w.BUTTON_WIDTH_PRIMARY_EMS))[1].x)

    ui.frame(body)
    assert sizes == [em(6.875, 20.0)] == [138.0]


def test_button_is_filled_from_the_palette_given_or_in_force(ui: Sim) -> None:
    def fill(palette: Any = None) -> int:
        return to_u32(button_colours(palette or PPTMSTR).rest)

    def drawn(**kw: Any) -> set[int]:
        return colours_drawn(lambda: w.button("Go", **kw))

    got: dict[str, set[int]] = {}

    def body() -> None:
        got["default"] = drawn()
        got["light"] = drawn(palette=PPTMSTR_LIGHT)
        with use_palette(PPTMSTR_LIGHT):
            got["context"] = drawn()
            got["explicit wins"] = drawn(palette=PPTMSTR)

    ui.frame(body)
    assert fill() in got["default"] and fill(PPTMSTR_LIGHT) not in got["default"]
    assert fill(PPTMSTR_LIGHT) in got["light"]
    assert fill(PPTMSTR_LIGHT) in got["context"]
    assert fill(PPTMSTR) in got["explicit wins"]


def test_a_button_label_is_in_the_palettes_text_ink(ui: Sim) -> None:
    """An explicit light palette on a dark style must not draw dark-theme text on a light fill."""
    got: dict[str, set[int]] = {}

    def body() -> None:
        got["button"] = colours_drawn(lambda: w.button("Go", palette=PPTMSTR_LIGHT))
        got["small"] = colours_drawn(lambda: w.small_button("Go", palette=PPTMSTR_LIGHT))

    ui.frame(body)
    ink = to_u32(PPTMSTR_LIGHT.text)
    assert ink in got["button"] and ink in got["small"]
    assert to_u32(PPTMSTR.text) not in got["button"]


def test_a_widget_pops_everything_it_pushed(ui: Sim) -> None:
    before = vec(imgui.get_style().color_(imgui.Col_.button))
    sizes: list[Any] = []

    def body() -> None:
        w.button("a")
        w.small_button("b")
        w.safe_button("c")
        w.link("d")
        w.section("e")
        sizes.append(
            (imgui.get_style().frame_padding.y, imgui.get_style().color_(imgui.Col_.button))
        )

    ui.frame(body)  # an unbalanced push is an assertion at the end of the frame
    assert sizes[0][0] == 6.0
    assert sizes[0][1] == before


def test_a_disabled_button_does_not_answer(ui: Sim) -> None:
    def body() -> bool:
        imgui.begin_disabled()
        try:
            return w.button("Go")
        finally:
            imgui.end_disabled()

    ui.frame(body)
    assert not ui.click(CLICK, body)


# -- safe_button --------------------------------------------------------------------------------


def focus_then(ui: Sim, body: Callable[[], bool]) -> None:
    """Keyboard navigation on, and the button the focused item (Tab onto it)."""
    ui.io.config_flags |= NAV
    ui.frames(2, body)
    ui.tap(imgui.Key.tab, body)
    ui.frames(2, body)


@pytest.mark.parametrize("key", [imgui.Key.space, imgui.Key.enter])
def test_a_plain_button_is_activated_by_the_keyboard_the_control(ui: Sim, key: imgui.Key) -> None:
    """The control for the next test: with nav on and the button focused, a key presses it."""
    focused: list[bool] = []

    def body() -> bool:
        pressed = bool(imgui.button("Go"))
        focused.append(imgui.is_item_focused())
        return pressed

    focus_then(ui, body)
    assert focused[-1]
    assert any(ui.tap(key, body, hold=2))


@pytest.mark.parametrize("key", [imgui.Key.space, imgui.Key.enter])
def test_safe_button_ignores_space_and_enter_even_when_focused(ui: Sim, key: imgui.Key) -> None:
    focused: list[bool] = []

    def body() -> bool:
        pressed = w.safe_button("Go")
        focused.append(imgui.is_item_focused())
        return pressed

    focus_then(ui, body)
    assert focused[-1]  # focused, so nav would have pressed a plain button
    assert not any(ui.tap(key, body, hold=3))
    assert not any(ui.frames(3, body))


def test_safe_button_fires_on_mouse_release_only(ui: Sim) -> None:
    seen: list[bool] = []

    def body() -> bool:
        pressed = w.safe_button("Go")
        seen.append(pressed)
        return pressed

    ui.frame(body)
    seen.clear()
    assert ui.click(CLICK, body)
    assert seen == [False, False, True]  # nothing on the press frame; true on the release


def test_safe_button_is_not_fired_by_a_release_elsewhere(ui: Sim) -> None:
    def body() -> bool:
        return w.safe_button("Go")

    ui.frame(body)
    ui.mouse_move(*CLICK)
    ui.frame(body)
    ui.mouse_button(0, True)
    ui.frame(body)
    ui.mouse_move(500.0, 400.0)  # drag off, then let go
    ui.frame(body)
    ui.mouse_button(0, False)
    assert not ui.frame(body)


def test_safe_button_looks_like_a_button(ui: Sim) -> None:
    sizes: list[Any] = []

    def body() -> None:
        sizes.append(rect(lambda: w.safe_button("Go"))[1])
        sizes.append(rect(lambda: w.button("Go"))[1])

    ui.frame(body)
    assert (sizes[0].x, sizes[0].y) == (sizes[1].x, sizes[1].y) == (36.0, 28.0)


def test_a_disabled_safe_button_does_not_answer(ui: Sim) -> None:
    def body() -> bool:
        imgui.begin_disabled()
        try:
            return w.safe_button("Go")
        finally:
            imgui.end_disabled()

    ui.frame(body)
    assert not ui.click(CLICK, body)


# -- small_button -------------------------------------------------------------------------------


def test_small_button_is_22_px_tall_and_returns_on_click(ui: Sim) -> None:
    sizes: list[Any] = []

    def body() -> bool:
        pressed = w.small_button("x")
        sizes.append(imgui.get_item_rect_size())
        return pressed

    ui.frame(body)
    assert (sizes[0].x, sizes[0].y) == (21.0, 22.0)  # 14 px text + 2 x 4 pad
    assert ui.click(CLICK, body)


def test_small_button_width_is_what_it_draws(ui: Sim) -> None:
    out: list[float] = []

    def body() -> None:
        out.append(w.small_button_width("N earlier lines"))
        w.small_button("N earlier lines")
        out.append(imgui.get_item_rect_size().x)

    ui.frame(body)
    assert out[0] == pytest.approx(out[1])
    assert w.SMALL_BUTTON_TEXT_EMS * 16 == 14.0
    assert w.SMALL_BUTTON_PADDING_EMS == (0.5, 0.25) and w.SMALL_BUTTON_ROUNDING_EMS == 0.3125


def test_small_button_leaves_the_style_as_it_found_it(ui: Sim) -> None:
    sizes: list[float] = []

    def body() -> None:
        w.small_button("x")
        sizes.append(imgui.get_font_size())
        sizes.append(imgui.get_style().frame_padding.x)
        sizes.append(imgui.get_style().frame_rounding)

    ui.frame(body)
    assert sizes == [16.0, 9.0, 5.0]


def test_small_button_meets_the_baseline_of_the_text_it_shares_a_line_with(ui: Sim) -> None:
    """`small_button_line` sets the text down so a 14 px label and 16 px text share a baseline."""
    base: dict[str, float] = {}

    def body() -> None:
        ascent = imgui.get_font_baked().ascent
        w.small_button_line()
        imgui.text("Hello")
        base["text"] = imgui.get_item_rect_min().y + ascent
        imgui.same_line()
        w.small_button("x")
        top = imgui.get_item_rect_min().y
        imgui.push_font(None, 14.0)
        label_ascent = imgui.get_font_baked().ascent
        imgui.pop_font()
        base["label"] = top + 4.0 + label_ascent
        imgui.same_line()
        imgui.text("after")
        base["after"] = imgui.get_item_rect_min().y + ascent

    ui.frame(body)
    assert base["label"] == pytest.approx(base["text"], abs=0.5)
    assert base["after"] == pytest.approx(base["text"], abs=0.5)


def test_small_button_line_answers_how_far_the_text_is_set_down(ui: Sim) -> None:
    out: list[float] = []
    ui.frame(lambda: out.append(w.small_button_line()))
    assert 0.0 < out[0] < 4.0  # 4 px of padding less the ascent the smaller face loses (~1 px)


def test_a_disabled_small_button_does_not_answer(ui: Sim) -> None:
    def body() -> bool:
        imgui.begin_disabled()
        try:
            return w.small_button("x")
        finally:
            imgui.end_disabled()

    ui.frame(body)
    assert not ui.click(CLICK, body)


# -- link ---------------------------------------------------------------------------------------


def test_link_returns_true_on_click_and_is_text_sized(ui: Sim) -> None:
    sizes: list[Any] = []

    def body() -> bool:
        pressed = w.link("click me")
        sizes.append(imgui.get_item_rect_size())
        return pressed

    ui.frame(body)
    assert sizes[0].y == 16.0 and sizes[0].x == w.link_width("click me") == 8 * 9.0
    assert ui.click(CLICK, body)


def test_link_id_comes_from_ident_and_the_hash_part_is_not_drawn(ui: Sim) -> None:
    ids: list[int] = []

    def body() -> None:
        w.link("same##a")
        ids.append(imgui.get_item_id())
        w.link("same##b")
        ids.append(imgui.get_item_id())
        w.link("anything", ident="id-from-ident")
        ids.append(imgui.get_item_id())

    ui.frame(body)
    assert len(set(ids)) == 3
    assert w.link_width("(?)##mark") == w.link_width("(?)")  # hidden after ##


def test_link_ink_by_state_and_underline(ui: Sim) -> None:
    inks = link_inks(PPTMSTR)
    got: list[set[int]] = []

    def body() -> None:
        got.append(colours_drawn(lambda: w.link("click me")))

    ui.frame(body)
    assert to_u32(inks.rest) in got[-1]  # at rest
    ui.mouse_move(*CLICK)
    ui.frames(2, body)
    assert to_u32(inks.hovered) in got[-1] and to_u32(inks.rest) not in got[-1]
    ui.mouse_button(0, True)
    ui.frames(2, body)
    assert to_u32(inks.pressed) in got[-1]


def test_link_takes_inks_of_its_own_and_a_palette(ui: Sim) -> None:
    custom = link_inks(PPTMSTR, ink=(1.0, 0.0, 0.0, 1.0))
    got: dict[str, set[int]] = {}

    def body() -> None:
        got["inks"] = colours_drawn(lambda: w.link("a", inks=custom))
        got["light"] = colours_drawn(lambda: w.link("b", palette=PPTMSTR_LIGHT))

    ui.frame(body)
    assert to_u32(custom.rest) in got["inks"]
    assert to_u32(link_inks(PPTMSTR_LIGHT).rest) in got["light"]


def test_a_disabled_link_answers_false_is_in_its_own_ink_and_has_no_underline(ui: Sim) -> None:
    inks = link_inks(PPTMSTR)
    drawn: dict[str, set[int]] = {}
    counts: dict[str, int] = {}

    def body() -> bool:
        draw = imgui.get_window_draw_list()
        n = len(draw.vtx_buffer)
        out = w.link("click me")
        counts["vertices"] = len(draw.vtx_buffer) - n
        drawn["live"] = {draw.vtx_buffer[i].col for i in range(n, len(draw.vtx_buffer))}
        return out

    def disabled() -> bool:
        imgui.begin_disabled()
        try:
            return body()
        finally:
            imgui.end_disabled()

    ui.frame(body)
    live_vertices = counts["vertices"]
    ui.frame(disabled)
    assert drawn["live"] == {to_u32(inks.disabled)}  # not at the style's alpha: its own ink
    assert counts["vertices"] == live_vertices - 4  # the underline's quad is gone
    assert not ui.click(CLICK, disabled)


# -- section ------------------------------------------------------------------------------------


def test_section_is_spacing_rule_dim_label_spacing(ui: Sim) -> None:
    ys: list[float] = []
    colours: list[set[int]] = []

    def body() -> None:
        ys.append(imgui.get_cursor_pos_y())
        colours.append(colours_drawn(lambda: w.section("Details")))
        ys.append(imgui.get_cursor_pos_y())

    ui.frame(body)
    s = imgui.get_style()
    # spacing + (rule: 1 px + spacing) + a 16 px line + spacing, with item spacing 6
    assert ys[1] - ys[0] == pytest.approx(
        s.item_spacing.y + (1.0 + s.item_spacing.y) + (16.0 + s.item_spacing.y) + s.item_spacing.y
    )
    assert to_u32(PPTMSTR.text_dim) in colours[0]


def test_section_label_takes_the_palette(ui: Sim) -> None:
    got: list[set[int]] = []
    ui.frame(lambda: got.append(colours_drawn(lambda: w.section("x", palette=PPTMSTR_LIGHT))))
    assert to_u32(PPTMSTR_LIGHT.text_dim) in got[0]


# -- dialog style and helpers --------------------------------------------------------------------


def test_dialog_style_pushes_and_pops_its_style(ui: Sim) -> None:
    seen: dict[str, Any] = {}

    def body() -> None:
        s = imgui.get_style()
        seen["before"] = (s.item_spacing.y, s.frame_padding.x, vec(s.color_(imgui.Col_.frame_bg)))
        with w.dialog_style():
            seen["spacing"] = (s.item_spacing.x, s.item_spacing.y)
            seen["frame"] = (s.frame_padding.x, s.frame_padding.y)
            seen["inner"] = (s.item_inner_spacing.x, s.item_inner_spacing.y)
            seen["window"] = (s.window_padding.x, s.window_padding.y)
            seen["frame_bg"] = vec(s.color_(imgui.Col_.frame_bg))
            seen["child_bg"] = vec(s.color_(imgui.Col_.child_bg))
        seen["after"] = (s.item_spacing.y, s.frame_padding.x, vec(s.color_(imgui.Col_.frame_bg)))

    ui.frame(body)
    assert seen["spacing"] == (10.0, 8.0)
    assert seen["frame"] == (10.0, 6.0)
    assert seen["inner"] == (8.0, 6.0)
    assert seen["window"] == (16.0, 12.0)
    assert seen["after"] == seen["before"]
    wells = well_colours(PPTMSTR)
    assert seen["frame_bg"][:3] == pytest.approx(wells.rest[:3])
    assert seen["child_bg"][3] == 0.0
    assert seen["before"][2][:3] == pytest.approx(PPTMSTR.dock_well[:3])  # the pane's field fill


def test_dialog_style_pops_when_the_body_raises(ui: Sim) -> None:
    def body() -> None:
        with pytest.raises(RuntimeError):
            with w.dialog_style():
                raise RuntimeError("boom")
        assert imgui.get_style().item_spacing.y == 6.0

    ui.frame(body)


def test_dialog_gaps_are_in_ems(ui: Sim) -> None:
    gaps: dict[str, float] = {}

    def body() -> None:
        imgui.text("a")
        for name, call in (
            ("field", w.dialog_field),
            ("caption", w.dialog_caption),
            ("group", lambda: w.dialog_group(rule=False)),
        ):
            before = imgui.get_cursor_pos_y()
            call()
            gaps[name] = imgui.get_cursor_pos_y() - before

    ui.frame(body)
    spacing = 6.0  # pane item spacing at 16 px
    assert gaps["field"] == pytest.approx(12.0 - spacing)  # 0.75 em in all, spacing included
    assert gaps["caption"] == pytest.approx(3.0 - spacing)  # 0.1875 em: pulled up to the control
    assert gaps["group"] == pytest.approx(12.0 - spacing)
    assert (w.DIALOG_CAPTION_EMS, w.DIALOG_FIELD_EMS, w.DIALOG_GROUP_EMS) == (0.1875, 0.75, 0.75)


def test_dialog_group_with_a_rule_draws_one(ui: Sim) -> None:
    ys: list[float] = []

    def body() -> None:
        ys.append(imgui.get_cursor_pos_y())
        w.dialog_group()
        ys.append(imgui.get_cursor_pos_y())

    ui.frame(body)
    assert ys[1] - ys[0] > 12.0  # the gap, the rule, and the gap under it


def test_dialog_body_room_is_never_below_its_floor() -> None:
    assert w.dialog_body_room(700.0, 40.0, 12.0, 60.0, 120.0) == 588.0
    assert w.dialog_body_room(200.0, 40.0, 12.0, 60.0, 120.0) == 120.0


def test_dialog_widths_in_ems_are_pptmstrs_pixels() -> None:
    assert (w.DIALOG_WIDTH_EMS, w.DIALOG_FIELD_WIDTH_EMS, w.DIALOG_LABEL_COLUMN_EMS) == (
        620.0 / 16,
        240.0 / 16,
        92.0 / 16,
    )
    assert w.HELP_WIDTH_EMS * 16 == 560.0 and w.HELP_FLOOR_EMS * 16 == 120.0
    assert w.DIALOG_WINDOW_PADDING_EMS == (1.0, 0.75)


# -- help_mark ----------------------------------------------------------------------------------


def help_body() -> bool:
    imgui.text("Gate")
    return w.help_mark("gate", "What the gate does", ["First paragraph.", "Second one."])


def test_help_mark_opens_on_a_press_of_the_mark_and_escape_closes_it(ui: Sim) -> None:
    assert not ui.frame(help_body)  # nothing opens by itself
    assert not w.help_showing()

    mark_x = 8.0 + 4 * 9.0 + 8.0 + 4.0  # window pad, "Gate", item spacing, into the mark
    ui.click((mark_x, 16.0), help_body)
    shown = ui.frames(2, help_body)
    assert shown[-1] is True
    assert ui.frame(lambda: w.help_showing()) is True

    ui.tap(imgui.Key.escape, help_body)
    ui.frames(2, help_body)
    assert ui.frame(help_body) is False
    assert ui.frame(lambda: w.help_showing()) is False


def test_one_escape_closes_the_help_and_not_the_dialog_under_it(ui: Sim) -> None:
    """The dialog asks `escape_closes` after its help_mark, as the demo's does."""
    state: dict[str, Any] = {"open": True, "dialog_closed": 0}

    def body() -> None:
        state["help"] = False  # not drawn at all once the dialog is gone
        if state["open"]:
            imgui.open_popup("dialog")
            state["open"] = False
        if imgui.begin_popup_modal("dialog", None, imgui.WindowFlags_.always_auto_resize)[0]:
            imgui.text("Gate")
            if state.pop("open_help", False):
                imgui.open_popup("What the gate does###help:gate")
            state["help"] = w.help_mark("gate", "What the gate does", ["First paragraph."])
            if escape_closes():
                state["dialog_closed"] += 1
            imgui.end_popup()

    ui.frames(3, body)
    state["open_help"] = True
    ui.frames(3, body)
    assert state["help"] is True
    ui.tap(imgui.Key.escape, body)
    ui.frames(3, body)
    assert state["help"] is False  # the help closed ...
    assert state["dialog_closed"] == 0  # ... and the same press left the dialog open
    assert ui.frame(lambda: imgui.is_popup_open("dialog")) is True
    ui.tap(imgui.Key.escape, body)
    ui.frames(3, body)
    stack = imgui.get_current_context().open_popup_stack
    assert stack.size() == 0  # the next press closes it (escape_closes, or Dear ImGui's own)


def test_help_mark_in_a_modal_is_centred_and_a_fixed_width(ui: Sim) -> None:
    pos: dict[str, Any] = {}

    def body() -> bool:
        shown = help_body()
        if shown:
            pass
        return shown

    ui.frame(body)
    mark_x = 8.0 + 4 * 9.0 + 8.0 + 4.0
    ui.click((mark_x, 16.0), body)
    ui.frames(3, body)

    def probe() -> None:
        window = imgui.internal.find_window_by_name("What the gate does###help:gate")
        pos["size"] = (window.size.x, window.pos.x + window.size.x / 2.0)

    ui.frame(probe)
    width, centre = pos["size"]
    assert width == 560.0  # 35 em at 16 px, less only if the work area is narrower
    assert centre == pytest.approx(400.0)  # the middle of an 800-wide work area


def test_help_mark_width_is_the_mark_and_a_gap(ui: Sim) -> None:
    out: list[float] = []
    ui.frame(lambda: out.append(w.help_mark_width()))
    assert out[0] == 3 * 9.0 + 8.0  # "(?)" at 9 px a glyph, plus the item spacing


def test_printable_shows_nul_and_lone_surrogates() -> None:
    assert w.printable("a\x00b") == "a<NUL>b"
    assert w.printable("x\ud800y") == "x<U+D800>y"
    assert w.printable("plain") == "plain"


def test_defaults_name_every_constant() -> None:
    constants = {
        n
        for n in dir(w)
        if n.isupper()
        and not n.startswith("_")
        and n not in {"DEFAULTS", "NUL_SHOWN", "UI_FONT_PX"}
    }
    assert set(w.DEFAULTS) == constants
    for name, value in w.DEFAULTS.items():
        assert getattr(w, name) == value
