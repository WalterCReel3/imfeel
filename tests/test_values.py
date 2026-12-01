"""Value controls: arrow keys step a hovered or last-clicked slider or drag; nav stays off."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from imgui_bundle import imgui

from harness import Sim
from imfeel import apply_style
from imfeel import values as V
from imfeel.palette import PPTMSTR
from imfeel.scroll import scroll_area
from imfeel.values import (
    COARSE,
    FINE,
    drag_float,
    drag_int,
    key_step,
    slider_float,
    slider_int,
    vslider_float,
    vslider_int,
)

NAV = imgui.ConfigFlags_.nav_enable_keyboard.value | imgui.ConfigFlags_.nav_enable_gamepad.value
SHIFT, CTRL = imgui.Key.left_shift, imgui.Key.left_ctrl
_MOD_OF = {SHIFT: imgui.Key.mod_shift, CTRL: imgui.Key.mod_ctrl}
AWAY = (700.0, 500.0)  # the host window's empty background


@pytest.fixture
def ui(sim: Sim) -> Iterator[Sim]:
    imgui.get_style().font_size_base = 16.0
    apply_style(PPTMSTR)
    yield sim


class Panel:
    """Controls one under another in the host window; remembers each one's centre and value."""

    def __init__(self, *names: str, **extra: Any) -> None:
        self.names = names
        self.extra = extra
        self.values: dict[str, Any] = {}
        self.at: dict[str, tuple[float, float]] = {}
        self.changed: dict[str, bool] = {}
        for name in names:
            self.values[name] = _START[name.split(":")[0]]
        self.after: Callable[[], None] | None = None

    def __call__(self) -> None:
        for name in self.names:
            kind = name.split(":")[0]
            imgui.push_id(name)
            changed, self.values[name] = _DRAW[kind](self.values[name], **self.extra)
            self.changed[name] = bool(changed)
            lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
            self.at[name] = ((lo.x + hi.x) / 2.0, (lo.y + hi.y) / 2.0)
            imgui.pop_id()
        if self.after is not None:
            self.after()


_START: dict[str, Any] = {"sf": 0.5, "si": 50, "df": 5.0, "di": 5, "vf": 0.5, "vi": 50}
_DRAW: dict[str, Callable[..., tuple[bool, Any]]] = {
    "sf": lambda v, **kw: slider_float("##v", v, 0.0, 1.0, **kw),
    "si": lambda v, **kw: slider_int("##v", v, 0, 100, **kw),
    "df": lambda v, **kw: drag_float("##v", v, 0.5, 0.0, 10.0, **kw),
    "di": lambda v, **kw: drag_int("##v", v, 1.0, 0, 10, **kw),
    "vf": lambda v, **kw: vslider_float("##v", (30.0, 100.0), v, 0.0, 1.0, **kw),
    "vi": lambda v, **kw: vslider_int("##v", (30.0, 100.0), v, 0, 100, **kw),
}


def hover(ui: Sim, panel: Panel, name: str) -> None:
    ui.frames(2, panel)
    ui.mouse_move(*panel.at[name])
    ui.frames(3, panel)


def press(ui: Sim, panel: Panel, key: imgui.Key, *, mods: tuple[imgui.Key, ...] = ()) -> None:
    held = [
        m for mod in mods for m in (mod, _MOD_OF[mod])
    ]  # the sim needs both, as a backend sends
    for m in held:
        ui.key(m, True)
    ui.frame(panel)
    ui.tap(key, panel, hold=1)
    ui.frames(2, panel)
    for m in held:
        ui.key(m, False)
    ui.frames(2, panel)


# -- the cause, measured --------------------------------------------------------------------------


def test_plain_imgui_slider_ignores_arrows_with_nav_off(ui: Sim) -> None:
    value = [0.5]

    def body() -> None:
        _, value[0] = imgui.slider_float("##s", value[0], 0.0, 1.0)

    ui.frames(2, body)
    ui.mouse_move(100.0, 15.0)
    ui.frames(3, body)
    ui.tap(imgui.Key.right_arrow, body, hold=2)
    ui.tap(imgui.Key.left_arrow, body, hold=2)
    assert value[0] == 0.5
    assert ui.io.config_flags & NAV == 0


# -- each wrapper with the arrow keys -------------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "up", "down", "start", "step"),
    [
        ("sf", imgui.Key.right_arrow, imgui.Key.left_arrow, 0.5, 0.01),
        ("si", imgui.Key.right_arrow, imgui.Key.left_arrow, 50, 1),
        ("df", imgui.Key.right_arrow, imgui.Key.left_arrow, 5.0, 0.5),
        ("di", imgui.Key.right_arrow, imgui.Key.left_arrow, 5, 1),
        ("vf", imgui.Key.up_arrow, imgui.Key.down_arrow, 0.5, 0.01),
        ("vi", imgui.Key.up_arrow, imgui.Key.down_arrow, 50, 1),
    ],
)
def test_each_wrapper_steps_with_its_keys(
    ui: Sim, kind: str, up: imgui.Key, down: imgui.Key, start: float, step: float
) -> None:
    panel = Panel(kind)
    hover(ui, panel, kind)
    press(ui, panel, up)
    assert panel.values[kind] == pytest.approx(start + step)
    press(ui, panel, down)
    press(ui, panel, down)
    assert panel.values[kind] == pytest.approx(start - step)
    assert ui.io.config_flags & NAV == 0


@pytest.mark.parametrize("kind", ["sf", "si", "df", "di"])
def test_horizontal_controls_ignore_up_and_down(ui: Sim, kind: str) -> None:
    panel = Panel(kind)
    hover(ui, panel, kind)
    press(ui, panel, imgui.Key.up_arrow)
    press(ui, panel, imgui.Key.down_arrow)
    assert panel.values[kind] == _START[kind]


@pytest.mark.parametrize("kind", ["vf", "vi"])
def test_vertical_controls_ignore_left_and_right(ui: Sim, kind: str) -> None:
    panel = Panel(kind)
    hover(ui, panel, kind)
    press(ui, panel, imgui.Key.right_arrow)
    press(ui, panel, imgui.Key.left_arrow)
    assert panel.values[kind] == _START[kind]


def test_the_change_is_reported_on_the_frame_it_happens(ui: Sim) -> None:
    panel = Panel("sf")
    hover(ui, panel, "sf")
    ui.key(imgui.Key.right_arrow, True)
    seen = []
    for _ in range(3):
        ui.frame(panel)
        seen.append(panel.changed["sf"])
    assert seen.count(True) == 1
    ui.key(imgui.Key.right_arrow, False)
    ui.frames(2, panel)


def test_a_held_key_repeats(ui: Sim) -> None:
    panel = Panel("si")
    hover(ui, panel, "si")
    ui.tap(imgui.Key.right_arrow, panel, hold=40)
    ui.frames(2, panel)
    assert panel.values["si"] > 52


# -- shift coarse, ctrl fine, clamps, overrides ---------------------------------------------------


def test_shift_is_coarse_and_ctrl_is_fine(ui: Sim) -> None:
    panel = Panel("sf")
    hover(ui, panel, "sf")
    press(ui, panel, imgui.Key.right_arrow, mods=(SHIFT,))
    assert panel.values["sf"] == pytest.approx(0.5 + 0.01 * COARSE)
    panel.values["sf"] = 0.5
    press(ui, panel, imgui.Key.right_arrow, mods=(CTRL,))
    assert panel.values["sf"] == pytest.approx(0.5 + 0.01 * FINE)


def test_the_steps_are_ten_and_a_tenth_and_a_slider_moves_a_hundredth_of_its_range() -> None:
    assert (COARSE, FINE, V.SLIDER_STEPS) == (10.0, 0.1, 100)


def test_an_int_control_never_steps_less_than_one(ui: Sim) -> None:
    panel = Panel("si")
    hover(ui, panel, "si")
    press(ui, panel, imgui.Key.right_arrow, mods=(CTRL,))
    assert panel.values["si"] == 51
    press(ui, panel, imgui.Key.left_arrow, mods=(SHIFT,))
    assert panel.values["si"] == 41


def test_a_wide_int_slider_steps_a_hundredth_and_the_drag_steps_its_speed(ui: Sim) -> None:
    assert V._span_step(0, 1000, True) == 10.0
    assert V._span_step(0, 10, True) == 1.0
    assert V._stepped_int(5, 1.0, 1.0, 0, 10) == 6
    assert V._stepped_int(5, 0.1, 1.0, 0, 10) == 6
    assert V._stepped_int(5, -0.1, 1.0, 0, 10) == 4
    assert V._stepped_float(0.5, 1.0, 0.25, 0.0, 1.0) == 0.75


def test_the_value_stops_at_the_ends(ui: Sim) -> None:
    panel = Panel("sf", "di")
    panel.values["sf"] = 0.995
    panel.values["di"] = 10
    hover(ui, panel, "sf")
    press(ui, panel, imgui.Key.right_arrow, mods=(SHIFT,))
    assert panel.values["sf"] == 1.0
    hover(ui, panel, "di")
    press(ui, panel, imgui.Key.right_arrow)
    assert panel.values["di"] == 10


def test_an_unbounded_drag_has_no_ends(ui: Sim) -> None:
    value = [0.0]

    def body() -> None:
        _, value[0] = drag_float("##d", value[0], 0.25)

    ui.frames(2, body)
    ui.mouse_move(100.0, 15.0)
    ui.frames(3, body)
    ui.tap(imgui.Key.left_arrow, body, hold=1)
    ui.frames(2, body)
    assert value[0] == pytest.approx(-0.25)


def test_step_overrides_the_default(ui: Sim) -> None:
    panel = Panel("sf", step=0.2)
    hover(ui, panel, "sf")
    press(ui, panel, imgui.Key.right_arrow)
    assert panel.values["sf"] == pytest.approx(0.7)


# -- hover only, or last clicked ------------------------------------------------------------------


def test_nothing_steps_that_is_neither_hovered_nor_clicked(ui: Sim) -> None:
    panel = Panel("sf")
    ui.frames(2, panel)
    ui.mouse_move(*AWAY)
    ui.frames(3, panel)
    press(ui, panel, imgui.Key.right_arrow)
    assert panel.values["sf"] == 0.5


def test_hover_alone_is_enough_and_ends_with_the_pointer(ui: Sim) -> None:
    panel = Panel("sf")
    hover(ui, panel, "sf")
    press(ui, panel, imgui.Key.right_arrow)
    assert panel.values["sf"] == pytest.approx(0.51)
    ui.mouse_move(*AWAY)
    ui.frames(3, panel)
    press(ui, panel, imgui.Key.right_arrow)
    assert panel.values["sf"] == pytest.approx(0.51)


def test_the_last_clicked_control_keeps_the_keys_with_the_pointer_gone(ui: Sim) -> None:
    panel = Panel("sf", "si")
    ui.frames(2, panel)
    ui.click(panel.at["sf"], panel)
    clicked = panel.values["sf"]
    ui.mouse_move(*AWAY)
    ui.frames(3, panel)
    press(ui, panel, imgui.Key.right_arrow)
    assert panel.values["sf"] == pytest.approx(clicked + 0.01)
    assert panel.values["si"] == 50  # the other one was never clicked


def test_a_click_anywhere_else_ends_it(ui: Sim) -> None:
    panel = Panel("sf")
    ui.frames(2, panel)
    ui.click(panel.at["sf"], panel)
    clicked = panel.values["sf"]
    ui.click(AWAY, panel)
    press(ui, panel, imgui.Key.right_arrow)
    assert panel.values["sf"] == clicked


def test_hovering_another_control_gives_it_the_keys(ui: Sim) -> None:
    panel = Panel("sf", "si")
    ui.frames(2, panel)
    ui.click(panel.at["sf"], panel)
    clicked = panel.values["sf"]
    hover(ui, panel, "si")
    press(ui, panel, imgui.Key.right_arrow)
    assert panel.values["si"] == 51
    assert panel.values["sf"] == clicked  # not both
    ui.mouse_move(*AWAY)
    ui.frames(3, panel)
    press(ui, panel, imgui.Key.right_arrow)
    assert panel.values["sf"] == pytest.approx(clicked + 0.01)  # and back to the clicked one
    assert panel.values["si"] == 51


def test_same_labels_are_different_controls_by_id(ui: Sim) -> None:
    panel = Panel("sf:a", "sf:b")  # both labelled "##v", told apart by push_id
    hover(ui, panel, "sf:a")
    press(ui, panel, imgui.Key.right_arrow)
    assert panel.values["sf:a"] == pytest.approx(0.51)
    assert panel.values["sf:b"] == 0.5


# -- a text field keeps its keys ------------------------------------------------------------------


def test_a_text_field_being_typed_in_keeps_the_keys(ui: Sim) -> None:
    text = ["abc"]
    panel = Panel("sf")

    def body() -> None:
        panel()
        imgui.set_next_item_width(200.0)
        _, text[0] = imgui.input_text("##field", text[0])
        lo = imgui.get_item_rect_min()
        panel.at["field"] = (lo.x + 20.0, lo.y + 8.0)

    ui.frames(2, body)
    ui.click(panel.at["field"], body)  # into the field
    ui.frames(2, body)
    assert ui.io.want_text_input
    ui.mouse_move(*panel.at["sf"])  # and the pointer over the slider
    ui.frames(3, body)
    ui.tap(imgui.Key.right_arrow, body, hold=2)
    ui.tap(imgui.Key.left_arrow, body, hold=2)
    ui.frames(2, body)
    assert panel.values["sf"] == 0.5
    assert text[0] == "abc"


def test_clicking_into_a_text_field_ends_last_clicked(ui: Sim) -> None:
    text = ["abc"]
    panel = Panel("sf")

    def body() -> None:
        panel()
        imgui.set_next_item_width(200.0)
        _, text[0] = imgui.input_text("##field", text[0])
        lo = imgui.get_item_rect_min()
        panel.at["field"] = (lo.x + 20.0, lo.y + 8.0)

    ui.frames(2, body)
    ui.click(panel.at["sf"], body)
    clicked = panel.values["sf"]
    ui.click(panel.at["field"], body)
    ui.mouse_move(*AWAY)
    ui.frames(3, body)
    ui.tap(imgui.Key.right_arrow, body, hold=2)
    ui.frames(2, body)
    assert panel.values["sf"] == clicked


def test_a_ctrl_clicked_slider_typing_a_number_keeps_its_keys(ui: Sim) -> None:
    panel = Panel("sf")
    ui.frames(2, panel)
    ui.mouse_move(*panel.at["sf"])
    ui.frames(2, panel)
    ui.key(CTRL, True)
    ui.key(imgui.Key.mod_ctrl, True)
    ui.frame(panel)
    ui.mouse_button(0, True)
    ui.frame(panel)
    ui.mouse_button(0, False)
    ui.frames(3, panel)
    ui.key(CTRL, False)
    ui.key(imgui.Key.mod_ctrl, False)
    ui.frames(2, panel)
    assert ui.io.want_text_input  # it is a text field now
    before = panel.values["sf"]
    ui.tap(imgui.Key.right_arrow, panel, hold=2)
    ui.frames(2, panel)
    assert panel.values["sf"] == before


# -- disabled, dragged ----------------------------------------------------------------------------


def test_a_disabled_control_does_not_step(ui: Sim) -> None:
    value = [0.5]

    def body() -> None:
        imgui.begin_disabled(True)
        _, value[0] = slider_float("##s", value[0], 0.0, 1.0)
        imgui.end_disabled()

    ui.frames(2, body)
    ui.mouse_move(100.0, 15.0)
    ui.frames(3, body)
    ui.tap(imgui.Key.right_arrow, body, hold=2)
    assert value[0] == 0.5


# -- navigation stays off, and a scroll area keeps its keys ---------------------------------------


def test_navigation_is_never_turned_on(ui: Sim) -> None:
    panel = Panel("sf", "si", "df", "di")
    assert ui.io.config_flags & NAV == 0
    ui.frames(2, panel)
    ui.click(panel.at["sf"], panel)
    for key in (imgui.Key.right_arrow, imgui.Key.left_arrow, imgui.Key.tab, imgui.Key.space):
        press(ui, panel, key)
        assert ui.io.config_flags & NAV == 0
    assert not ui.io.nav_active


def test_a_vertical_slider_in_a_scroll_area_takes_up_and_down_and_the_area_does_not_scroll(
    ui: Sim,
) -> None:
    seen: dict[str, Any] = {"v": 0.5, "y": 0.0}

    def body() -> None:
        with scroll_area("A", (300.0, 150.0)) as area:
            _, seen["v"] = vslider_float("##v", (30.0, 60.0), seen["v"], 0.0, 1.0)
            lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
            seen["at"] = ((lo.x + hi.x) / 2.0, (lo.y + hi.y) / 2.0)
            for i in range(60):
                imgui.text(f"row {i}")
        seen["y"] = area.scroll_y

    ui.frames(2, body)
    ui.mouse_move(*seen["at"])
    ui.frames(3, body)
    ui.tap(imgui.Key.down_arrow, body, hold=1)
    ui.frames(2, body)
    assert seen["v"] == pytest.approx(0.49)
    assert seen["y"] == 0.0  # the slider owned Down for the frame
    # Off the slider, over the area's text, the area scrolls as before.
    ui.mouse_move(200.0, 120.0)
    ui.frames(3, body)
    ui.tap(imgui.Key.down_arrow, body, hold=1)
    ui.frames(2, body)
    assert seen["y"] > 0.0
    assert seen["v"] == pytest.approx(0.49)


def test_a_horizontal_slider_in_a_scroll_area_leaves_up_and_down_to_it(ui: Sim) -> None:
    seen: dict[str, Any] = {"v": 0.5, "y": 0.0}

    def body() -> None:
        with scroll_area("A", (300.0, 150.0)) as area:
            _, seen["v"] = slider_float("##s", seen["v"], 0.0, 1.0)
            lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
            seen["at"] = ((lo.x + hi.x) / 2.0, (lo.y + hi.y) / 2.0)
            for i in range(60):
                imgui.text(f"row {i}")
        seen["y"] = area.scroll_y

    ui.frames(2, body)
    ui.mouse_move(*seen["at"])
    ui.frames(3, body)
    ui.tap(imgui.Key.right_arrow, body, hold=1)
    ui.tap(imgui.Key.down_arrow, body, hold=1)
    ui.frames(2, body)
    assert seen["v"] == pytest.approx(0.51)
    assert seen["y"] > 0.0


# -- the wheel is a flag, off ---------------------------------------------------------------------


def test_the_wheel_does_not_step_unless_asked(ui: Sim) -> None:
    panel = Panel("sf")
    hover(ui, panel, "sf")
    ui.wheel(dy=1.0)
    ui.frames(3, panel)
    assert panel.values["sf"] == 0.5


def test_the_wheel_steps_a_hovered_control_when_asked(ui: Sim) -> None:
    panel = Panel("sf", wheel=True)
    hover(ui, panel, "sf")
    ui.wheel(dy=1.0)
    ui.frames(3, panel)
    assert panel.values["sf"] == pytest.approx(0.51)
    ui.mouse_move(*AWAY)
    ui.frames(3, panel)
    ui.wheel(dy=1.0)
    ui.frames(3, panel)
    assert panel.values["sf"] == pytest.approx(0.51)


# -- key_step, the reusable part ------------------------------------------------------------------


def test_key_step_is_signed_and_scaled_and_zero_with_no_keys(ui: Sim) -> None:
    got: list[float] = []

    def body() -> None:
        imgui.button("a thing", imgui.ImVec2(200.0, 30.0))
        got.append(key_step("y"))

    ui.frames(2, body)
    ui.mouse_move(50.0, 20.0)
    ui.frames(3, body)
    assert got[-1] == 0.0
    ui.key(imgui.Key.up_arrow, True)
    ui.frame(body)
    ui.frame(body)
    assert 1.0 in got
    ui.key(imgui.Key.up_arrow, False)
    ui.frames(2, body)
    got.clear()
    ui.key(imgui.Key.down_arrow, True)
    ui.frames(2, body)
    assert -1.0 in got
    ui.key(imgui.Key.down_arrow, False)
    ui.frames(2, body)


# -- checkbox and combo, measured with navigation off ---------------------------------------------


def test_a_hovered_checkbox_ignores_space_and_arrows_with_nav_off(ui: Sim) -> None:
    value = [False]

    def body() -> None:
        _, value[0] = imgui.checkbox("on", value[0])

    ui.frames(2, body)
    ui.mouse_move(15.0, 15.0)
    ui.frames(3, body)
    for key in (imgui.Key.space, imgui.Key.enter, imgui.Key.right_arrow):
        ui.tap(key, body, hold=2)
    assert value[0] is False  # no axis to step, and Space never activates: the policy stands


def test_a_closed_combo_ignores_arrows_with_nav_off(ui: Sim) -> None:
    index = [1]
    items = ["a", "b", "c"]

    def body() -> None:
        _, index[0] = imgui.combo("##c", index[0], items)

    ui.frames(2, body)
    ui.mouse_move(100.0, 15.0)
    ui.frames(3, body)
    for key in (imgui.Key.down_arrow, imgui.Key.up_arrow, imgui.Key.right_arrow):
        ui.tap(key, body, hold=2)
    assert index[0] == 1


def test_the_public_names() -> None:
    assert sorted(n for n in V.__all__ if n.islower()) == [
        "combo",
        "drag_float",
        "drag_int",
        "key_step",
        "slider_float",
        "slider_int",
        "vslider_float",
        "vslider_int",
    ]
