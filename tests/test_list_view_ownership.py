"""
`list_view` takes a turn on imscribe's selection ownership when the user selects rows.

imscribe's views answer Ctrl+C and Ctrl+A only while their selection is the current one
(`imscribe.ui.ownership.SELECTION_OWNERSHIP`, a counter a view takes a turn on). `list_view`
takes a turn on the frame the user acts on the list and leaves rows selected, so a text selection
made before stops answering. These tests use a stand-in for that earlier view: a turn taken on
the real counter, which `holds` says is current until someone else takes one.

Also: a frame with no user action takes nothing, Escape and a change made in code take nothing,
and where the module or its `take` is missing the call is a no-op.
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from types import ModuleType, SimpleNamespace

import pytest
from imgui_bundle import imgui
from imscribe.ui.ownership import SELECTION_OWNERSHIP

from harness import Sim
from imfeel import apply_style
from imfeel.listview import Selection, list_view
from imfeel.palette import PPTMSTR

ROW = 28.0  # 1.75 em at 16 px


def y(row: int) -> float:
    """Screen y of a point inside row `row` of a list whose area starts at y 8."""
    return 8.0 + ROW * row + 10.0


@pytest.fixture
def ui(sim: Sim) -> Iterator[Sim]:
    imgui.get_style().font_size_base = 16.0
    apply_style(PPTMSTR)
    yield sim


class Rig:
    def __init__(self, count: int = 50) -> None:
        self.count = count
        self.selection = Selection()

    def __call__(self) -> bool:
        return list_view(
            "L",
            self.count,
            lambda i, selected: imgui.text(f"Row {i}"),
            self.selection,
            (300.0, 200.0),
        )


def earlier_owner() -> int:
    """A view that took its turn before: the number it keeps."""
    return SELECTION_OWNERSHIP.take()


def settled(ui: Sim) -> Rig:
    rig = Rig()
    ui.frames(3, rig)
    return rig


def click(ui: Sim, rig: Rig, row: int) -> None:
    ui.click((100.0, y(row)), rig)
    ui.frames(2, rig)


def press(ui: Sim, rig: Rig, key: imgui.Key) -> None:
    ui.tap(key, rig, hold=2)
    ui.frames(2, rig)


def test_a_click_on_a_row_takes_the_turn(ui: Sim) -> None:
    rig = settled(ui)
    before = earlier_owner()
    assert SELECTION_OWNERSHIP.holds(before)
    click(ui, rig, 2)
    assert rig.selection.indices() == [2]
    assert not SELECTION_OWNERSHIP.holds(before)


def test_a_click_on_the_row_already_selected_takes_it_too(ui: Sim) -> None:
    rig = settled(ui)
    click(ui, rig, 2)
    before = earlier_owner()  # a text selection made since
    click(ui, rig, 2)
    assert rig.selection.indices() == [2]
    assert not SELECTION_OWNERSHIP.holds(before)


def test_a_frame_without_a_user_action_takes_nothing(ui: Sim) -> None:
    rig = settled(ui)
    click(ui, rig, 2)
    before = earlier_owner()  # a text selection made after the list's
    ui.frames(10, rig)
    ui.mouse_move(100.0, y(4))
    ui.frames(5, rig)
    assert rig.selection.indices() == [2]
    assert SELECTION_OWNERSHIP.holds(before)


def test_a_row_key_takes_the_turn(ui: Sim) -> None:
    rig = settled(ui)
    click(ui, rig, 2)
    ui.mouse_move(100.0, y(1))
    ui.frames(3, rig)
    before = earlier_owner()
    press(ui, rig, imgui.Key.down_arrow)
    assert rig.selection.indices() == [3]
    assert not SELECTION_OWNERSHIP.holds(before)


def test_ctrl_a_takes_the_turn(ui: Sim) -> None:
    rig = Rig(count=12)
    ui.frames(3, rig)
    click(ui, rig, 1)
    before = earlier_owner()
    ui.key(imgui.Key.left_ctrl, True)
    ui.key(imgui.Key.mod_ctrl, True)
    ui.frames(2, rig)
    press(ui, rig, imgui.Key.a)
    assert rig.selection.indices() == list(range(12))
    assert not SELECTION_OWNERSHIP.holds(before)


def test_escape_that_leaves_nothing_selected_takes_nothing(ui: Sim) -> None:
    rig = settled(ui)
    click(ui, rig, 2)
    before = earlier_owner()
    press(ui, rig, imgui.Key.escape)
    assert rig.selection.indices() == []
    assert SELECTION_OWNERSHIP.holds(before)


def test_a_change_made_in_code_takes_nothing(ui: Sim) -> None:
    rig = settled(ui)
    before = earlier_owner()
    rig.selection.set_only(5)
    ui.frames(3, rig)
    assert rig.selection.indices() == [5]
    assert SELECTION_OWNERSHIP.holds(before)


def test_without_the_ownership_module_it_is_a_no_op(
    ui: Sim, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = settled(ui)
    monkeypatch.setitem(sys.modules, "imscribe.ui.ownership", None)  # `import` now raises
    before = earlier_owner()
    click(ui, rig, 2)
    assert rig.selection.indices() == [2]
    assert SELECTION_OWNERSHIP.holds(before)


@pytest.mark.parametrize("missing", ["counter", "take"])
def test_without_the_counter_or_its_take_it_is_a_no_op(
    ui: Sim, monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    rig = settled(ui)
    stub = ModuleType("imscribe.ui.ownership")
    if missing == "take":
        stub.SELECTION_OWNERSHIP = SimpleNamespace(turn=0)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "imscribe.ui.ownership", stub)
    click(ui, rig, 2)  # no error, and the list works
    assert rig.selection.indices() == [2]
