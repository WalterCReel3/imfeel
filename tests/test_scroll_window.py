"""`scroll_window`: a window's keys, drag-edge, follow-tail; nesting; `scroll_area` padding."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from imgui_bundle import imgui

from harness import FRAME_TIME, Sim
from imfeel import SCROLL_WINDOW_FLAGS, apply_style, em, scroll_area, scroll_window
from imfeel.palette import PPTMSTR
from imfeel.scroll import ScrollArea, edge_scroll
from imfeel.values import vslider_float

NAV = imgui.ConfigFlags_.nav_enable_keyboard.value | imgui.ConfigFlags_.nav_enable_gamepad.value
# The window under test: (8, 8) .. (308, 158), no title bar. A second window sits beside it.
INSIDE = (50.0, 100.0)
BELOW = (50.0, 200.0)
ABOVE = (50.0, 0.0)
OTHER = (500.0, 100.0)  # inside the other window
LINE = 22.0
PAGE = 128.0
_FLAGS = (
    imgui.WindowFlags_.no_title_bar.value
    | imgui.WindowFlags_.no_move.value
    | imgui.WindowFlags_.no_resize.value
    | imgui.WindowFlags_.no_saved_settings.value
    | SCROLL_WINDOW_FLAGS
)


@pytest.fixture
def ui(sim: Sim) -> Iterator[Sim]:
    imgui.get_style().font_size_base = 16.0
    apply_style(PPTMSTR)
    yield sim


class Rig:
    """A plain window ending in `scroll_window()`, and a second window beside it."""

    def __init__(self, rows: int = 100, **kw: Any) -> None:
        self.rows = rows
        self.kw = kw
        self.areas: list[ScrollArea] = []
        self.inside: Callable[[], None] | None = None
        self.before: Callable[[], None] | None = None
        self.start_at: float | None = None
        self.call = True

    def __call__(self) -> None:
        imgui.set_next_window_pos(imgui.ImVec2(8.0, 8.0))
        imgui.set_next_window_size(imgui.ImVec2(300.0, 150.0))
        if imgui.begin("W", None, _FLAGS):
            if self.before is not None:
                self.before()
            for i in range(self.rows):
                imgui.text(f"row {i}")
            if self.inside is not None:
                self.inside()
            if self.start_at is not None:
                imgui.set_scroll_y(self.start_at)
                self.start_at = None
            if self.call:
                self.areas.append(scroll_window(**self.kw))
        imgui.end()
        imgui.set_next_window_pos(imgui.ImVec2(400.0, 8.0))
        imgui.set_next_window_size(imgui.ImVec2(300.0, 150.0))
        imgui.begin("Other", None, _FLAGS)
        imgui.text("other")
        imgui.end()

    @property
    def y(self) -> float:
        return self.areas[-1].scroll_y

    @property
    def last(self) -> ScrollArea:
        return self.areas[-1]


def run(ui: Sim, rig: Callable[[], None], n: int) -> None:
    ui.frames(n, rig, window=False)


def tap(ui: Sim, rig: Callable[[], None], key: imgui.Key, hold: int = 2) -> None:
    ui.key(key, True)
    run(ui, rig, hold)
    ui.key(key, False)
    run(ui, rig, 3)


def settle(ui: Sim, rig: Rig, *, hover: tuple[float, float], click: Any = None) -> None:
    run(ui, rig, 2)
    if click is not None:
        ui.mouse_move(*click)
        run(ui, rig, 1)
        ui.mouse_button(0, True)
        run(ui, rig, 1)
        ui.mouse_button(0, False)
        run(ui, rig, 1)
    ui.mouse_move(*hover)
    run(ui, rig, 3)


def at(ui: Sim, rig: Rig, y: float) -> None:
    rig.start_at = y
    run(ui, rig, 3)
    assert rig.y == pytest.approx(y)


# -- keys: hovered and focused ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("key", "start", "want"),
    [
        (imgui.Key.down_arrow, 500.0, 500.0 + LINE),
        (imgui.Key.up_arrow, 500.0, 500.0 - LINE),
        (imgui.Key.page_down, 500.0, 500.0 + PAGE),
        (imgui.Key.page_up, 500.0, 500.0 - PAGE),
        (imgui.Key.home, 500.0, 0.0),
        (imgui.Key.end, 500.0, math.inf),
        (imgui.Key.up_arrow, 0.0, 0.0),
        (imgui.Key.page_up, 10.0, 0.0),
    ],
)
@pytest.mark.parametrize("how", ["hovered", "focused"])
def test_each_key_scrolls_the_window_when_hovered_or_focused(
    ui: Sim, key: imgui.Key, start: float, want: float, how: str
) -> None:
    rig = Rig()
    if how == "hovered":
        settle(ui, rig, hover=INSIDE)
    else:
        settle(ui, rig, hover=OTHER, click=INSIDE)  # focused, the pointer over the other window
    at(ui, rig, start)
    most = rig.last.scroll_max_y
    tap(ui, rig, key)
    assert rig.y == pytest.approx(most if want == math.inf else want)
    assert rig.last.visible


def test_nothing_scrolls_when_the_window_is_neither_hovered_nor_focused(ui: Sim) -> None:
    rig = Rig()
    settle(ui, rig, hover=OTHER, click=OTHER)  # the other window has the focus and the pointer
    at(ui, rig, 500.0)
    for key in (imgui.Key.down_arrow, imgui.Key.page_down, imgui.Key.end, imgui.Key.home):
        tap(ui, rig, key)
        assert rig.y == 500.0


def test_the_hovered_window_gets_the_keys_not_the_focused_one(ui: Sim) -> None:
    rig = Rig()
    other_y: list[float] = []

    def body() -> None:
        rig()
        imgui.set_next_window_pos(imgui.ImVec2(400.0, 8.0))
        imgui.set_next_window_size(imgui.ImVec2(300.0, 150.0))
        imgui.begin("Other", None, _FLAGS)
        for i in range(100):
            imgui.text(f"o {i}")
        other_y.append(scroll_window().scroll_y)
        imgui.end()

    run(ui, body, 2)
    ui.mouse_move(*INSIDE)  # focus "W" by a click ...
    run(ui, body, 1)
    ui.mouse_button(0, True)
    run(ui, body, 1)
    ui.mouse_button(0, False)
    run(ui, body, 1)
    ui.mouse_move(*OTHER)  # ... and rest the pointer over the other
    run(ui, body, 3)
    tap(ui, body, imgui.Key.page_down)
    assert (rig.y, other_y[-1]) == (0.0, pytest.approx(PAGE))


def test_keys_repeat_while_held(ui: Sim) -> None:
    rig = Rig()
    settle(ui, rig, hover=INSIDE)
    ui.key(imgui.Key.down_arrow, True)
    run(ui, rig, 40)
    ui.key(imgui.Key.down_arrow, False)
    run(ui, rig, 2)
    assert rig.y > 3 * LINE


def test_a_text_field_being_typed_in_keeps_its_keys(ui: Sim) -> None:
    rig = Rig()
    text = [""]

    def field() -> None:
        imgui.set_next_item_width(200.0)
        _, text[0] = imgui.input_text("##field", text[0])

    rig.before = field
    run(ui, rig, 2)
    ui.mouse_move(50.0, 20.0)  # onto the field, at the top of the window
    run(ui, rig, 2)
    ui.mouse_button(0, True)
    run(ui, rig, 1)
    ui.mouse_button(0, False)
    run(ui, rig, 3)
    assert ui.io.want_text_input
    tap(ui, rig, imgui.Key.page_down)
    tap(ui, rig, imgui.Key.end)
    assert rig.y == 0.0


def test_the_keys_can_be_switched_off(ui: Sim) -> None:
    rig = Rig(keys=False)
    settle(ui, rig, hover=INSIDE)
    tap(ui, rig, imgui.Key.page_down)
    assert rig.y == 0.0


def test_keyboard_navigation_is_never_turned_on(ui: Sim) -> None:
    rig = Rig(follow_tail=True)
    assert ui.io.config_flags & NAV == 0
    settle(ui, rig, hover=INSIDE, click=INSIDE)
    for key in (
        imgui.Key.page_down,
        imgui.Key.up_arrow,
        imgui.Key.home,
        imgui.Key.end,
        imgui.Key.tab,
    ):
        tap(ui, rig, key)
        assert ui.io.config_flags & NAV == 0
    ui.mouse_button(0, True)
    ui.mouse_move(*BELOW)
    run(ui, rig, 5)
    assert ui.io.config_flags & NAV == 0
    assert not ui.io.nav_active


def test_a_window_with_nothing_to_scroll_does_nothing_and_is_not_an_error(ui: Sim) -> None:
    rig = Rig(rows=2)
    settle(ui, rig, hover=INSIDE)
    tap(ui, rig, imgui.Key.page_down)
    assert rig.y == 0.0
    assert rig.last.scroll_max_y == 0.0


def test_a_collapsed_window_is_left_alone(ui: Sim) -> None:
    seen: list[ScrollArea] = []

    def body() -> None:
        imgui.set_next_window_collapsed(True)
        imgui.begin("C", None, imgui.WindowFlags_.no_saved_settings.value)
        seen.append(scroll_window())  # a caller that calls it anyway
        imgui.end()

    run(ui, body, 3)
    assert not seen[-1].visible
    assert seen[-1].scrolled_by is None


# -- the scrollbar policy is a window flag -----------------------------------------------------


def test_scroll_window_flags_show_the_vertical_bar_even_when_nothing_scrolls(ui: Sim) -> None:
    seen: list[bool] = []

    def body() -> None:
        imgui.begin("S", None, SCROLL_WINDOW_FLAGS)
        imgui.text("fits")
        seen.append(imgui.internal.get_current_window().scrollbar_y)
        scroll_window()
        imgui.end()

    run(ui, body, 3)
    assert seen[-1] is True


# -- nesting -----------------------------------------------------------------------------------


class Nested:
    """The window, holding a nested area (long or short) at its top."""

    def __init__(self, inner_rows: int) -> None:
        self.inner_rows = inner_rows
        self.window: list[ScrollArea] = []
        self.inner: list[ScrollArea] = []

    def __call__(self) -> None:
        imgui.set_next_window_pos(imgui.ImVec2(8.0, 8.0))
        imgui.set_next_window_size(imgui.ImVec2(300.0, 150.0))
        imgui.begin("W", None, _FLAGS)
        imgui.text("top")
        with scroll_area("inner", (0.0, 60.0), border=True) as inner:
            for i in range(self.inner_rows):
                imgui.text(f"inner {i}")
        for i in range(100):
            imgui.text(f"outer {i}")
        self.window.append(scroll_window())
        self.inner.append(inner)
        imgui.end()


def test_a_long_nested_area_keeps_its_keys_while_the_pointer_is_over_it(ui: Sim) -> None:
    rig = Nested(inner_rows=60)
    run(ui, rig, 3)
    ui.mouse_move(50.0, 40.0)  # over the inner area (at about y 30 .. 90)
    run(ui, rig, 3)
    tap(ui, rig, imgui.Key.page_down)
    assert rig.inner[-1].scroll_y > 20.0
    assert rig.window[-1].scroll_y == 0.0


def test_the_window_takes_the_keys_when_the_pointer_is_beside_the_nested_area(ui: Sim) -> None:
    rig = Nested(inner_rows=60)
    run(ui, rig, 3)
    ui.mouse_move(50.0, 120.0)  # over the window's own text, under the inner area
    run(ui, rig, 3)
    tap(ui, rig, imgui.Key.page_down)
    assert rig.window[-1].scroll_y > 50.0
    assert rig.inner[-1].scroll_y == 0.0


def test_a_short_nested_area_hands_its_keys_to_the_window(ui: Sim) -> None:
    rig = Nested(inner_rows=2)
    run(ui, rig, 3)
    assert rig.inner[-1].scroll_max_y == 0.0
    ui.mouse_move(50.0, 40.0)  # over the inner area, which cannot scroll
    run(ui, rig, 3)
    tap(ui, rig, imgui.Key.page_down)
    assert rig.window[-1].scroll_y > 50.0
    assert rig.inner[-1].scroll_y == 0.0


def test_a_hovered_vertical_slider_in_the_window_keeps_up_and_down(ui: Sim) -> None:
    """The item's own route wins the tie: the slider is submitted before scroll_window runs."""
    seen: dict[str, Any] = {"v": 0.5}
    rig = Rig()

    def slider() -> None:
        _, seen["v"] = vslider_float("##v", (30.0, 60.0), seen["v"], 0.0, 1.0)
        lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
        seen["at"] = ((lo.x + hi.x) / 2.0, (lo.y + hi.y) / 2.0)

    rig.before = slider
    run(ui, rig, 2)
    ui.mouse_move(*seen["at"])
    run(ui, rig, 3)
    tap(ui, rig, imgui.Key.down_arrow, hold=1)
    assert seen["v"] == pytest.approx(0.49)
    assert rig.y == 0.0  # the slider owned Down
    ui.mouse_move(200.0, 120.0)  # off the slider, over the window's text: the window scrolls
    run(ui, rig, 3)
    tap(ui, rig, imgui.Key.down_arrow, hold=1)
    assert rig.y > 0.0
    assert seen["v"] == pytest.approx(0.49)


# -- drag-edge ---------------------------------------------------------------------------------


def drag_to(
    ui: Sim, rig: Rig, start: tuple[float, float], end: tuple[float, float], n: int
) -> None:
    ui.mouse_move(*start)
    run(ui, rig, 2)
    ui.mouse_button(0, True)
    run(ui, rig, 1)
    ui.mouse_move(*end)
    run(ui, rig, n)


def test_a_drag_below_the_window_scrolls_it_each_frame(ui: Sim) -> None:
    rig = Rig()
    settle(ui, rig, hover=OTHER)
    drag_to(ui, rig, INSIDE, BELOW, 12)
    step = edge_scroll(BELOW[1], 8.0, 158.0, FRAME_TIME)
    assert rig.y == pytest.approx(10 * step, abs=2 * step)
    assert rig.last.scrolled_by == "edge"
    before = rig.y
    run(ui, rig, 5)
    assert rig.y > before


def test_a_drag_above_the_window_scrolls_it_up(ui: Sim) -> None:
    rig = Rig()
    settle(ui, rig, hover=OTHER)
    at(ui, rig, 400.0)
    drag_to(ui, rig, INSIDE, ABOVE, 10)
    assert 0.0 <= rig.y < 400.0 - 20.0


def test_the_window_edge_scroll_stops_on_release(ui: Sim) -> None:
    rig = Rig()
    settle(ui, rig, hover=OTHER)
    drag_to(ui, rig, INSIDE, BELOW, 10)
    ui.mouse_button(0, False)
    run(ui, rig, 3)
    stopped = rig.y
    run(ui, rig, 10)
    assert rig.y == stopped


def test_the_window_edge_scroll_can_be_switched_off(ui: Sim) -> None:
    off = Rig(drag_scroll=False)
    settle(ui, off, hover=OTHER)
    drag_to(ui, off, INSIDE, BELOW, 10)
    assert off.y == 0.0


def test_a_press_that_began_outside_the_window_does_not_scroll_it(ui: Sim) -> None:
    rig = Rig()
    settle(ui, rig, hover=OTHER)
    drag_to(ui, rig, OTHER, BELOW, 10)
    assert rig.y == 0.0


# -- follow-tail -------------------------------------------------------------------------------


def growing(ui: Sim, rig: Rig, frames: int, per_frame: int = 4) -> None:
    for _ in range(frames):
        rig.rows += per_frame
        run(ui, rig, 1)


def test_a_following_window_stays_at_the_foot_while_content_arrives(ui: Sim) -> None:
    rig = Rig(rows=30, follow_tail=True)
    run(ui, rig, 3)
    growing(ui, rig, 20)
    run(ui, rig, 2)
    assert rig.last.scroll_max_y > 500.0
    assert rig.y == pytest.approx(rig.last.scroll_max_y, abs=1.0)
    assert rig.last.following


def test_a_window_that_does_not_follow_stays_where_it_is(ui: Sim) -> None:
    rig = Rig(rows=30)
    run(ui, rig, 3)
    growing(ui, rig, 20)
    assert rig.y == 0.0
    assert not rig.last.following


def test_an_upward_wheel_leaves_the_tail_and_end_resumes_it(ui: Sim) -> None:
    rig = Rig(rows=60, follow_tail=True)
    settle(ui, rig, hover=INSIDE)
    growing(ui, rig, 5)
    assert rig.last.following
    ui.wheel(dy=2.0)
    growing(ui, rig, 5)
    left = rig.y
    assert not rig.last.following
    growing(ui, rig, 10)
    assert rig.y == pytest.approx(left, abs=1.0)
    tap(ui, rig, imgui.Key.end)
    growing(ui, rig, 3)
    assert rig.last.following
    assert rig.y == pytest.approx(rig.last.scroll_max_y, abs=1.0)


@pytest.mark.parametrize("key", [imgui.Key.up_arrow, imgui.Key.page_up, imgui.Key.home])
def test_scrolling_up_by_key_leaves_the_tail(ui: Sim, key: imgui.Key) -> None:
    rig = Rig(rows=60, follow_tail=True)
    settle(ui, rig, hover=INSIDE)
    growing(ui, rig, 3)
    tap(ui, rig, key)
    growing(ui, rig, 5)
    assert not rig.last.following
    assert rig.y < rig.last.scroll_max_y - 10.0


# -- it is the same machinery as scroll_area ---------------------------------------------------


def test_a_window_and_an_area_scroll_the_same_distance_for_the_same_key(ui: Sim) -> None:
    from test_scroll_area import Rig as AreaRig
    from test_scroll_area import press
    from test_scroll_area import settle as area_settle

    area = AreaRig()
    area_settle(ui, area, hover=INSIDE)
    want = press(ui, area, imgui.Key.page_down)
    ui.close()
    ui2 = Sim()
    try:
        imgui.get_style().font_size_base = 16.0
        apply_style(PPTMSTR)
        rig = Rig()
        settle(ui2, rig, hover=INSIDE)
        tap(ui2, rig, imgui.Key.page_down)
        assert rig.y == pytest.approx(want)
    finally:
        ui2.close()


# -- scroll_area(padding=...) ------------------------------------------------------------------


def test_padding_gives_a_borderless_child_a_margin_in_ems(ui: Sim) -> None:
    where: dict[str, float] = {}

    def body() -> None:
        for name, pad in (("plain", None), ("padded", (0.5, 0.0))):
            with scroll_area(name, (300.0, 150.0), padding=pad):
                where[name] = float(imgui.get_cursor_screen_pos().x)
            where[name + "_after"] = float(imgui.get_style().window_padding.x)
        # nothing it pushed is left: the next window's padding is the style's again
        assert imgui.get_style().window_padding.x == pytest.approx(8.0)

    ui.frames(2, body)
    # A borderless child has no padding of its own: (0.5, 0) em is 8 px across.
    assert where["padded"] - where["plain"] == pytest.approx(em(0.5))


def test_the_margin_is_either_side_of_the_text(ui: Sim) -> None:
    widths: dict[str, float] = {}

    def body() -> None:
        for name, pad in (("plain", None), ("padded", (1.0, 0.0))):
            with scroll_area(name, (300.0, 150.0), padding=pad):
                widths[name] = float(imgui.get_content_region_avail().x)

    ui.frames(3, body)
    assert widths["plain"] - widths["padded"] == pytest.approx(2 * em(1.0))


def test_padding_is_in_ems_so_it_follows_the_font(ui: Sim) -> None:
    gaps: list[float] = []

    def body() -> None:
        with scroll_area("P", (300.0, 150.0), padding=(1.0, 0.0)):
            gaps.append(float(imgui.get_cursor_pos().x))

    ui.frames(2, body)
    assert gaps[-1] == pytest.approx(em(1.0))  # 16 px at a 16 px font
    imgui.get_style().font_size_base = 20.0
    ui.frames(2, body)
    assert gaps[-1] == pytest.approx(em(1.0))
    assert gaps[-1] == 20.0


def test_a_padded_area_still_scrolls_by_key(ui: Sim) -> None:
    from test_scroll_area import Rig as AreaRig
    from test_scroll_area import press
    from test_scroll_area import settle as area_settle

    rig = AreaRig(padding=(0.5, 0.0))
    area_settle(ui, rig, hover=(50.0, 100.0))
    assert press(ui, rig, imgui.Key.page_down) > 100.0


# -- a popup open above the window: its keys are its own ------------------------------------------


class ComboRig(Rig):
    """
    The `Rig` with a combo in it, and a record of its rect and of whether a popup is open.
    `foot=False` puts the combo ahead of the rows, `foot=True` after them (so the window can be
    scrolled to the foot with the combo still on show: a combo scrolled out of view closes).
    """

    def __init__(self, *, foot: bool = False, **kw: Any) -> None:
        super().__init__(**kw)
        self.rect = (0.0, 0.0, 0.0, 0.0)
        self.popup = False
        self.index = 0
        if foot:
            self.inside = self._combo
        else:
            self.before = self._combo

    def _combo(self) -> None:
        from imfeel import values

        imgui.set_next_item_width(120.0)
        _, self.index = values.combo("pick", self.index, [f"item {i}" for i in range(5)])
        lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
        self.rect = (float(lo.x), float(lo.y), float(hi.x), float(hi.y))
        self.popup = bool(imgui.is_popup_open("", imgui.PopupFlags_.any_popup_id.value))


def open_combo(ui: Sim, rig: ComboRig) -> tuple[float, float, float, float]:
    run(ui, rig, 3)
    if rig.inside is not None:  # a combo at the foot: scroll there first
        rig.start_at = 1.0e6
        run(ui, rig, 4)
    x0, y0, x1, y1 = rig.rect
    ui.mouse_move((x0 + x1) / 2, (y0 + y1) / 2)
    run(ui, rig, 2)
    ui.mouse_button(0, True)
    run(ui, rig, 1)
    ui.mouse_button(0, False)
    run(ui, rig, 3)
    assert rig.popup, "the click should have opened the combo's popup"
    return rig.rect


_DOWN = [imgui.Key.page_down, imgui.Key.end, imgui.Key.down_arrow]
_UP = [imgui.Key.page_up, imgui.Key.home, imgui.Key.up_arrow]


@pytest.mark.parametrize("pointer", ["over_popup", "beside_popup"])
@pytest.mark.parametrize(
    ("foot", "key"),
    [(False, k) for k in _DOWN] + [(True, k) for k in _UP],
    ids=lambda v: v.name if isinstance(v, imgui.Key) else ("foot" if v else "top"),
)
def test_an_open_popup_keeps_the_keys_from_the_window_beneath(
    ui: Sim, foot: bool, key: imgui.Key, pointer: str
) -> None:
    """The window is at one end, the combo open, and the key would move it away from there."""
    rig = ComboRig(foot=foot)
    x0, y0, x1, y1 = open_combo(ui, rig)
    start = rig.y
    # Over the popup's list (it hangs below the combo), or over the window's own rows beside it.
    ui.mouse_move(*(((x0 + x1) / 2, y1 + 30.0) if pointer == "over_popup" else (280.0, 120.0)))
    run(ui, rig, 3)
    assert rig.popup
    hovered = imgui.get_current_context().hovered_window
    assert (hovered is not None and hovered.name.startswith("##Combo")) == (pointer == "over_popup")
    tap(ui, rig, key)
    assert rig.y == start, f"{key.name} moved the window under an open popup"
    assert rig.popup, f"{key.name} closed the popup"


def test_the_window_gets_its_keys_back_when_the_popup_closes(ui: Sim) -> None:
    rig = ComboRig()
    open_combo(ui, rig)
    ui.mouse_move(*OTHER)  # a click elsewhere closes the popup
    run(ui, rig, 2)
    ui.mouse_button(0, True)
    run(ui, rig, 1)
    ui.mouse_button(0, False)
    run(ui, rig, 3)
    assert not rig.popup
    ui.mouse_move(*INSIDE)
    run(ui, rig, 3)
    tap(ui, rig, imgui.Key.page_down)
    assert rig.y == pytest.approx(PAGE)


def test_a_popup_the_window_is_itself_scrolls_by_key(ui: Sim) -> None:
    """The rule is for a popup above the window, not for a popup's own scrolling."""
    seen: list[float] = []

    def body() -> None:
        imgui.open_popup("menu") if not imgui.is_popup_open("menu") else None
        imgui.set_next_window_size(imgui.ImVec2(300.0, 150.0))
        imgui.set_next_window_pos(imgui.ImVec2(8.0, 8.0))
        if imgui.begin_popup("menu", SCROLL_WINDOW_FLAGS):
            for i in range(100):
                imgui.text(f"row {i}")
            seen.append(scroll_window().scroll_y)
            imgui.end_popup()

    ui.frames(4, body, window=False)
    ui.mouse_move(*INSIDE)
    ui.frames(3, body, window=False)
    tap(ui, body, imgui.Key.page_down)
    assert seen[-1] == pytest.approx(PAGE)
