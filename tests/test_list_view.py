"""`list_view`: native multi-select (click, Ctrl, Shift, box, Escape), keyboard rows, 10k rows."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from imgui_bundle import imgui

from harness import FRAME_TIME, Sim
from imfeel import apply_style, to_u32
from imfeel.listview import (
    DEFAULTS,
    ROW_EDGE_BAR_EMS,
    ROW_HEIGHT_EMS,
    ROW_PADDING_X_EMS,
    Selection,
    list_view,
)
from imfeel.palette import PPTMSTR, PPTMSTR_LIGHT
from imfeel.scroll import edge_scroll

NAV = imgui.ConfigFlags_.nav_enable_keyboard.value | imgui.ConfigFlags_.nav_enable_gamepad.value
ROW = 28.0  # 1.75 em at 16 px
AWAY = (600.0, 500.0)


def y(row: int, *, into: float = 10.0) -> float:
    """Screen y of a point inside row `row` of a list whose area starts at y 8."""
    return 8.0 + ROW * row + into


@pytest.fixture
def ui(sim: Sim) -> Iterator[Sim]:
    imgui.get_style().font_size_base = 16.0
    apply_style(PPTMSTR)
    yield sim


class Rig:
    """A list of `count` rows, what it drew, and the changes it reported."""

    def __init__(self, count: int = 10_000, **kw: Any) -> None:
        self.count = count
        self.kw = kw
        self.size = kw.pop("size", (300.0, 200.0))
        given = kw.pop("selection", None)
        self.selection: Selection = Selection() if given is None else given
        self.drawn: list[tuple[int, bool]] = []
        self.changes: list[bool] = []
        self.content: Callable[[int, bool], None] = lambda i, selected: imgui.text(f"Row {i}")
        self.scroll: list[float] = []

    def row(self, index: int, selected: bool) -> None:
        self.drawn.append((index, selected))
        self.content(index, selected)

    def __call__(self) -> bool:
        self.drawn.clear()
        changed = list_view("L", self.count, self.row, self.selection, self.size, **self.kw)
        self.changes.append(changed)
        return changed

    @property
    def picked(self) -> list[int]:
        return self.selection.indices()


def hold(ui: Sim, rig: Rig, left: imgui.Key, mod: imgui.Key, down: bool = True) -> None:
    """A modifier as a backend sends it (the side's key and `Mod_`), the list drawn under it."""
    ui.key(left, down)
    ui.key(mod, down)
    ui.frames(2, rig)


def shift(ui: Sim, rig: Rig, down: bool = True) -> None:
    hold(ui, rig, imgui.Key.left_shift, imgui.Key.mod_shift, down)


def ctrl(ui: Sim, rig: Rig, down: bool = True) -> None:
    hold(ui, rig, imgui.Key.left_ctrl, imgui.Key.mod_ctrl, down)


def click_row(ui: Sim, rig: Rig, row: int) -> None:
    ui.click((100.0, y(row)), rig)
    ui.frames(2, rig)


# -- the model ---------------------------------------------------------------------------------


def test_the_selection_model() -> None:
    s = Selection([3, 1])
    assert s.indices() == [1, 3] and len(s) == 2 and 3 in s and 2 not in s and bool(s)
    s.set_only(5)
    assert s.indices() == [5] and (s.anchor, s.cursor) == (5, 5)
    s.set_range(8, 6)  # either way round
    assert s.indices() == [5, 6, 7, 8]
    s.set_range(6, 7, selected=False)
    assert s.indices() == [5, 8]
    s.toggle(5)
    s.toggle(9)
    assert s.indices() == [8, 9] and s.anchor == 9
    s.select_all(4)
    assert s.indices() == [0, 1, 2, 3]
    s.clear()
    assert not s and s.indices() == []
    assert "Selection([]" in repr(s)


def test_retain_below_forgets_rows_that_are_gone() -> None:
    s = Selection([2, 40, 99])
    s.anchor, s.cursor = 99, 40
    assert s.retain_below(50)
    assert s.indices() == [2, 40] and s.anchor is None and s.cursor == 40
    assert not s.retain_below(50)


# -- the mouse, which is Dear ImGui's ----------------------------------------------------------


def test_a_click_selects_the_row(ui: Sim) -> None:
    rig = Rig()
    ui.frames(3, rig)
    click_row(ui, rig, 2)
    assert rig.picked == [2]
    assert (2, True) in rig.drawn and (3, False) in rig.drawn
    assert any(rig.changes)  # it said so, on the frame it happened


def test_a_second_click_replaces_the_selection(ui: Sim) -> None:
    rig = Rig()
    ui.frames(3, rig)
    click_row(ui, rig, 2)
    click_row(ui, rig, 5)
    assert rig.picked == [5]


def test_ctrl_click_toggles(ui: Sim) -> None:
    rig = Rig()
    ui.frames(3, rig)
    click_row(ui, rig, 2)
    ctrl(ui, rig)
    click_row(ui, rig, 4)
    assert rig.picked == [2, 4]
    click_row(ui, rig, 2)
    assert rig.picked == [4]


def test_shift_click_selects_a_range_from_the_anchor(ui: Sim) -> None:
    rig = Rig()
    ui.frames(3, rig)
    click_row(ui, rig, 1)
    shift(ui, rig)
    click_row(ui, rig, 4)
    assert rig.picked == [1, 2, 3, 4]
    click_row(ui, rig, 0)  # backwards from the same anchor
    assert rig.picked == [0, 1]


def test_dragging_across_rows_box_selects(ui: Sim) -> None:
    rig = Rig()
    ui.frames(3, rig)
    ui.mouse_move(100.0, y(2))
    ui.frames(2, rig)
    ui.mouse_button(0, True)
    ui.frames(2, rig)
    for row in (3, 4, 5):
        ui.mouse_move(100.0, y(row))
        ui.frames(2, rig)
    assert rig.picked == [2, 3, 4, 5]
    ui.mouse_button(0, False)
    ui.frames(2, rig)
    assert rig.picked == [2, 3, 4, 5]
    ui.mouse_move(100.0, y(3))  # dragging back shrinks it
    ui.frames(2, rig)
    assert rig.picked == [2, 3, 4, 5]  # released: the box is final


def test_dragging_back_up_shrinks_the_box(ui: Sim) -> None:
    rig = Rig()
    ui.frames(3, rig)
    ui.mouse_move(100.0, y(2))
    ui.frames(2, rig)
    ui.mouse_button(0, True)
    ui.frames(2, rig)
    ui.mouse_move(100.0, y(6))
    ui.frames(2, rig)
    assert rig.picked == [2, 3, 4, 5, 6]
    ui.mouse_move(100.0, y(3))
    ui.frames(2, rig)
    assert rig.picked == [2, 3]


def test_escape_clears_the_selection(ui: Sim) -> None:
    rig = Rig()
    ui.frames(3, rig)
    click_row(ui, rig, 2)
    shift(ui, rig)
    click_row(ui, rig, 4)
    shift(ui, rig, False)
    assert rig.picked == [2, 3, 4]
    rig.changes.clear()
    ui.tap(imgui.Key.escape, rig)
    ui.frames(2, rig)
    assert rig.picked == []
    assert any(rig.changes)


def test_ctrl_a_selects_every_row_of_a_short_list(ui: Sim) -> None:
    rig = Rig(count=12)
    ui.frames(3, rig)
    click_row(ui, rig, 1)
    ctrl(ui, rig)
    ui.tap(imgui.Key.a, rig)
    ui.frames(2, rig)
    assert rig.picked == list(range(12))


def test_single_select_keeps_one_row(ui: Sim) -> None:
    rig = Rig(single=True)
    ui.frames(3, rig)
    click_row(ui, rig, 2)
    ctrl(ui, rig)
    click_row(ui, rig, 4)
    assert rig.picked == [4]


def test_a_selection_you_set_shows_the_same_frame(ui: Sim) -> None:
    rig = Rig()
    ui.frames(2, rig)
    rig.selection.set_only(3)
    ui.frame(rig)
    assert (3, True) in rig.drawn and (2, False) in rig.drawn


def test_a_list_that_gets_shorter_drops_rows_it_no_longer_has(ui: Sim) -> None:
    rig = Rig(count=100)
    rig.selection.select(60)
    rig.selection.select(3, anchor=False)
    ui.frames(2, rig)
    assert rig.picked == [3, 60]
    rig.count = 40
    ui.frame(rig)
    assert rig.picked == [3]
    assert rig.changes[-1] is True


# -- the rows ----------------------------------------------------------------------------------


def test_rows_are_one_height_and_touch(ui: Sim) -> None:
    tops: list[float] = []
    rig = Rig(count=50)
    rig.content = lambda i, selected: tops.append(imgui.get_cursor_screen_pos().y)
    ui.frames(2, rig)
    ys = tops[-8:]
    assert [round(b - a, 3) for a, b in zip(ys, ys[1:], strict=False)] == [ROW] * 7
    assert ROW_HEIGHT_EMS * 16 == ROW


def test_the_content_starts_padded_and_centred_in_its_row(ui: Sim) -> None:
    seen: list[tuple[float, float]] = []
    rig = Rig(count=20)
    rig.content = lambda i, selected: seen.append(
        (imgui.get_cursor_screen_pos().x, imgui.get_cursor_screen_pos().y)
    )
    ui.frames(2, rig)
    x, top = seen[0]
    assert x == 8.0 + ROW_PADDING_X_EMS * 16  # the area's edge, then 0.5 em
    assert top == 8.0 + (ROW - 16.0) / 2.0  # a 16 px line centred in 28


def drawn_colours(rig: Rig) -> list[set[int]]:
    """The vertex colours of the list's draw list as each row's content was drawn."""
    seen: list[set[int]] = []

    def content(i: int, selected: bool) -> None:
        draw = imgui.get_window_draw_list()
        seen.append({draw.vtx_buffer[k].col for k in range(len(draw.vtx_buffer))})

    rig.content = content
    return seen


def test_a_selected_row_has_the_focus_edge_bar_and_an_unselected_one_does_not(ui: Sim) -> None:
    rig = Rig(count=20)
    colours = drawn_colours(rig)
    focus = to_u32(PPTMSTR.focus)
    ui.frames(3, rig)
    assert focus not in colours[-1]
    rig.selection.set_only(1)
    ui.frames(2, rig)
    assert focus in colours[-1]
    assert abs(ROW_EDGE_BAR_EMS * 16 - 3.0) < 1e-9


def test_the_palette_colours_the_bar(ui: Sim) -> None:
    rig = Rig(count=20, palette=PPTMSTR_LIGHT)
    rig.selection.set_only(1)
    colours = drawn_colours(rig)
    ui.frames(3, rig)
    assert to_u32(PPTMSTR_LIGHT.focus) in colours[-1]
    assert to_u32(PPTMSTR.focus) not in colours[-1]


def test_a_button_in_a_row_is_pressed_without_selecting_the_row(ui: Sim) -> None:
    pressed: list[int] = []

    def content(i: int, selected: bool) -> None:
        imgui.small_button(f"go##{i}")
        if imgui.is_item_clicked():
            pressed.append(i)

    rig = Rig(count=20)
    rig.content = content
    ui.frames(3, rig)
    ui.click((8.0 + 8.0 + 8.0, y(2)), rig)  # on the small button, 8 px padding in
    ui.frames(2, rig)
    assert pressed == [2]
    assert rig.picked == []


def test_nothing_is_drawn_for_an_empty_list(ui: Sim) -> None:
    rig = Rig(count=0)
    ui.frames(3, rig)
    assert rig.drawn == [] and rig.changes[-1] is False


# -- ten thousand rows -------------------------------------------------------------------------


def test_ten_thousand_rows_draw_only_the_rows_in_view(ui: Sim) -> None:
    rig = Rig(count=10_000)
    ui.frames(5, rig)
    assert 7 <= len(rig.drawn) <= 12  # 200 px of 28 px rows, and the clipper's margin
    total = 0
    for _ in range(30):
        ui.frame(rig)
        total += len(rig.drawn)
    assert total <= 30 * 12


def test_the_selection_anchor_is_never_clipped_away(ui: Sim) -> None:
    rig = Rig(count=10_000)
    ui.frames(3, rig)
    click_row(ui, rig, 1)
    ui.mouse_move(100.0, y(3))
    ui.wheel(dy=-40.0)  # far down the list
    ui.frames(5, rig)
    rows = {i for i, _ in rig.drawn}
    assert len([i for i in rows if i > 100]) >= 6  # the list is down in the rows
    assert 1 in rows  # and the range source, far above, is still submitted


def test_selecting_everything_in_ten_thousand_rows_is_one_request(ui: Sim) -> None:
    rig = Rig(count=10_000)
    ui.frames(3, rig)
    click_row(ui, rig, 1)
    ctrl(ui, rig)
    ui.tap(imgui.Key.a, rig)
    ui.frames(2, rig)
    assert len(rig.selection) == 10_000
    assert len(rig.drawn) <= 12


# -- the keyboard ------------------------------------------------------------------------------


def start(ui: Sim, rig: Rig, *, row: int = 3, how: str = "hovered") -> None:
    ui.frames(3, rig)
    click_row(ui, rig, row)
    if how == "hovered":
        ui.mouse_move(100.0, y(1))
    else:
        ui.mouse_move(*AWAY)
    ui.frames(3, rig)


def press(ui: Sim, rig: Rig, key: imgui.Key) -> None:
    ui.tap(key, rig, hold=2)
    ui.frames(2, rig)


@pytest.mark.parametrize("how", ["hovered", "focused"])
@pytest.mark.parametrize(
    ("key", "want"),
    [
        (imgui.Key.down_arrow, 4),
        (imgui.Key.up_arrow, 2),
        (imgui.Key.page_down, 3 + 6),  # a page: 7 visible rows less one
        (imgui.Key.page_up, 0),
        (imgui.Key.home, 0),
        (imgui.Key.end, 49),
    ],
)
def test_each_key_moves_the_selection(ui: Sim, key: imgui.Key, want: int, how: str) -> None:
    rig = Rig(count=50)
    start(ui, rig, how=how)
    press(ui, rig, key)
    assert rig.picked == [want]
    assert rig.selection.cursor == want and rig.selection.anchor == want


def test_it_stops_at_the_ends(ui: Sim) -> None:
    rig = Rig(count=5)
    start(ui, rig, row=0)
    press(ui, rig, imgui.Key.up_arrow)
    assert rig.picked == [0]
    press(ui, rig, imgui.Key.end)
    press(ui, rig, imgui.Key.down_arrow)
    assert rig.picked == [4]


def test_shift_extends_from_the_anchor_and_back(ui: Sim) -> None:
    rig = Rig(count=50)
    start(ui, rig, row=3)
    shift(ui, rig)
    for _ in range(3):
        press(ui, rig, imgui.Key.down_arrow)
    assert rig.picked == [3, 4, 5, 6]
    assert rig.selection.anchor == 3 and rig.selection.cursor == 6
    press(ui, rig, imgui.Key.up_arrow)
    assert rig.picked == [3, 4, 5]
    for _ in range(5):
        press(ui, rig, imgui.Key.up_arrow)
    assert rig.picked == [0, 1, 2, 3]  # past the anchor: the range flips with it
    shift(ui, rig, False)
    press(ui, rig, imgui.Key.down_arrow)
    assert rig.picked == [1]  # a plain key collapses to the cursor's neighbour


def test_single_select_ignores_shift_with_the_keys(ui: Sim) -> None:
    rig = Rig(count=50, single=True)
    start(ui, rig, row=3)
    shift(ui, rig)
    press(ui, rig, imgui.Key.down_arrow)
    press(ui, rig, imgui.Key.down_arrow)
    assert rig.picked == [5]  # it moved, and it did not extend
    press(ui, rig, imgui.Key.up_arrow)
    assert rig.picked == [4]
    press(ui, rig, imgui.Key.end)
    assert rig.picked == [49]
    press(ui, rig, imgui.Key.home)
    assert rig.picked == [0]


def test_shift_end_selects_down_to_the_last_row(ui: Sim) -> None:
    rig = Rig(count=30)
    start(ui, rig, row=2)
    shift(ui, rig)
    press(ui, rig, imgui.Key.end)
    assert rig.picked == list(range(2, 30))


def test_nothing_moves_when_the_list_is_neither_hovered_nor_focused(ui: Sim) -> None:
    rig = Rig(count=50)
    ui.frames(3, rig)
    click_row(ui, rig, 3)
    ui.mouse_move(*AWAY)
    ui.frames(2, rig)
    ui.click(AWAY, rig)  # the host window, away from the list: focus leaves it
    ui.frames(3, rig)
    press(ui, rig, imgui.Key.down_arrow)
    assert rig.picked == [3]


def test_the_first_key_with_nothing_selected_lands_on_an_end(ui: Sim) -> None:
    rig = Rig(count=20)
    ui.frames(3, rig)
    ui.mouse_move(100.0, y(1))
    ui.frames(3, rig)
    press(ui, rig, imgui.Key.down_arrow)
    assert rig.picked == [0]
    rig.selection.clear()
    rig.selection.cursor = None
    press(ui, rig, imgui.Key.up_arrow)
    assert rig.picked == [19]


def test_keys_can_be_switched_off(ui: Sim) -> None:
    rig = Rig(count=50, keys=False)
    start(ui, rig)
    press(ui, rig, imgui.Key.down_arrow)
    assert rig.picked == [3]


def test_keys_repeat_while_held(ui: Sim) -> None:
    rig = Rig(count=500)
    start(ui, rig, row=0)
    ui.tap(imgui.Key.down_arrow, rig, hold=60)
    ui.frames(2, rig)
    assert rig.picked[0] > 4


def test_the_keyboards_row_is_kept_in_view(ui: Sim) -> None:
    rig = Rig(count=500)
    start(ui, rig, row=0)
    for _ in range(12):  # past the 7 rows in view
        press(ui, rig, imgui.Key.down_arrow)
    row = rig.picked[0]
    assert row == 12
    assert row in {i for i, _ in rig.drawn}  # scrolled to: it is drawn
    press(ui, rig, imgui.Key.end)
    assert 499 in {i for i, _ in rig.drawn}
    press(ui, rig, imgui.Key.home)
    assert 0 in {i for i, _ in rig.drawn}
    assert min(i for i, _ in rig.drawn) == 0


def test_navigation_is_never_turned_on(ui: Sim) -> None:
    rig = Rig(count=50)
    start(ui, rig)
    for key in (imgui.Key.down_arrow, imgui.Key.page_down, imgui.Key.home, imgui.Key.end):
        press(ui, rig, key)
        assert ui.io.config_flags & NAV == 0
    click_row(ui, rig, 2)
    assert ui.io.config_flags & NAV == 0


# -- past the edge -----------------------------------------------------------------------------


def test_a_box_select_carried_past_the_edge_scrolls_the_list_once_per_frame(ui: Sim) -> None:
    rig = Rig(count=10_000)
    scrolls: list[float] = []
    rig.content = lambda i, selected: scrolls.append(imgui.get_scroll_y()) if i == 0 else None
    # row 0 is clipped once the list scrolls: read the scroll from whichever row is first drawn
    rig.content = lambda i, selected: scrolls.append(imgui.get_scroll_y())

    ui.frames(3, rig)
    ui.mouse_move(100.0, y(2))
    ui.frames(2, rig)
    ui.mouse_button(0, True)
    ui.frames(2, rig)
    ui.mouse_move(100.0, 8.0 + 200.0 + 60.0)  # 60 px under the list
    per_frame: list[float] = []
    for _ in range(14):
        scrolls.clear()
        ui.frame(rig)
        per_frame.append(scrolls[0])
    step = edge_scroll(268.0, 8.0, 208.0, FRAME_TIME)
    deltas = [b - a for a, b in zip(per_frame[-6:], per_frame[-5:], strict=False)]
    for d in deltas:
        assert d == pytest.approx(step, abs=1.5)  # Dear ImGui's, or ours: one of them, not both
    assert len(rig.selection) > 8  # and the box followed the scroll


def test_native_edge_scroll_can_be_given_back(ui: Sim) -> None:
    rig = Rig(count=10_000, native_edge_scroll=True)
    rig.content = lambda i, selected: scrolls.append(imgui.get_scroll_y())
    scrolls: list[float] = []
    ui.frames(3, rig)
    ui.mouse_move(100.0, y(2))
    ui.frames(2, rig)
    ui.mouse_button(0, True)
    ui.frames(2, rig)
    ui.mouse_move(100.0, 268.0)
    per_frame: list[float] = []
    for _ in range(14):
        scrolls.clear()
        ui.frame(rig)
        per_frame.append(scrolls[0])
    step = edge_scroll(268.0, 8.0, 208.0, FRAME_TIME)
    assert per_frame[-1] - per_frame[-2] > 2.0 * step  # Dear ImGui's own rule is the faster one


def test_a_range_by_mouse_then_by_keyboard_extends_from_the_same_anchor(ui: Sim) -> None:
    rig = Rig(count=50)
    ui.frames(3, rig)
    click_row(ui, rig, 5)
    shift(ui, rig)
    click_row(ui, rig, 3)
    assert rig.picked == [3, 4, 5] and rig.selection.anchor == 5 and rig.selection.cursor == 3
    ui.mouse_move(100.0, y(1))
    ui.frames(3, rig)
    press(ui, rig, imgui.Key.up_arrow)  # Shift is still held: one further from the anchor
    assert rig.picked == [2, 3, 4, 5]
    shift(ui, rig, False)


# -- defaults ----------------------------------------------------------------------------------


def test_the_defaults_are_named() -> None:
    assert dict(DEFAULTS) == {
        "ROW_HEIGHT_EMS": 1.75,
        "ROW_PADDING_X_EMS": 0.5,
        "ROW_EDGE_BAR_EMS": 0.1875,
    }


# -- after the keyboard, the mouse (fix-review2 a) ---------------------------------------------


def click_where_drawn(ui: Sim, rig: Rig, row: int) -> None:
    """Click row `row` wherever the list (scrolled by the keys) drew it last frame."""
    seen: dict[int, float] = {}
    rig.content = lambda i, selected: seen.__setitem__(i, float(imgui.get_cursor_screen_pos().y))
    ui.frame(rig)
    ui.click((100.0, seen[row] + 4.0), rig)
    ui.frames(2, rig)
    rig.content = lambda i, selected: imgui.text(f"Row {i}")


def test_a_shift_click_after_arrow_keys_ranges_from_where_the_keys_left_the_row(ui: Sim) -> None:
    rig = Rig(count=50)
    start(ui, rig, row=1)
    for _ in range(3):
        press(ui, rig, imgui.Key.down_arrow)
    assert rig.picked == [4]
    shift(ui, rig)
    click_where_drawn(ui, rig, 6)
    assert rig.picked == [4, 5, 6]


def test_a_shift_click_after_shift_arrows_ranges_from_the_same_anchor(ui: Sim) -> None:
    rig = Rig(count=50)
    start(ui, rig, row=2)
    shift(ui, rig)
    press(ui, rig, imgui.Key.down_arrow)
    press(ui, rig, imgui.Key.down_arrow)
    assert rig.picked == [2, 3, 4]
    click_where_drawn(ui, rig, 0)
    assert rig.picked == [0, 1, 2]


# -- an emptied list (fix-review2 b) -----------------------------------------------------------


def test_a_list_that_becomes_empty_drops_every_row_and_says_so(ui: Sim) -> None:
    rig = Rig(count=100)
    rig.selection.select(60)
    ui.frames(2, rig)
    assert rig.picked == [60]
    rig.count = 0
    ui.frame(rig)
    assert rig.picked == [] and rig.changes[-1] is True
    assert rig.selection.anchor is None and rig.selection.cursor is None
    ui.frame(rig)
    assert rig.changes[-1] is False


# -- row activation (round three, B1) ----------------------------------------------------------


def double_click_row(ui: Sim, rig: Rig, row: int) -> None:
    """Two clicks on one row, 3 frames apart (0.05 s, inside Dear ImGui's 0.3 s)."""
    ui.click((100.0, y(row)), rig)
    ui.click((100.0, y(row)), rig)
    ui.frames(2, rig)


def activating(**kw: Any) -> tuple[Rig, list[int]]:
    heard: list[int] = []
    return Rig(on_activate=heard.append, **kw), heard


def test_a_double_click_activates_the_row_under_the_pointer(ui: Sim) -> None:
    rig, heard = activating(count=50)
    ui.frames(3, rig)
    double_click_row(ui, rig, 3)
    assert heard == [3]
    assert rig.picked == [3]  # and the row is selected, as a click leaves it


def test_a_double_click_on_a_row_other_than_the_cursor_row_activates_that_row(ui: Sim) -> None:
    rig, heard = activating(count=50)
    ui.frames(3, rig)
    click_row(ui, rig, 1)
    double_click_row(ui, rig, 4)
    assert heard == [4]
    assert rig.picked == [4]


def test_a_single_click_does_not_activate(ui: Sim) -> None:
    rig, heard = activating(count=50)
    ui.frames(3, rig)
    click_row(ui, rig, 2)
    ui.frames(30, rig)  # and waiting does not turn it into one
    click_row(ui, rig, 5)
    assert heard == []


def test_a_double_click_does_not_break_ctrl_shift_or_box_select(ui: Sim) -> None:
    rig, heard = activating(count=50)
    ui.frames(3, rig)
    click_row(ui, rig, 2)
    ctrl(ui, rig)
    click_row(ui, rig, 4)
    assert rig.picked == [2, 4]
    ctrl(ui, rig, down=False)
    shift(ui, rig)
    click_row(ui, rig, 6)
    assert rig.picked == [4, 5, 6]
    shift(ui, rig, down=False)
    assert heard == []


def test_a_double_click_on_a_button_in_a_row_does_not_activate_the_row(ui: Sim) -> None:
    rig, heard = activating(count=20)
    pressed: list[int] = []

    def content(i: int, selected: bool) -> None:
        imgui.text(f"Row {i}")
        imgui.same_line(150.0)
        if imgui.small_button(f"b{i}"):
            pressed.append(i)

    rig.content = content
    ui.frames(3, rig)
    ui.click((160.0, y(2)), rig)
    ui.click((160.0, y(2)), rig)
    ui.frames(2, rig)
    assert pressed
    assert heard == []


def test_enter_activates_the_cursor_row(ui: Sim) -> None:
    rig, heard = activating(count=50)
    start(ui, rig, row=3)
    press(ui, rig, imgui.Key.enter)
    assert heard == [3]
    press(ui, rig, imgui.Key.down_arrow)
    press(ui, rig, imgui.Key.enter)
    assert heard == [3, 4]


def test_the_keypad_enter_activates_too(ui: Sim) -> None:
    rig, heard = activating(count=50)
    start(ui, rig, row=3)
    press(ui, rig, imgui.Key.keypad_enter)
    assert heard == [3]


def test_enter_is_one_activation_per_press_not_repeating(ui: Sim) -> None:
    rig, heard = activating(count=50)
    start(ui, rig, row=3)
    ui.tap(imgui.Key.enter, rig, hold=40)
    assert heard == [3]


def test_enter_with_nothing_selected_does_nothing(ui: Sim) -> None:
    rig, heard = activating(count=50)
    ui.frames(3, rig)
    ui.mouse_move(100.0, y(1))
    ui.frames(3, rig)
    press(ui, rig, imgui.Key.enter)
    assert heard == []


def test_enter_works_when_the_list_is_focused_and_not_hovered(ui: Sim) -> None:
    rig, heard = activating(count=50)
    start(ui, rig, row=3, how="focused")
    press(ui, rig, imgui.Key.enter)
    assert heard == [3]


def test_enter_does_nothing_when_the_list_is_neither_hovered_nor_focused(ui: Sim) -> None:
    rig, heard = activating(count=50)
    ui.frames(3, rig)
    click_row(ui, rig, 3)
    ui.click(AWAY, rig)
    ui.frames(3, rig)
    press(ui, rig, imgui.Key.enter)
    assert heard == []


def test_enter_does_not_activate_while_a_text_field_is_being_typed_in(ui: Sim) -> None:
    rig, heard = activating(count=50, size=(300.0, 150.0))
    text = [""]

    def body() -> None:
        imgui.set_next_item_width(200.0)
        _, text[0] = imgui.input_text("##field", text[0])
        rig()

    ui.frames(3, body)
    ui.click((100.0, 8.0 + 60.0), body)  # a row (the list sits under the field)
    ui.frames(2, body)
    assert rig.picked
    ui.click((50.0, 15.0), body)  # into the field
    ui.mouse_move(100.0, 8.0 + 100.0)  # the pointer back over the list
    ui.frames(3, body)
    assert ui.io.want_text_input
    ui.tap(imgui.Key.enter, body, hold=2)
    ui.frames(2, body)
    assert heard == []


def test_keys_false_turns_enter_off_and_leaves_the_double_click(ui: Sim) -> None:
    rig, heard = activating(count=50, keys=False)
    start(ui, rig, row=3)
    press(ui, rig, imgui.Key.enter)
    assert heard == []
    double_click_row(ui, rig, 3)
    assert heard == [3]


def test_without_a_callback_enter_and_double_click_are_harmless(ui: Sim) -> None:
    rig = Rig(count=50)
    start(ui, rig, row=3)
    press(ui, rig, imgui.Key.enter)
    double_click_row(ui, rig, 2)
    assert rig.picked == [2]


def test_activation_does_not_say_the_selection_changed(ui: Sim) -> None:
    rig, heard = activating(count=50)
    start(ui, rig, row=3)
    rig.changes.clear()
    press(ui, rig, imgui.Key.enter)
    assert heard == [3] and not any(rig.changes)


def test_activation_leaves_keyboard_navigation_off(ui: Sim) -> None:
    rig, _ = activating(count=50)
    start(ui, rig, row=3)
    press(ui, rig, imgui.Key.enter)
    assert ui.io.config_flags & NAV == 0


# -- a selection that follows ids (round three, B2) --------------------------------------------


def with_ids(count: int = 50, **kw: Any) -> Rig:
    """A list whose rows are named `r0`, `r1`, ...; `rig.kw["ids"]` is what the caller owns."""
    rig = Rig(count=count, **kw)
    rig.kw["ids"] = [f"r{i}" for i in range(count)]
    return rig


def set_ids(rig: Rig, ids: list[str]) -> None:
    rig.kw["ids"] = ids
    rig.count = len(ids)


def test_inserting_a_row_above_keeps_the_same_rows_selected(ui: Sim) -> None:
    rig = with_ids()
    ui.frames(3, rig)
    click_row(ui, rig, 3)
    ctrl(ui, rig)
    click_row(ui, rig, 5)
    ctrl(ui, rig, down=False)
    assert rig.selection.ids() == ["r3", "r5"]
    set_ids(rig, ["new", *rig.kw["ids"]])
    rig.changes.clear()
    ui.frame(rig)
    assert rig.picked == [4, 6]
    assert rig.selection.ids() == ["r3", "r5"]
    assert not any(rig.changes)  # the same items are selected: nothing to report
    assert (4, True) in rig.drawn and (3, False) in rig.drawn


def test_deleting_a_row_above_keeps_the_same_rows_selected(ui: Sim) -> None:
    rig = with_ids()
    ui.frames(3, rig)
    click_row(ui, rig, 5)
    set_ids(rig, rig.kw["ids"][2:])
    ui.frame(rig)
    assert rig.picked == [3] and rig.selection.ids() == ["r5"]


def test_deleting_a_selected_row_drops_only_that_row_and_says_so(ui: Sim) -> None:
    rig = with_ids()
    ui.frames(3, rig)
    click_row(ui, rig, 3)
    shift(ui, rig)
    click_row(ui, rig, 6)
    shift(ui, rig, down=False)
    assert rig.selection.ids() == ["r3", "r4", "r5", "r6"]
    ids = list(rig.kw["ids"])
    del ids[4]
    set_ids(rig, ids)
    ui.frame(rig)
    assert rig.selection.ids() == ["r3", "r5", "r6"]
    assert rig.changes[-1] is True
    ui.frame(rig)
    assert rig.changes[-1] is False


def test_the_anchor_and_the_cursor_follow_their_rows(ui: Sim) -> None:
    rig = with_ids()
    start(ui, rig, row=3)
    shift(ui, rig)
    press(ui, rig, imgui.Key.down_arrow)
    press(ui, rig, imgui.Key.down_arrow)
    assert (rig.selection.anchor, rig.selection.cursor) == (3, 5)
    set_ids(rig, ["a", "b", *rig.kw["ids"]])
    ui.frame(rig)
    assert (rig.selection.anchor, rig.selection.cursor) == (5, 7)
    assert rig.selection.ids() == ["r3", "r4", "r5"]


def test_a_deleted_anchor_or_cursor_is_forgotten(ui: Sim) -> None:
    rig = with_ids()
    start(ui, rig, row=3)
    set_ids(rig, [i for i in rig.kw["ids"] if i != "r3"])
    ui.frame(rig)
    assert rig.picked == []
    assert rig.selection.anchor is None and rig.selection.cursor is None


def test_the_keys_continue_from_the_cursor_after_an_insert(ui: Sim) -> None:
    rig = with_ids()
    start(ui, rig, row=3)
    set_ids(rig, ["x", "y", "z", *rig.kw["ids"]])
    ui.frames(2, rig)
    press(ui, rig, imgui.Key.down_arrow)
    assert rig.selection.ids() == ["r4"]
    press(ui, rig, imgui.Key.enter)  # (no callback: harmless)


def test_enter_after_an_insert_activates_the_row_it_was_on(ui: Sim) -> None:
    heard: list[int] = []
    rig = with_ids(on_activate=heard.append)
    start(ui, rig, row=3)
    set_ids(rig, ["x", "y", *rig.kw["ids"]])
    ui.frames(2, rig)
    press(ui, rig, imgui.Key.enter)
    assert heard == [5]
    assert rig.kw["ids"][heard[0]] == "r3"


def test_a_shift_click_after_an_insert_ranges_from_the_row_that_was_the_anchor(ui: Sim) -> None:
    rig = with_ids()
    start(ui, rig, row=3)  # anchor r3
    set_ids(rig, ["x", "y", *rig.kw["ids"]])  # now row 5
    ui.frames(2, rig)
    shift(ui, rig)
    click_where_drawn(ui, rig, 6)
    assert rig.selection.ids() == ["r3", "r4"]  # rows 5..6, not 3..6


def test_a_shift_click_after_a_delete_ranges_from_the_row_that_was_the_anchor(ui: Sim) -> None:
    rig = with_ids()
    start(ui, rig, row=5)
    set_ids(rig, rig.kw["ids"][3:])  # r5 is row 2
    ui.frames(2, rig)
    shift(ui, rig)
    click_where_drawn(ui, rig, 4)
    assert rig.selection.ids() == ["r5", "r6", "r7"]


def test_ctrl_a_and_escape_work_with_ids(ui: Sim) -> None:
    rig = with_ids(count=6)
    start(ui, rig, row=2)
    ctrl(ui, rig)
    press(ui, rig, imgui.Key.a)
    ctrl(ui, rig, down=False)
    assert rig.selection.ids() == [f"r{i}" for i in range(6)]
    set_ids(rig, ["new", *rig.kw["ids"]])
    ui.frame(rig)
    assert len(rig.selection) == 6 and 0 not in rig.selection
    press(ui, rig, imgui.Key.escape)
    assert rig.picked == []


def test_a_box_select_works_after_an_insert(ui: Sim) -> None:
    rig = with_ids()
    ui.frames(3, rig)
    click_row(ui, rig, 1)
    set_ids(rig, ["x", *rig.kw["ids"]])
    ui.frames(2, rig)
    ui.mouse_move(100.0, y(3))  # r2, which was not selected
    ui.frames(2, rig)
    ui.mouse_button(0, True)
    ui.frames(2, rig)
    for row in (4, 5):
        ui.mouse_move(100.0, y(row))
        ui.frames(2, rig)
    ui.mouse_button(0, False)
    ui.frames(2, rig)
    assert rig.selection.ids() == ["r2", "r3", "r4"]


def test_ids_are_adopted_by_a_selection_you_filled_by_index(ui: Sim) -> None:
    rig = with_ids(selection=Selection([2, 4]))
    ui.frames(2, rig)
    assert rig.selection.ids() == ["r2", "r4"] and rig.picked == [2, 4]


def test_without_ids_a_selection_is_still_indices() -> None:
    s = Selection([1, 3])
    assert s.ids() == [1, 3]


def test_ids_that_repeat_or_do_not_match_the_count_are_refused(ui: Sim) -> None:
    rig = with_ids(count=3)
    rig.kw["ids"] = ["a", "b", "a"]
    with pytest.raises(ValueError, match="repeat"):
        ui.frame(rig)


def test_ids_of_the_wrong_length_are_refused(ui: Sim) -> None:
    rig = with_ids(count=3)
    rig.kw["ids"] = ["a", "b"]
    with pytest.raises(ValueError, match="count"):
        ui.frame(rig)


def test_a_list_given_up_on_ids_goes_back_to_indices(ui: Sim) -> None:
    rig = with_ids()
    ui.frames(3, rig)
    click_row(ui, rig, 3)
    del rig.kw["ids"]
    ui.frames(2, rig)
    rig.count = 60
    ui.frame(rig)
    assert rig.picked == [3]


def test_a_ten_thousand_row_list_with_ids_stays_cheap_while_unchanged(ui: Sim) -> None:
    rig = with_ids(count=10_000)
    ui.frames(3, rig)
    assert len(rig.drawn) < 30
    snapshot = rig.selection._ids
    ui.frames(2, rig)
    assert rig.selection._ids is snapshot  # no rebuild when the ids did not change


# -- review fixes (round three, r3-fix-list) ---------------------------------------------------


def wheel_list(ui: Sim, rig: Rig, dy: float) -> None:
    ui.mouse_move(100.0, y(2))
    ui.frames(2, rig)
    ui.wheel(dy=dy)
    ui.frames(4, rig)


def test_a_range_source_clipped_away_by_a_wheel_still_ranges_after_an_insert(ui: Sim) -> None:
    rig = with_ids()
    start(ui, rig, row=2)
    for _ in range(3):
        press(ui, rig, imgui.Key.down_arrow)
    assert rig.selection.ids() == ["r5"] and rig.selection.anchor == 5
    wheel_list(ui, rig, -100.0)  # to the foot, the anchor kept in the clipper
    set_ids(rig, ["x", "y", "z", *rig.kw["ids"]])
    ui.frames(2, rig)
    assert rig.selection.anchor == 8
    assert 5 not in {i for i, _ in rig.drawn}  # new row 5 is no one's: it is clipped away
    wheel_list(ui, rig, 100.0)  # and back
    shift(ui, rig)
    click_where_drawn(ui, rig, 6)  # r3, in view at the top
    assert rig.selection.ids() == ["r3", "r4", "r5"]  # from the anchor r5, not just the click


@pytest.mark.parametrize("key", [imgui.Key.end, imgui.Key.page_down, imgui.Key.up_arrow])
def test_a_key_after_the_wheel_took_the_range_source_away_keeps_the_new_anchor(
    ui: Sim, key: imgui.Key
) -> None:
    # Predates round three (reproduced at 3b54529): the key writes the new anchor, and Dear
    # ImGui, finding the old range source (5) not submitted, wiped the write, so the next
    # Shift+click ranged from the row last clicked (2).
    rig = Rig(count=50)
    start(ui, rig, row=2)
    for _ in range(3):
        press(ui, rig, imgui.Key.down_arrow)
    wheel_list(ui, rig, -100.0)  # the list is at its foot, row 5 far above
    press(ui, rig, key)
    anchor = rig.selection.anchor
    assert anchor is not None and anchor != 2
    wheel_list(ui, rig, 100.0)
    shift(ui, rig)
    click_where_drawn(ui, rig, 3)
    low, high = sorted((anchor, 3))
    assert rig.picked == list(range(low, high + 1))


def clipped_rig(rig: Rig, push: float = 700.0) -> Callable[[], bool]:
    """The list drawn below the host window's foot, so its child is clipped (visible False)."""

    def draw() -> bool:
        imgui.dummy(imgui.ImVec2(0.0, push))
        return rig()

    return draw


def test_an_id_change_on_a_frame_the_list_is_clipped_is_still_reported(ui: Sim) -> None:
    rig = with_ids()
    ui.frames(3, rig)
    click_row(ui, rig, 3)
    shown = clipped_rig(rig)
    results = ui.frames(2, shown)
    assert not any(results) and rig.drawn == []  # clipped: nothing drawn
    ids = list(rig.kw["ids"])
    del ids[3]  # the selected item goes while the list is not in view
    set_ids(rig, ids)
    assert ui.frame(shown) is True
    assert rig.picked == []
    assert ui.frame(shown) is False


def test_the_range_source_is_written_when_the_list_is_next_in_view(ui: Sim) -> None:
    rig = with_ids()
    start(ui, rig, row=3)  # anchor r3
    shown = clipped_rig(rig)
    ui.frames(2, shown)
    set_ids(rig, ["x", "y", *rig.kw["ids"]])  # r3 is row 5, while the list is clipped
    ui.frames(3, shown)
    ui.frames(2, rig)  # in view again
    shift(ui, rig)
    click_where_drawn(ui, rig, 6)
    assert rig.selection.ids() == ["r3", "r4"]  # rows 5..6: from the anchor, not from row 3


# -- the app writing the selection in id mode (finding 4) --------------------------------------


def test_selecting_the_row_that_took_a_deleted_ones_place_by_index_works(ui: Sim) -> None:
    rig = with_ids()
    ui.frames(3, rig)
    click_row(ui, rig, 3)
    ids = list(rig.kw["ids"])
    del ids[3]
    set_ids(rig, ids)
    rig.selection.set_only(3)  # what the app means: the row now at 3 (r4)
    rig.changes.clear()
    ui.frame(rig)
    assert rig.selection.ids() == ["r4"] and rig.picked == [3]
    assert rig.changes == [False]  # the app's own write is not a change to report
    ui.frame(rig)
    assert rig.selection.ids() == ["r4"]


def test_selecting_the_row_just_appended_by_index_works(ui: Sim) -> None:
    rig = with_ids(count=5)
    ui.frames(3, rig)
    click_row(ui, rig, 1)
    set_ids(rig, [*rig.kw["ids"], "last"])
    rig.selection.set_only(5)
    ui.frame(rig)
    assert rig.selection.ids() == ["last"]
    ui.frame(rig)
    assert rig.selection.ids() == ["last"] and rig.picked == [5]


def test_an_untouched_selection_is_still_renumbered_by_id(ui: Sim) -> None:
    rig = with_ids()
    ui.frames(3, rig)
    click_row(ui, rig, 3)
    ui.frames(3, rig)  # the mouse's own writes are not the app's
    rig.count += 1
    set_ids(rig, ["x", *rig.kw["ids"]])
    ui.frame(rig)
    assert rig.selection.ids() == ["r3"] and rig.picked == [4]


def test_what_the_row_callback_writes_counts_as_the_apps(ui: Sim) -> None:
    rig = with_ids()
    ui.frames(3, rig)
    click_row(ui, rig, 3)
    once = [True]

    def content(i: int, selected: bool) -> None:
        if once and i == 0:  # the app deletes the selected row from inside the callback
            once.clear()
            ids = list(rig.kw["ids"])
            del ids[3]
            set_ids(rig, ids)
            rig.selection.set_only(3)

    rig.content = content
    ui.frames(2, rig)
    assert rig.selection.ids() == ["r4"]


def test_activating_a_row_may_delete_it_and_select_its_neighbour_by_index(ui: Sim) -> None:
    ids = [f"r{i}" for i in range(20)]
    rig = Rig(count=20, ids=ids)

    def activate(n: int) -> None:
        del ids[n]
        rig.count = len(ids)
        rig.selection.set_only(n)

    rig.kw["on_activate"] = activate
    ui.frames(3, rig)
    double_click_row(ui, rig, 3)
    ui.frames(2, rig)
    assert rig.selection.ids() == ["r4"]


def test_an_app_write_in_id_mode_keeps_the_range_source_in_step(ui: Sim) -> None:
    rig = with_ids()
    start(ui, rig, row=5)
    ids = list(rig.kw["ids"])
    del ids[0]
    set_ids(rig, ids)
    rig.selection.set_only(2)  # r3 (was row 3 before the delete)
    ui.frames(2, rig)
    shift(ui, rig)
    click_where_drawn(ui, rig, 4)
    assert rig.selection.ids() == ["r3", "r4", "r5"]


# -- Ctrl+double-click (finding 12) ------------------------------------------------------------


def test_a_ctrl_double_click_that_deselects_the_row_does_not_activate_it(ui: Sim) -> None:
    rig, heard = activating(count=50)
    ui.frames(3, rig)
    click_row(ui, rig, 2)
    ui.frames(30, rig)
    ctrl(ui, rig)
    double_click_row(ui, rig, 4)  # on, then off
    ctrl(ui, rig, down=False)
    assert rig.picked == [2]
    assert heard == []


def test_a_ctrl_double_click_that_leaves_the_row_selected_activates_it_on_the_release(
    ui: Sim,
) -> None:
    rig, heard = activating(count=50)
    ui.frames(3, rig)
    click_row(ui, rig, 4)
    ui.frames(30, rig)  # (a pause: the click above is not half of a double-click)
    ctrl(ui, rig)
    double_click_row(ui, rig, 4)  # off, then on again
    ctrl(ui, rig, down=False)
    assert rig.picked == [4]
    assert heard == [4]


# -- the cost claim (finding 9) ----------------------------------------------------------------


def test_unchanged_ids_are_not_copied_or_compared_every_frame(ui: Sim) -> None:
    class Counting(list[str]):
        passes = 0

        def __iter__(self) -> Iterator[str]:
            Counting.passes += 1
            return super().__iter__()

    ids = Counting(f"r{i}" for i in range(10_000))
    rig = Rig(count=10_000, ids=ids)
    ui.frames(3, rig)
    before = Counting.passes
    ui.frames(5, rig)
    assert Counting.passes == before  # a frame with the same list, untouched, walks no ids


def test_a_list_changed_in_place_is_still_noticed(ui: Sim) -> None:
    ids = [f"r{i}" for i in range(50)]
    rig = Rig(count=50, ids=ids)
    ui.frames(3, rig)
    click_row(ui, rig, 3)
    ids.insert(0, "x")  # the same list object, longer
    rig.count = len(ids)
    ui.frame(rig)
    assert rig.selection.ids() == ["r3"] and rig.picked == [4]
    ids[0], ids[1] = ids[1], ids[0]  # same length, same object, items moved
    ui.frame(rig)
    assert rig.picked == [4]  # (r3 did not move)


def test_an_in_place_swap_of_the_selected_row_is_followed(ui: Sim) -> None:
    ids = [f"r{i}" for i in range(50)]
    rig = Rig(count=50, ids=ids)
    ui.frames(3, rig)
    click_row(ui, rig, 3)
    ids[2], ids[3] = ids[3], ids[2]
    ui.frame(rig)
    assert rig.selection.ids() == ["r3"] and rig.picked == [2]


# -- the second review's fixes (r3-fix2-list) --------------------------------------------------


def drop_first(rig: Rig) -> None:
    ids = list(rig.kw["ids"])
    del ids[0]
    set_ids(rig, ids)


def test_retain_below_after_a_delete_does_not_stop_the_selection_following_its_id(
    ui: Sim,
) -> None:
    # The 0.1.0 idiom "the list got shorter": it is bookkeeping, not a statement of which rows
    # are selected, so the ids still renumber (r5 stays r5, now at 4).
    rig = with_ids()
    start(ui, rig, row=5)
    drop_first(rig)
    rig.selection.retain_below(len(rig.kw["ids"]))
    ui.frame(rig)
    assert rig.selection.ids() == ["r5"] and rig.picked == [4]
    assert rig.selection.anchor == 4 == rig.selection.cursor


def test_retain_below_that_forgets_the_cursor_does_not_count_as_a_write_either(ui: Sim) -> None:
    rig = with_ids(count=20, size=(300.0, 500.0))
    start(ui, rig, row=3)
    shift(ui, rig)
    press(ui, rig, imgui.Key.end)  # rows 3..19, the anchor 3, the cursor 19
    shift(ui, rig, down=False)
    assert rig.selection.cursor == 19 and rig.selection.anchor == 3
    drop_first(rig)
    rig.selection.retain_below(19)  # forgets the cursor (and row 19)
    ui.frame(rig)
    assert rig.selection.ids() == [f"r{i}" for i in range(3, 19)]
    assert rig.selection.anchor == 2 and rig.selection.cursor is None


def test_a_write_that_changes_nothing_still_says_which_rows_the_app_means(ui: Sim) -> None:
    # `set_only(5)` while 5 is the only row selected: a statement about the list as it is now,
    # so after an insert above it is the row now at 5, not the row that moved there from 4.
    rig = with_ids()
    start(ui, rig, row=5)
    set_ids(rig, ["x", *rig.kw["ids"]])
    rig.selection.set_only(5)
    ui.frame(rig)
    assert rig.picked == [5] and rig.selection.ids() == ["r4"]


def test_an_app_write_with_the_ids_unchanged_moves_the_range_source_in_id_mode(ui: Sim) -> None:
    rig = with_ids(size=(300.0, 500.0))
    start(ui, rig, row=3)
    rig.selection.set_only(10)  # the ids do not change
    ui.frames(2, rig)
    shift(ui, rig)
    click_where_drawn(ui, rig, 12)
    assert rig.picked == [10, 11, 12]  # from the app's anchor, not from the click at 3


def test_in_index_mode_an_app_write_still_does_not_move_dear_imguis_range_source(
    ui: Sim,
) -> None:
    # As at 3b54529 and 0.1.0: only the mouse and the keys move Dear ImGui's range source.
    rig = Rig(count=50, size=(300.0, 500.0))
    start(ui, rig, row=3)
    rig.selection.set_only(10)
    ui.frames(2, rig)
    shift(ui, rig)
    click_where_drawn(ui, rig, 12)
    assert rig.picked == list(range(3, 13))


def test_a_range_source_past_the_end_after_a_delete_keeps_the_renumbered_anchor(ui: Sim) -> None:
    rig = with_ids()
    start(ui, rig, row=2)
    press(ui, rig, imgui.Key.end)  # the cursor and the anchor on r49, the list focused
    assert rig.selection.ids() == ["r49"]
    drop_first(rig)  # r49 is row 48 and Dear ImGui's range source (49) is past the end
    ui.frames(3, rig)
    assert rig.selection.anchor == 48
    shift(ui, rig)
    click_where_drawn(ui, rig, 44)
    assert rig.picked == [44, 45, 46, 47, 48]


def test_in_index_mode_a_key_after_the_list_shrank_past_the_range_source_keeps_the_anchor(
    ui: Sim,
) -> None:
    rig = Rig(count=50)
    start(ui, rig, row=2)
    press(ui, rig, imgui.Key.end)  # anchor 49
    rig.count = 30  # Dear ImGui's range source (49) is now past the end
    ui.frames(2, rig)
    press(ui, rig, imgui.Key.up_arrow)
    anchor = rig.selection.anchor
    assert anchor is not None and anchor < 30
    shift(ui, rig)
    click_where_drawn(ui, rig, anchor - 2)
    assert rig.picked == [anchor - 2, anchor - 1, anchor]
