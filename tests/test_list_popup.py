"""
A popup open above a `list_view`: its row keys, Enter and double-click are the popup's.

`scroll_area` guards its wheel, press and keys with `scroll._popup_above` (round three,
`tests/test_scroll_popup.py`). `list_view` draws inside a `scroll_area` but routes its own keys
(Up/Down/PageUp/PageDown/Home/End and Enter) through `shortcuts.shortcut(hovered=wheels_here())`,
and `wheels_here()` is true over a popup opened from the list (Dear ImGui's popup hierarchy
treats the popup as a child of its opener). So this file drives the keys with each thing that
can be drawn over a list, opened from one of its rows:

- a combo's list, a context menu and a modal: popups that take input, so the list beneath does
  not move its cursor and does not activate, wherever the pointer is;
- a tooltip: **not** a popup that takes input (it is not on Dear ImGui's open-popup stack), so
  the list still answers its keys under one.

Each test selects a row, opens the thing, puts the pointer over it or beside it (still over the
list), presses Down and Enter, and reads the selection and what `on_activate` heard. Every test
also checks the same keys do work with nothing open, and once the popup is closed.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from imgui_bundle import imgui

from harness import Sim
from imfeel import apply_style, extras, values
from imfeel.listview import Selection, list_view
from imfeel.palette import PPTMSTR

ROW = 28.0  # 1.75 em at 16 px
RIGHT = int(imgui.MouseButton_.right.value)
BESIDE = (285.0, 8.0 + ROW * 5 + 10.0)  # over the list, clear of every popup below
SELECTED = 3

POPUPS = ["combo", "context_menu", "modal"]
KINDS = [*POPUPS, "tooltip", "none"]


def y(row: int, *, into: float = 10.0) -> float:
    return 8.0 + ROW * row + into


@pytest.fixture
def ui(sim: Sim) -> Iterator[Sim]:
    imgui.get_style().font_size_base = 16.0
    apply_style(PPTMSTR)
    yield sim


class Rig:
    """A list of rows, one `kind` of thing drawn from row 0, what was activated."""

    def __init__(self, kind: str, count: int = 50) -> None:
        self.kind = kind
        self.count = count
        self.selection = Selection()
        self.heard: list[int] = []
        self.at = SELECTED  # the row the cursor is on once the thing is open
        self.rect: tuple[float, float, float, float] | None = None
        self.combo = 0
        self.ask = False
        self.dismiss = False
        self.open = False
        self.combo_at = (0.0, 0.0)

    def __call__(self) -> bool:
        return list_view(
            "L",
            self.count,
            self.row,
            self.selection,
            (300.0, 200.0),
            on_activate=self.heard.append,
        )

    def row(self, index: int, selected: bool) -> None:
        imgui.text(f"Row {index}")
        if index == 0:
            getattr(self, f"_{self.kind}")()
            if self.dismiss:
                self.dismiss = False
                imgui.internal.close_popup_to_level(0, True)

    # -- what each kind draws, from inside the list's window ---------------------------------

    def _none(self) -> None:
        pass

    def _tooltip(self) -> None:
        if self.ask and imgui.is_window_hovered(imgui.HoveredFlags_.child_windows.value):
            imgui.set_tooltip("a tip")

    def _combo(self) -> None:
        imgui.same_line(100.0)
        imgui.set_next_item_width(120.0)
        _, self.combo = values.combo("pick", self.combo, [f"item {i}" for i in range(5)])
        lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
        self.combo_at = (float(lo.x + hi.x) / 2, float(lo.y + hi.y) / 2)
        self.open = bool(imgui.is_popup_open("", imgui.PopupFlags_.any_popup_id.value))
        if self.open:
            self.rect = float(lo.x), float(hi.y) + 4.0, 120.0, 60.0

    def _context_menu(self) -> None:
        if extras.begin_context_menu("ctx"):
            imgui.text("a menu item")
            imgui.text("another one")
            self._remember()
            imgui.end_popup()
        self.open = bool(imgui.is_popup_open("", imgui.PopupFlags_.any_popup_id.value))

    def _modal(self) -> None:
        if self.ask:
            self.ask = False
            imgui.open_popup("dialog")
        shown, _ = imgui.begin_popup_modal("dialog", None, imgui.WindowFlags_.always_auto_resize)
        if shown:
            imgui.text("a modal dialog")
            self._remember()
            imgui.end_popup()
        self.open = bool(imgui.is_popup_open("", imgui.PopupFlags_.any_popup_id.value))

    def _remember(self) -> None:
        pos, size = imgui.get_window_pos(), imgui.get_window_size()
        self.rect = float(pos.x), float(pos.y), float(size.x), float(size.y)

    @property
    def picked(self) -> list[int]:
        return self.selection.indices()


def opened(ui: Sim, kind: str) -> Rig:
    """A list with row `SELECTED` the cursor, and `kind` open over it (or not: none, tooltip)."""
    rig = Rig(kind)
    ui.frames(3, rig)
    ui.click((150.0, y(SELECTED)), rig)
    ui.frames(2, rig)
    assert rig.picked == [SELECTED]
    assert rig.heard == []
    if kind == "combo":
        ui.click(rig.combo_at, rig)
        ui.frames(3, rig)
    elif kind == "context_menu":
        ui.mouse_move(60.0, y(1))
        ui.frame(rig)
        ui.mouse_button(RIGHT, True)
        ui.frame(rig)
        ui.mouse_button(RIGHT, False)
        ui.frames(3, rig)
    elif kind == "modal":
        rig.ask = True
        ui.frames(3, rig)
    elif kind == "tooltip":
        rig.ask = True
        ui.mouse_move(150.0, y(1))
        ui.frames(3, rig)
    if kind in POPUPS:
        assert rig.open, f"the {kind} did not open"
        # a right-click on a row selects it, as it does without a popup: the cursor is there now
        assert rig.selection.cursor is not None
        rig.at = rig.selection.cursor
        assert imgui.get_current_context().open_popup_stack.size() == 1
    if kind == "tooltip":
        assert imgui.get_current_context().open_popup_stack.size() == 0
        assert any(w.name.startswith("##Tooltip") for w in imgui.get_current_context().windows)
    return rig


def point(rig: Rig, where: str) -> tuple[float, float]:
    """Over the thing (centre of its window) or beside it (over the list, clear of it)."""
    if where == "beside":
        return BESIDE
    assert rig.rect is not None
    x, y0, w, h = rig.rect
    return x + w / 2, y0 + h / 2


def put_pointer(ui: Sim, rig: Rig, kind: str, where: str) -> None:
    if kind in ("none", "tooltip"):
        ui.mouse_move(150.0, y(1))
    else:
        ui.mouse_move(*point(rig, where))
    ui.frames(2, rig)


def press(ui: Sim, rig: Rig, key: imgui.Key) -> None:
    ui.tap(key, rig, hold=2)
    ui.frames(2, rig)


def reaches_the_list(kind: str) -> bool:
    """Whether the list is expected to answer: nothing above it, or only a tooltip."""
    return kind not in POPUPS


@pytest.mark.parametrize("where", ["over", "beside"])
@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("key", [imgui.Key.down_arrow, imgui.Key.page_down, imgui.Key.end])
def test_a_row_key_belongs_to_a_popup_and_passes_through_a_tooltip(
    ui: Sim, kind: str, where: str, key: imgui.Key
) -> None:
    rig = opened(ui, kind)
    put_pointer(ui, rig, kind, where)
    press(ui, rig, key)
    if reaches_the_list(kind):
        assert rig.picked != [rig.at], f"{key.name} under a {kind} did not reach the list"
    else:
        assert rig.picked == [rig.at], f"{key.name} over a {kind} ({where}) moved the list"
        assert rig.selection.cursor == rig.at
        assert rig.open, f"{key.name} closed the {kind}"
    assert rig.heard == []


@pytest.mark.parametrize("where", ["over", "beside"])
@pytest.mark.parametrize("kind", KINDS)
def test_enter_belongs_to_a_popup_and_passes_through_a_tooltip(
    ui: Sim, kind: str, where: str
) -> None:
    rig = opened(ui, kind)
    put_pointer(ui, rig, kind, where)
    press(ui, rig, imgui.Key.enter)
    press(ui, rig, imgui.Key.keypad_enter)
    if reaches_the_list(kind):
        assert rig.heard == [rig.at, rig.at], f"Enter under a {kind} did not reach the list"
    else:
        assert rig.heard == [], f"Enter over a {kind} ({where}) activated a row"
    assert rig.picked == [rig.at]


@pytest.mark.parametrize("kind", ["combo", "context_menu"])
def test_a_double_click_on_a_popup_over_a_row_does_not_activate_that_row(
    ui: Sim, kind: str
) -> None:
    rig = opened(ui, kind)
    x, y0 = point(rig, "over")
    ui.click((x, y0), rig)
    if rig.open:  # a click on a menu's text is not an item: it stays open for the second one
        ui.click((x, y0), rig)
    ui.frames(2, rig)
    assert rig.heard == []


@pytest.mark.parametrize("kind", POPUPS)
def test_the_list_answers_again_once_the_popup_is_closed(ui: Sim, kind: str) -> None:
    rig = opened(ui, kind)
    put_pointer(ui, rig, kind, "over")
    press(ui, rig, imgui.Key.down_arrow)
    press(ui, rig, imgui.Key.enter)
    assert rig.picked == [rig.at] and rig.heard == []
    ui.mouse_move(150.0, y(1))
    rig.dismiss = True
    ui.frames(3, rig)
    assert imgui.get_current_context().open_popup_stack.size() == 0
    press(ui, rig, imgui.Key.down_arrow)
    assert rig.picked == [rig.at + 1]
    press(ui, rig, imgui.Key.enter)
    assert rig.heard == [rig.at + 1]


@pytest.mark.parametrize("key", [imgui.Key.down_arrow, imgui.Key.end, imgui.Key.enter])
def test_with_no_popup_the_same_keys_act(ui: Sim, key: imgui.Key) -> None:
    """The control for every test above: this rig, nothing opened, the same keys."""
    rig = opened(ui, "none")
    ui.mouse_move(150.0, y(1))
    ui.frames(2, rig)
    press(ui, rig, key)
    if key is imgui.Key.enter:
        assert rig.heard == [SELECTED]
    else:
        assert rig.picked != [SELECTED]


def test_the_popup_guard_is_used_not_the_hover(ui: Sim) -> None:
    """A combo opened from a row is over the list for `wheels_here`, which is the gap."""
    from imfeel import scroll as sc

    seen: dict[str, Any] = {}
    rig = opened(ui, "combo")
    ui.mouse_move(*point(rig, "over"))
    original = rig.row

    def spy(index: int, selected: bool) -> None:
        original(index, selected)
        if index == 0:
            seen["here"] = sc.wheels_here()
            seen["above"] = sc._popup_above()

    rig.row = spy  # type: ignore[method-assign]
    ui.frames(3, rig)
    assert seen == {"here": True, "above": True}
