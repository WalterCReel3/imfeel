"""`scroll_area`: scrollbar policy, keys, follow-tail, drag-edge scrolling, imscribe cooperation."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from imgui_bundle import imgui

from harness import FRAME_TIME, Sim
from imfeel import apply_style, scrollbar_alphas, to_imvec4, with_alpha
from imfeel import scroll as sc
from imfeel.palette import PPTMSTR, PPTMSTR_LIGHT
from imfeel.scroll import ScrollArea, edge_scroll, scroll_area

NAV = imgui.ConfigFlags_.nav_enable_keyboard.value | imgui.ConfigFlags_.nav_enable_gamepad.value
INSIDE = (50.0, 100.0)  # the area is at (8, 8) .. (308, 158)
BELOW = (50.0, 200.0)  # 42 px under its bottom edge
ABOVE = (50.0, 0.0)  # 8 px over its top edge
AWAY = (600.0, 500.0)
LINE = 22.0  # 16 px text + 6 px item spacing
PAGE = 128.0  # the 150 px area less one line


@pytest.fixture
def ui(sim: Sim) -> Iterator[Sim]:
    imgui.get_style().font_size_base = 16.0
    apply_style(PPTMSTR)
    yield sim


class Rig:
    """One scroll area in a host window, and what it answered each frame."""

    def __init__(self, rows: int = 100, **kw: Any) -> None:
        self.rows = rows
        self.kw = kw
        self.name = kw.pop("name", "A")
        self.size = kw.pop("size", (300.0, 150.0))
        self.areas: list[ScrollArea] = []
        self.inside: Callable[[], None] | None = None  # extra content, from a test
        self.start_at: float | None = None

    def __call__(self) -> None:
        with scroll_area(self.name, self.size, **self.kw) as area:
            for i in range(self.rows):
                imgui.text(f"row {i}")
            if self.inside is not None:
                self.inside()
            if self.start_at is not None:
                imgui.set_scroll_y(self.start_at)
                self.start_at = None
        self.areas.append(area)

    @property
    def y(self) -> float:
        return self.areas[-1].scroll_y

    @property
    def last(self) -> ScrollArea:
        return self.areas[-1]


def settle(ui: Sim, rig: Rig, *, hover: tuple[float, float], click: Any = None) -> None:
    ui.frames(2, rig)
    if click is not None:
        ui.click(click, rig)
    ui.mouse_move(*hover)
    ui.frames(3, rig)


def press(ui: Sim, rig: Rig, key: imgui.Key) -> float:
    ui.tap(key, rig, hold=2)
    ui.frames(2, rig)
    return rig.y


def at(ui: Sim, rig: Rig, y: float) -> None:
    rig.start_at = y
    ui.frames(3, rig)
    assert rig.y == pytest.approx(y)


# -- the scrollbar policy -------------------------------------------------------------------------


def test_the_vertical_bar_is_always_there_and_the_horizontal_only_when_asked(ui: Sim) -> None:
    seen: dict[str, Any] = {}

    def probe(**kw: Any) -> None:
        with scroll_area("short", (300.0, 150.0), **kw):
            imgui.text("fits")
            flags = imgui.internal.get_current_window().flags
            seen[repr(kw)] = (
                bool(flags & imgui.WindowFlags_.always_vertical_scrollbar.value),
                bool(flags & imgui.WindowFlags_.horizontal_scrollbar.value),
            )

    ui.frame(lambda: probe())
    ui.frame(lambda: probe(horizontal=True))
    assert seen["{}"] == (
        True,
        False,
    )  # a bar even though nothing scrolls: no reflow when one is needed
    assert seen["{'horizontal': True}"] == (True, True)


def test_the_scrollbar_is_coloured_from_the_palette_and_everything_is_popped(ui: Sim) -> None:
    inside: dict[str, Any] = {}
    outside: dict[str, Any] = {}

    def colour(slot: imgui.Col_) -> tuple[float, ...]:
        v = imgui.get_style().color_(slot)
        return (v.x, v.y, v.z, v.w)

    def body() -> None:
        outside["before"] = colour(imgui.Col_.scrollbar_bg)
        with scroll_area("A", (300.0, 150.0), palette=PPTMSTR_LIGHT):
            inside["bg"] = colour(imgui.Col_.scrollbar_bg)
            inside["grab"] = colour(imgui.Col_.scrollbar_grab)
            inside["active"] = colour(imgui.Col_.scrollbar_grab_active)
        outside["after"] = colour(imgui.Col_.scrollbar_bg)

    ui.frame(body)
    track, grab = scrollbar_alphas(PPTMSTR_LIGHT)
    want_bg = to_imvec4(with_alpha(PPTMSTR_LIGHT.text, track))
    want_grab = to_imvec4(with_alpha(PPTMSTR_LIGHT.text_dim, grab))
    assert inside["bg"] == pytest.approx((want_bg.x, want_bg.y, want_bg.z, want_bg.w))
    assert inside["grab"] == pytest.approx((want_grab.x, want_grab.y, want_grab.z, want_grab.w))
    assert inside["active"][:3] == pytest.approx(PPTMSTR_LIGHT.accent[:3])
    assert outside["after"] == outside["before"]


def test_a_size_can_be_an_imvec2_and_the_block_always_runs(ui: Sim) -> None:
    ran: list[bool] = []

    def body() -> None:
        with scroll_area("A", imgui.ImVec2(120.0, 60.0)) as area:
            ran.append(area.visible)
            imgui.text("x")

    ui.frame(body)
    assert ran == [True]


def test_an_exception_in_the_block_ends_the_child_and_pops_the_style(ui: Sim) -> None:
    def body() -> None:
        before = imgui.get_style().color_(imgui.Col_.scrollbar_bg).w
        with pytest.raises(RuntimeError):
            with scroll_area("A", (300.0, 150.0)):
                raise RuntimeError("boom")
        assert imgui.get_style().color_(imgui.Col_.scrollbar_bg).w == before

    ui.frame(body)  # an unbalanced begin_child or style push asserts at the end of the frame
    ui.frame(body)


# -- keys -----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("key", "start", "want"),
    [
        (imgui.Key.down_arrow, 500.0, 500.0 + LINE),
        (imgui.Key.up_arrow, 500.0, 500.0 - LINE),
        (imgui.Key.page_down, 500.0, 500.0 + PAGE),
        (imgui.Key.page_up, 500.0, 500.0 - PAGE),
        (imgui.Key.home, 500.0, 0.0),
        (imgui.Key.end, 500.0, math.inf),  # the foot: clamped to the scroll's maximum
        (imgui.Key.up_arrow, 0.0, 0.0),  # clamped at the top
        (imgui.Key.page_up, 10.0, 0.0),
    ],
)
@pytest.mark.parametrize("how", ["hovered", "focused"])
def test_each_key_moves_the_scroll_when_hovered_or_focused(
    ui: Sim, key: imgui.Key, start: float, want: float, how: str
) -> None:
    rig = Rig()
    if how == "hovered":
        settle(ui, rig, hover=INSIDE)
    else:
        settle(ui, rig, hover=AWAY, click=INSIDE)
    at(ui, rig, start)
    most = rig.last.scroll_max_y
    assert press(ui, rig, key) == pytest.approx(most if want == math.inf else want)


def test_nothing_moves_when_neither_hovered_nor_focused(ui: Sim) -> None:
    rig = Rig()
    settle(ui, rig, hover=AWAY)
    at(ui, rig, 500.0)
    for key in (imgui.Key.down_arrow, imgui.Key.page_down, imgui.Key.end, imgui.Key.home):
        assert press(ui, rig, key) == 500.0


def test_the_area_under_the_pointer_gets_the_keys_not_the_focused_one(ui: Sim) -> None:
    a, b = Rig(name="A"), Rig(name="B")

    def body() -> None:
        a()
        b()

    ui.frames(2, body)
    ui.click((50.0, 50.0), body)  # focus A
    ui.mouse_move(50.0, 250.0)  # the pointer over B (at y 164 .. 314)
    ui.frames(3, body)
    ui.tap(imgui.Key.page_down, body, hold=2)
    ui.frames(2, body)
    assert (a.y, b.y) == (0.0, PAGE)


def test_keys_repeat_while_held(ui: Sim) -> None:
    rig = Rig()
    settle(ui, rig, hover=INSIDE)
    ui.tap(imgui.Key.down_arrow, rig, hold=40)
    ui.frames(2, rig)
    assert rig.y > 3 * LINE


def test_a_text_field_being_typed_in_keeps_the_keys(ui: Sim) -> None:
    rig = Rig(size=(300.0, 100.0))
    text = [""]

    def body() -> None:
        imgui.set_next_item_width(200.0)
        _, text[0] = imgui.input_text("##field", text[0])
        rig()

    ui.frames(2, body)
    ui.click((50.0, 15.0), body)  # into the field
    ui.mouse_move(50.0, 90.0)  # and the pointer over the area below it
    ui.frames(3, body)
    assert ui.io.want_text_input
    ui.tap(imgui.Key.page_down, body, hold=2)
    ui.tap(imgui.Key.end, body, hold=2)
    ui.frames(2, body)
    assert rig.y == 0.0


def test_the_keys_can_be_switched_off(ui: Sim) -> None:
    rig = Rig(keys=False)
    settle(ui, rig, hover=INSIDE)
    assert press(ui, rig, imgui.Key.page_down) == 0.0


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
        press(ui, rig, key)
        assert ui.io.config_flags & NAV == 0
    ui.mouse_button(0, True)
    ui.mouse_move(*BELOW)
    ui.frames(5, rig)
    assert ui.io.config_flags & NAV == 0
    assert not ui.io.nav_active


# -- follow-tail ----------------------------------------------------------------------------------


def growing(ui: Sim, rig: Rig, frames: int, per_frame: int = 4) -> None:
    for _ in range(frames):
        rig.rows += per_frame
        ui.frame(rig)


def test_a_following_area_stays_at_the_foot_while_content_arrives(ui: Sim) -> None:
    rig = Rig(rows=30, follow_tail=True)
    ui.frames(3, rig)
    growing(ui, rig, 20)
    ui.frames(2, rig)
    assert rig.last.scroll_max_y > 500.0
    assert rig.y == pytest.approx(rig.last.scroll_max_y, abs=1.0)
    assert rig.last.following


def test_an_area_that_does_not_follow_stays_where_it_is(ui: Sim) -> None:
    rig = Rig(rows=30)
    ui.frames(3, rig)
    growing(ui, rig, 20)
    assert rig.y == 0.0
    assert not rig.last.following


def test_an_upward_wheel_leaves_the_tail_and_the_foot_resumes_it(ui: Sim) -> None:
    rig = Rig(rows=60, follow_tail=True)
    settle(ui, rig, hover=INSIDE)
    growing(ui, rig, 5)
    assert rig.last.following
    ui.wheel(dy=2.0)  # up
    growing(ui, rig, 5)
    left = rig.y
    assert not rig.last.following
    assert left < rig.last.scroll_max_y - 20.0
    growing(ui, rig, 10)  # more arrives: the view is not yanked back
    assert rig.y == pytest.approx(left, abs=1.0)
    press(ui, rig, imgui.Key.end)  # back at the foot: following resumes
    growing(ui, rig, 3)
    assert rig.last.following
    assert rig.y == pytest.approx(rig.last.scroll_max_y, abs=1.0)


@pytest.mark.parametrize("key", [imgui.Key.up_arrow, imgui.Key.page_up, imgui.Key.home])
def test_scrolling_up_by_key_leaves_the_tail(ui: Sim, key: imgui.Key) -> None:
    rig = Rig(rows=60, follow_tail=True)
    settle(ui, rig, hover=INSIDE)
    growing(ui, rig, 3)
    press(ui, rig, key)
    growing(ui, rig, 5)
    assert not rig.last.following
    assert rig.y < rig.last.scroll_max_y - 10.0


def test_a_drag_carried_upward_leaves_the_tail(ui: Sim) -> None:
    rig = Rig(rows=60, follow_tail=True)
    settle(ui, rig, hover=INSIDE)
    growing(ui, rig, 3)
    ui.mouse_move(*INSIDE)
    ui.mouse_button(0, True)
    ui.mouse_move(*ABOVE)
    growing(ui, rig, 6, per_frame=1)
    assert not rig.last.following


def test_turning_follow_on_engages_afresh(ui: Sim) -> None:
    rig = Rig(rows=60, follow_tail=True)
    settle(ui, rig, hover=INSIDE)
    ui.wheel(dy=2.0)
    ui.frames(3, rig)
    assert not rig.last.following
    rig.kw["follow_tail"] = False
    ui.frames(2, rig)
    rig.kw["follow_tail"] = True
    growing(ui, rig, 4)
    assert rig.last.following


def test_follow_tail_is_not_a_global_nav_switch(ui: Sim) -> None:
    rig = Rig(rows=40, follow_tail=True)
    ui.frames(5, rig)
    assert ui.io.config_flags & NAV == 0


# -- drag-edge scrolling --------------------------------------------------------------------------


def drag_to(
    ui: Sim, rig: Rig, start: tuple[float, float], end: tuple[float, float], frames: int
) -> None:
    ui.mouse_move(*start)
    ui.frames(2, rig)
    ui.mouse_button(0, True)
    ui.frame(rig)
    ui.mouse_move(*end)
    ui.frames(frames, rig)


def test_the_rule_is_zero_inside_signed_outside_and_bounded() -> None:
    dt = 1.0 / 60.0
    assert edge_scroll(100.0, 8.0, 158.0, dt) == 0.0
    assert edge_scroll(8.0, 8.0, 158.0, dt) == 0.0  # on the edge is inside
    assert edge_scroll(178.0, 8.0, 158.0, dt) == pytest.approx((120.0 + 10.0 * 20.0) * dt)
    assert edge_scroll(-12.0, 8.0, 158.0, dt) == pytest.approx(-(120.0 + 10.0 * 20.0) * dt)
    far = edge_scroll(5000.0, 8.0, 158.0, dt)
    assert far == pytest.approx(1500.0 * dt)  # the ceiling
    assert edge_scroll(200.0, 8.0, 158.0, 1.0) == pytest.approx(
        edge_scroll(200.0, 8.0, 158.0, 0.1)
    )  # one stalled frame counts as 0.1 s
    for bad in (0.0, -1.0, math.nan, math.inf):
        assert edge_scroll(200.0, 8.0, 158.0, bad) == 0.0
    assert edge_scroll(math.nan, 8.0, 158.0, dt) == 0.0
    assert edge_scroll(math.inf, 8.0, 158.0, dt) == 0.0


def test_a_drag_below_the_area_scrolls_it_down_each_frame(ui: Sim) -> None:
    rig = Rig()
    settle(ui, rig, hover=AWAY)
    drag_to(ui, rig, INSIDE, BELOW, 12)
    step = edge_scroll(BELOW[1], 8.0, 158.0, FRAME_TIME)  # 42 px past the edge
    assert rig.y == pytest.approx(10 * step, abs=2 * step)
    assert rig.last.scrolled_by == "edge"
    before = rig.y
    ui.frames(5, rig)
    assert rig.y > before  # held still outside: it keeps scrolling


def test_speed_grows_with_the_distance_past_the_edge(ui: Sim) -> None:
    def scrolled(end_y: float) -> float:
        rig = Rig(name=f"area{end_y}")
        settle(ui, rig, hover=AWAY)
        drag_to(ui, rig, INSIDE, (50.0, end_y), 10)
        ui.mouse_button(0, False)
        ui.frames(2, rig)
        return rig.y

    near, far = scrolled(158.0 + 20.0), scrolled(158.0 + 100.0)
    assert far > 2.5 * near  # (120 + 10 x 100) / (120 + 10 x 20) = 3.5


def test_the_distance_is_per_second_not_per_frame(ui: Sim) -> None:
    def scrolled(dt: float) -> float:
        ui.io.delta_time = dt
        rig = Rig(name=f"dt{dt}")
        settle(ui, rig, hover=AWAY)
        drag_to(ui, rig, INSIDE, BELOW, 10)
        ui.mouse_button(0, False)
        ui.frames(2, rig)
        return rig.y

    slow = scrolled(1.0 / 60.0)
    fast = scrolled(1.0 / 30.0)  # half the frames a second: twice the distance a frame
    assert fast == pytest.approx(2.0 * slow, rel=0.25)


def test_a_drag_above_the_area_scrolls_it_up(ui: Sim) -> None:
    rig = Rig()
    settle(ui, rig, hover=AWAY)
    at(ui, rig, 400.0)
    drag_to(ui, rig, INSIDE, ABOVE, 10)
    assert rig.y < 400.0 - 20.0
    assert rig.y >= 0.0


def test_it_stops_at_the_ends_and_on_release(ui: Sim) -> None:
    rig = Rig(rows=20)
    settle(ui, rig, hover=AWAY)
    drag_to(ui, rig, INSIDE, BELOW, 200)  # far more than the content
    assert rig.y == pytest.approx(rig.last.scroll_max_y)
    ui.mouse_button(0, False)
    ui.frames(3, rig)
    at(ui, rig, 40.0)
    ui.mouse_move(*BELOW)
    ui.frames(10, rig)
    assert rig.y == 40.0  # no button held: nothing scrolls


def test_a_press_that_began_outside_does_not_scroll_it(ui: Sim) -> None:
    rig = Rig()
    settle(ui, rig, hover=AWAY)
    drag_to(ui, rig, (400.0, 300.0), BELOW, 10)  # pressed on the host window, beside the area
    assert rig.y == 0.0
    assert rig.last.scrolled_by is None


def test_a_press_on_the_scrollbar_is_not_a_content_drag(ui: Sim) -> None:
    rig = Rig()
    settle(ui, rig, hover=AWAY)
    drag_to(ui, rig, (300.0, 40.0), BELOW, 10)  # x 300 is inside the 16 px bar at 292 .. 308
    assert all(a.scrolled_by != "edge" for a in rig.areas)


def test_the_edge_can_be_switched_off(ui: Sim) -> None:
    rig = Rig(drag_scroll=False)
    settle(ui, rig, hover=AWAY)
    drag_to(ui, rig, INSIDE, BELOW, 10)
    assert rig.y == 0.0


def test_a_drag_that_began_in_a_text_field_does_not_scroll_the_area_below(ui: Sim) -> None:
    rig = Rig(size=(300.0, 100.0))
    text = ["some text that goes on"]

    def body() -> None:
        imgui.set_next_item_width(200.0)
        _, text[0] = imgui.input_text("##field", text[0])
        rig()

    ui.frames(2, body)
    ui.click((50.0, 15.0), body)  # into the field
    ui.mouse_button(0, True)  # and press again in it, then carry the drag far under the area
    ui.frame(body)
    ui.mouse_move(50.0, 300.0)
    ui.frames(10, body)
    assert ui.io.want_text_input
    assert rig.y == 0.0


# -- working with a view that scrolls itself (imscribe's fix/drag-edge-autoscroll) -----------------


def test_an_area_works_with_a_child_that_already_scrolls_on_a_drag(ui: Sim) -> None:
    """The view's own scroll (same rule, same frame) is left alone: nothing scrolls twice."""
    seen: dict[str, float] = {}

    def view_scrolls() -> None:
        # What imscribe's `scroll_toward` does from inside a view's drag handler.
        if imgui.is_mouse_down(imgui.MouseButton_.left):
            window = imgui.internal.get_current_window()
            inner = window.inner_rect
            step = edge_scroll(
                imgui.get_mouse_pos().y, inner.min.y, inner.max.y, imgui.get_io().delta_time
            )
            now, most = imgui.get_scroll_y(), imgui.get_scroll_max_y()
            if step and 0.0 <= now + step <= most:
                imgui.set_scroll_y(now + step)
                seen["asked"] = seen.get("asked", 0.0) + 1

    with_area, without = Rig(name="a"), Rig(name="b", drag_scroll=False)
    with_area.inside = view_scrolls
    without.inside = view_scrolls
    for rig in (with_area, without):
        settle(ui, rig, hover=AWAY)
        drag_to(ui, rig, INSIDE, BELOW, 12)
        ui.mouse_button(0, False)
        ui.frames(3, rig)
    assert with_area.y == pytest.approx(without.y)  # the same scroll with the area's own on or off
    assert all(a.scrolled_by != "edge" for a in with_area.areas)  # it deferred, every frame


def test_a_scroll_the_child_asked_for_beats_the_areas_own(ui: Sim) -> None:
    """A child with another rule (3 px a frame) decides; the area does not override it."""
    rig = Rig()

    def slow_view() -> None:
        if imgui.is_mouse_down(imgui.MouseButton_.left):
            imgui.set_scroll_y(imgui.get_scroll_y() + 3.0)

    rig.inside = slow_view
    settle(ui, rig, hover=AWAY)
    drag_to(ui, rig, INSIDE, BELOW, 12)
    assert rig.y == pytest.approx(3.0 * 12, abs=6.0)
    assert rig.y < 60.0  # the area alone would have moved ~9 px a frame
    assert all(a.scrolled_by != "edge" for a in rig.areas)


def test_without_such_a_child_the_area_scrolls_for_imscribe_0_2_0(ui: Sim) -> None:
    """imscribe 0.2.0's view never scrolls on a drag: the area carries a view that only selects."""
    selected: list[tuple[float, float]] = []

    def selecting_view() -> None:
        if imgui.is_mouse_down(imgui.MouseButton_.left):
            selected.append((imgui.get_mouse_pos().y, imgui.get_scroll_y()))

    rig = Rig()
    rig.inside = selecting_view
    settle(ui, rig, hover=AWAY)
    drag_to(ui, rig, INSIDE, BELOW, 12)
    assert rig.y > 50.0
    assert rig.last.scrolled_by == "edge"
    assert selected[-1][1] > selected[2][1]  # the view saw the pane move under its drag


def test_a_press_that_an_item_inside_the_area_took_still_carries_the_drag(ui: Sim) -> None:
    """A view takes the press with an invisible button, which makes the window read as unhovered."""
    rig = Rig(rows=0)

    def view() -> None:
        imgui.invisible_button("##view", imgui.ImVec2(250.0, 3000.0))

    rig.inside = view
    settle(ui, rig, hover=AWAY)
    drag_to(ui, rig, INSIDE, BELOW, 12)
    assert rig.y > 50.0
    assert rig.last.scrolled_by == "edge"


@pytest.fixture
def typeset(ui: Sim) -> Iterator[Any]:
    """A real imscribe view and its theme, in the sim's context; imscribe's state put back."""
    from imscribe import TypesetView, parse_markdown, typesetter

    from imfeel.fonts import imscribe_palette, imscribe_theme, load_typeset_fonts

    assert load_typeset_fonts()
    theme, palette = imscribe_theme(), imscribe_palette(PPTMSTR)
    text = "\n\n".join(f"Paragraph {i}: lorem ipsum dolor sit amet." for i in range(80))
    view = TypesetView(parse_markdown(text, theme), theme=theme, palette=palette)
    try:
        yield view, palette
    finally:
        typesetter.unload()


def test_with_a_real_imscribe_view_a_drag_scrolls_once_per_frame(ui: Sim, typeset: Any) -> None:
    """Whether or not this imscribe scrolls on a drag (0.2.0 does not; its next release does)."""
    view, palette = typeset
    scrolls: list[float] = []

    def body() -> None:
        with scroll_area("doc", (400.0, 200.0)) as area:
            view.draw(palette=palette)
        scrolls.append(area.scroll_y)

    ui.frames(4, body)
    ui.mouse_move(100.0, 100.0)
    ui.frames(3, body)
    ui.mouse_button(0, True)
    ui.frame(body)
    ui.mouse_move(100.0, 330.0)  # 122 px under the area's bottom edge (208)
    ui.frames(10, body)
    step = edge_scroll(330.0, 8.0, 208.0, FRAME_TIME)
    deltas = [b - a for a, b in zip(scrolls[-6:], scrolls[-5:], strict=False)]
    assert len(deltas) == 5
    for delta in deltas:
        assert delta == pytest.approx(step, abs=1.0)  # one step a frame: never two
    ui.mouse_button(0, False)
    ui.frames(2, body)


# -- wheels_here and follow_tail, lifted from pptmstr ----------------------------------------------


def test_wheels_here_follows_who_would_scroll(ui: Sim) -> None:
    answers: dict[str, bool] = {}

    def body() -> None:
        imgui.begin_child("outer", imgui.ImVec2(300.0, 150.0), imgui.ChildFlags_.borders)
        for i in range(30):
            imgui.text(f"outer {i}")
        imgui.begin_child("static", imgui.ImVec2(0.0, 40.0), imgui.ChildFlags_.borders)
        imgui.text("fits")
        imgui.end_child()
        imgui.begin_child("scrolls", imgui.ImVec2(0.0, 40.0), imgui.ChildFlags_.borders)
        for i in range(30):
            imgui.text(f"inner {i}")
        imgui.end_child()
        answers["outer"] = sc.wheels_here()
        imgui.end_child()

    ui.frames(3, body)
    ui.mouse_move(*AWAY)
    ui.frames(2, body)
    assert answers["outer"] is False  # the pointer is elsewhere
    ui.mouse_move(50.0, 30.0)  # over the outer child's own text
    ui.frames(2, body)
    assert answers["outer"] is True


def test_wheels_here_is_false_over_a_child_that_scrolls_itself(ui: Sim) -> None:
    answers: list[bool] = []

    def body() -> None:
        imgui.begin_child("outer", imgui.ImVec2(300.0, 150.0), imgui.ChildFlags_.borders)
        imgui.begin_child("scrolls", imgui.ImVec2(0.0, 100.0), imgui.ChildFlags_.borders)
        for i in range(30):
            imgui.text(f"inner {i}")
        imgui.end_child()
        imgui.text("under it")
        answers.append(sc.wheels_here())
        imgui.end_child()

    ui.frames(3, body)
    ui.mouse_move(50.0, 50.0)  # over the inner, scrolling child
    ui.frames(3, body)
    assert answers[-1] is False
    ui.mouse_move(50.0, 140.0)  # over the outer child, below the inner one
    ui.frames(3, body)
    assert answers[-1] is True


def test_the_raw_follow_tail_function(ui: Sim) -> None:
    results: list[bool] = []
    following = [True]

    def body() -> None:
        imgui.begin_child("log", imgui.ImVec2(300.0, 150.0), imgui.ChildFlags_.borders)
        for i in range(60):
            imgui.text(f"row {i}")
        following[0] = sc.follow_tail(following[0])
        results.append(following[0])
        imgui.end_child()

    ui.frames(4, body)
    assert following[0] is True  # pinned
    ui.mouse_move(*INSIDE)
    ui.frames(2, body)
    ui.wheel(dy=2.0)
    ui.frames(2, body)
    assert following[0] is False  # an upward wheel left it
    ui.frames(6, body)
    assert following[0] is False  # and nothing pins it
    # back at the foot, it resumes
    ui.wheel(dy=-200.0)
    ui.frames(8, body)
    assert following[0] is True


# -- the scrollbar leaves the tail (fix-review2 c) ---------------------------------------------

BAR = (300.0, 152.0)  # on the vertical bar's grab at the foot (the area is (8, 8) .. (308, 158))
BAR_UP = (300.0, 40.0)


def test_dragging_the_scrollbar_up_leaves_the_tail_and_stays_there(ui: Sim) -> None:
    rig = Rig(rows=60, follow_tail=True)
    settle(ui, rig, hover=AWAY)
    growing(ui, rig, 3)
    ui.mouse_move(*BAR)
    ui.frames(2, rig)
    ui.mouse_button(0, True)
    ui.frames(2, rig)
    ui.mouse_move(*BAR_UP)
    growing(ui, rig, 4, per_frame=1)
    assert not rig.last.following
    assert rig.y < rig.last.scroll_max_y / 2.0  # a drag of the thumb, not a page from the track
    ui.mouse_button(0, False)
    growing(ui, rig, 6, per_frame=1)  # released away from the foot: not yanked back
    assert not rig.last.following
    assert rig.y < rig.last.scroll_max_y - 100.0


def test_dragging_the_scrollbar_back_to_the_foot_resumes_the_tail(ui: Sim) -> None:
    rig = Rig(rows=60, follow_tail=True)
    settle(ui, rig, hover=AWAY)
    growing(ui, rig, 3)
    ui.mouse_move(*BAR)
    ui.frames(2, rig)
    ui.mouse_button(0, True)
    ui.frames(2, rig)
    ui.mouse_move(*BAR_UP)
    growing(ui, rig, 4, per_frame=1)
    ui.mouse_move(300.0, 190.0)
    ui.frames(4, rig)
    ui.mouse_button(0, False)
    ui.frames(2, rig)
    assert rig.last.following
    growing(ui, rig, 4, per_frame=1)
    assert rig.y == pytest.approx(rig.last.scroll_max_y, abs=1.0)


def test_a_click_on_the_track_leaves_the_tail(ui: Sim) -> None:
    rig = Rig(rows=60, follow_tail=True)
    settle(ui, rig, hover=AWAY)
    growing(ui, rig, 3)
    ui.click((300.0, 20.0), rig)  # the track above the grab: a page up
    growing(ui, rig, 6, per_frame=1)
    assert not rig.last.following
    assert rig.y < rig.last.scroll_max_y - 20.0


# -- a short area inside a long one (fix-review2 d) ---------------------------------------------


class Nested:
    """A long area holding a short one that has nothing to scroll."""

    def __init__(self) -> None:
        self.outer: list[ScrollArea] = []
        self.inner: list[ScrollArea] = []

    def __call__(self) -> None:
        with scroll_area("outer", (300.0, 150.0)) as outer:
            imgui.text("top")
            with scroll_area("inner", (0.0, 60.0), border=True) as inner:
                imgui.text("fits")
            for i in range(100):
                imgui.text(f"outer {i}")
        self.outer.append(outer)
        self.inner.append(inner)


def test_a_short_area_hands_the_keys_to_the_long_one_around_it(ui: Sim) -> None:
    rig = Nested()
    ui.frames(3, rig)
    assert rig.inner[-1].scroll_max_y == 0.0
    ui.mouse_move(50.0, 40.0)  # over the inner area, which cannot scroll
    ui.frames(3, rig)
    ui.tap(imgui.Key.page_down, rig, hold=2)
    ui.frames(2, rig)
    assert rig.outer[-1].scroll_y > 100.0
    assert rig.inner[-1].scroll_y == 0.0


def test_a_short_area_keeps_the_keys_when_nothing_around_it_scrolls(ui: Sim) -> None:
    rig = Rig(rows=2)
    settle(ui, rig, hover=INSIDE)
    assert press(ui, rig, imgui.Key.page_down) == 0.0
    assert rig.last.scroll_max_y == 0.0


# -- a popup open above the area: its keys are its own -----------------------------------------


@pytest.mark.parametrize("pointer", ["over_popup", "beside_popup"])
def test_an_open_popup_keeps_the_keys_from_the_area_beneath(ui: Sim, pointer: str) -> None:
    from imfeel import values

    seen: dict[str, Any] = {"rect": (0.0, 0.0, 0.0, 0.0), "popup": False, "i": 0}

    def combo() -> None:
        imgui.set_next_item_width(120.0)
        _, seen["i"] = values.combo("pick", seen["i"], [f"item {i}" for i in range(5)])
        lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
        seen["rect"] = (float(lo.x), float(lo.y), float(hi.x), float(hi.y))
        seen["popup"] = bool(imgui.is_popup_open("", imgui.PopupFlags_.any_popup_id.value))

    rig = Rig()
    rig.inside = combo  # after the rows: the area is scrolled to the foot, the combo on show
    ui.frames(3, rig)
    rig.start_at = 1.0e6
    ui.frames(4, rig)
    foot = rig.y
    assert foot > 100.0
    x0, y0, x1, y1 = seen["rect"]
    ui.click(((x0 + x1) / 2, (y0 + y1) / 2), rig)
    ui.frames(3, rig)
    assert seen["popup"]
    # The popup hangs below the combo, over the area's foot and past it.
    ui.mouse_move(*(((x0 + x1) / 2, y1 + 30.0) if pointer == "over_popup" else (250.0, 100.0)))
    ui.frames(3, rig)
    for key in (imgui.Key.page_up, imgui.Key.home, imgui.Key.up_arrow):
        ui.tap(key, rig, hold=2)
        ui.frames(2, rig)
        assert rig.y == foot, f"{key.name} moved the area under an open popup"
        assert seen["popup"], f"{key.name} closed the popup"
