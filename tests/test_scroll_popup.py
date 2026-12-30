"""
A popup open above a scroll area: the wheel and the keys are the popup's, not the area's.

Round two guarded the keys (`scroll._popup_above`) and tested that with a combo only; the
wheel was never guarded, so an upward wheel over an open popup could take a follow-tail area
off its foot. This file drives the guard, keys and wheel both, with each kind of thing that
can be drawn over an area:

- a combo's list, a context menu (`extras.begin_context_menu` and `begin_popup_context_window`)
  and a modal: popups that take input, so the area beneath claims neither the wheel nor the keys;
- a tooltip: **not** a popup that takes input (it is not on Dear ImGui's open-popup stack and
  cannot be pointed at), so the wheel and the keys still reach the area under it. A tooltip must
  not make a pane stop scrolling, and the guard must not count one.

Each test starts with a follow-tail area at its foot, opens the thing, and puts the pointer
either over it or beside it (still over the area). A control without a popup, in the same rig,
shows the same input does leave the foot when nothing is above.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from imgui_bundle import imgui

from harness import Sim
from imfeel import apply_style, extras, values
from imfeel import scroll as sc
from imfeel.palette import PPTMSTR
from imfeel.scroll import ScrollArea, scroll_area

INSIDE = (50.0, 100.0)  # the area is at (8, 8) .. (308, 158)
BESIDE = (290.0, 30.0)  # inside the area, clear of every popup below
RIGHT = int(imgui.MouseButton_.right.value)

POPUPS = ["combo", "context_menu", "context_window", "modal"]
KINDS = [*POPUPS, "tooltip", "none"]


@pytest.fixture
def ui(sim: Sim) -> Iterator[Sim]:
    imgui.get_style().font_size_base = 16.0
    apply_style(PPTMSTR)
    yield sim


class Rig:
    """A following area, and one `kind` of thing drawn over it. `seen` is what the thing reports."""

    def __init__(self, kind: str) -> None:
        self.kind = kind
        self.rows = 60
        self.tail = 0
        self.areas: list[ScrollArea] = []
        self.seen: dict[str, Any] = {"rect": None, "open": False, "i": 0, "ask": False}
        self.combo_rect = (0.0, 0.0, 0.0, 0.0)

    def __call__(self) -> None:
        with scroll_area("A", (300.0, 150.0), follow_tail=True) as area:
            for i in range(self.rows):
                imgui.text(f"row {i}")
            getattr(self, f"_{self.kind}")()
            self.seen["above"] = sc._popup_above()
            # Content that arrives *below* the thing drawn over the area, so it stays in view
            # (a combo carried out of view closes) while a pin that failed would show.
            for i in range(self.tail):
                imgui.text(f"new {i}")
            if self.seen.pop("dismiss", False):
                imgui.internal.close_popup_to_level(0, True)
        self.areas.append(area)

    # -- what each kind draws, from inside the area's window ---------------------------------

    def _none(self) -> None:
        pass

    def _ghost(self) -> None:
        """Opens a popup id once and never begins it (an ID-scope slip)."""
        if self.seen["ask"]:
            self.seen["ask"] = False
            imgui.open_popup("ghost")

    def _tooltip(self) -> None:
        if self.seen["ask"] and imgui.is_window_hovered(imgui.HoveredFlags_.child_windows.value):
            imgui.set_tooltip("a tip")

    def _combo(self) -> None:
        imgui.set_next_item_width(120.0)
        _, self.seen["i"] = values.combo("pick", self.seen["i"], [f"item {i}" for i in range(5)])
        lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
        self.combo_rect = (float(lo.x), float(lo.y), float(hi.x), float(hi.y))
        self.seen["open"] = bool(imgui.is_popup_open("", imgui.PopupFlags_.any_popup_id.value))
        if self.seen["open"]:
            self.seen["rect"] = self.combo_rect[0], self.combo_rect[3] + 4, 120.0, 60.0

    def _menu(self, begun: bool) -> None:
        if begun:
            imgui.text("a menu item")
            imgui.text("another one")
            pos, size = imgui.get_window_pos(), imgui.get_window_size()
            self.seen["rect"] = float(pos.x), float(pos.y), float(size.x), float(size.y)
            imgui.end_popup()
        self.seen["open"] = bool(imgui.is_popup_open("", imgui.PopupFlags_.any_popup_id.value))

    def _context_menu(self) -> None:
        self._menu(extras.begin_context_menu("ctx"))

    def _context_window(self) -> None:
        self._menu(imgui.begin_popup_context_window("ctxw"))

    def _modal(self) -> None:
        if self.seen["ask"]:
            self.seen["ask"] = False
            imgui.open_popup("dialog")
        shown, _ = imgui.begin_popup_modal("dialog", None, imgui.WindowFlags_.always_auto_resize)
        if shown:
            imgui.text("a modal dialog")
            pos, size = imgui.get_window_pos(), imgui.get_window_size()
            self.seen["rect"] = float(pos.x), float(pos.y), float(size.x), float(size.y)
            imgui.end_popup()
        self.seen["open"] = bool(imgui.is_popup_open("", imgui.PopupFlags_.any_popup_id.value))

    # -- reading it ------------------------------------------------------------------------

    @property
    def last(self) -> ScrollArea:
        return self.areas[-1]

    @property
    def y(self) -> float:
        return self.last.scroll_y

    def grow(self, ui: Sim, frames: int, per_frame: int = 1) -> None:
        for _ in range(frames):
            self.tail += per_frame
            ui.frame(self)


def opened(ui: Sim, kind: str) -> Rig:
    """A following area at its foot with `kind` open over it (or not: `none`, `tooltip`)."""
    rig = Rig(kind)
    ui.mouse_move(*INSIDE)
    ui.frames(6, rig)
    rig.grow(ui, 4)
    ui.frames(3, rig)
    assert rig.last.following and rig.y == pytest.approx(rig.last.scroll_max_y, abs=1.0)
    if kind == "combo":
        x0, y0, x1, y1 = rig.combo_rect
        ui.click(((x0 + x1) / 2, (y0 + y1) / 2), rig)
        ui.frames(3, rig)
    elif kind in ("context_menu", "context_window"):
        ui.mouse_button(RIGHT, True)
        ui.frame(rig)
        ui.mouse_button(RIGHT, False)
        ui.frames(3, rig)
    elif kind == "modal":
        rig.seen["ask"] = True
        ui.frames(3, rig)
    elif kind == "tooltip":
        rig.seen["ask"] = True
        ui.mouse_move(INSIDE[0] + 1.0, INSIDE[1])  # a tooltip is drawn for a pointer at rest
        ui.frames(3, rig)
    if kind in POPUPS:
        assert rig.seen["open"], f"the {kind} did not open"
        assert imgui.get_current_context().open_popup_stack.size() == 1
    if kind == "tooltip":
        assert imgui.get_current_context().open_popup_stack.size() == 0
        assert any(w.name.startswith("##Tooltip") for w in _windows()), "no tooltip on show"
    return rig


def _windows() -> list[Any]:
    return list(imgui.get_current_context().windows)


def point(rig: Rig, where: str) -> tuple[float, float]:
    """Over the thing (centre of its window) or beside it (over the area, clear of it)."""
    if where == "beside":
        return BESIDE
    x, y, w, h = rig.seen["rect"]
    return x + w / 2, y + h / 2


def reaches_the_area(kind: str) -> bool:
    """Whether the area is expected to answer: nothing above it, or only a tooltip."""
    return kind not in POPUPS


@pytest.mark.parametrize("where", ["over", "beside"])
@pytest.mark.parametrize("kind", KINDS)
def test_an_upward_wheel_over_a_popup_does_not_take_the_area_off_its_foot(
    ui: Sim, kind: str, where: str
) -> None:
    rig = opened(ui, kind)
    if kind in ("none", "tooltip"):
        ui.mouse_move(*INSIDE)
    else:
        ui.mouse_move(*point(rig, where))
    ui.frames(2, rig)
    n = len(rig.areas)
    ui.wheel(dy=3.0)
    rig.grow(ui, 1)  # content arrives as the wheel does: a follow that ended is not pinned back
    ui.frames(3, rig)
    foot = rig.last.scroll_max_y
    if reaches_the_area(kind):
        # nothing above (or only a tooltip): the wheel is the area's, and it leaves the foot
        assert not rig.last.following, f"a wheel under a {kind} did not reach the area"
        assert rig.y < foot - 20.0
    else:
        # on no frame at all, not only the last: a re-engage at the foot would hide a one-frame loss
        assert all(a.following for a in rig.areas[n:]), f"a wheel over a {kind} ({where}) ended it"
        assert rig.y == pytest.approx(foot, abs=1.0)
    if kind in POPUPS and (kind, where) != ("combo", "beside"):
        assert rig.seen["open"], f"the wheel closed the {kind}"
    # Not asserted for a combo with the pointer beside its list: Dear ImGui itself scrolls the
    # window under a non-modal popup by the wheel step, which carries the combo out of view and
    # closes it (the mechanism of round two's popup bug). That is its wheel, not this area's:
    # what is asserted above is that the area's follow state and foot are not touched by it.


@pytest.mark.parametrize("where", ["over", "beside"])
@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("key", [imgui.Key.page_up, imgui.Key.up_arrow, imgui.Key.home])
def test_keys_belong_to_a_popup_and_pass_through_a_tooltip(
    ui: Sim, kind: str, where: str, key: imgui.Key
) -> None:
    rig = opened(ui, kind)
    if kind in ("none", "tooltip"):
        ui.mouse_move(*INSIDE)
    else:
        ui.mouse_move(*point(rig, where))
    ui.frames(2, rig)
    n = len(rig.areas)
    ui.tap(key, rig, hold=2)
    rig.grow(ui, 1)
    ui.frames(3, rig)
    foot = rig.last.scroll_max_y
    if reaches_the_area(kind):
        assert not rig.last.following, f"{key.name} under a {kind} did not reach the area"
        assert rig.y < foot - 5.0
    else:
        assert all(a.following for a in rig.areas[n:]), f"{key.name} over a {kind} ({where})"
        assert rig.y == pytest.approx(foot, abs=1.0)
        assert rig.seen["open"], f"{key.name} closed the {kind}"


@pytest.mark.parametrize("kind", ["combo", "context_menu", "modal"])
def test_the_area_answers_again_once_the_popup_is_closed(ui: Sim, kind: str) -> None:
    rig = opened(ui, kind)
    ui.mouse_move(*INSIDE)
    rig.seen["dismiss"] = True
    ui.frames(3, rig)
    assert imgui.get_current_context().open_popup_stack.size() == 0
    ui.wheel(dy=3.0)
    rig.grow(ui, 6)
    assert not rig.last.following
    assert rig.y < rig.last.scroll_max_y - 20.0


@pytest.mark.parametrize("kind", POPUPS)
def test_the_popup_guard_is_true_inside_the_area_only_while_a_popup_is_open(
    ui: Sim, kind: str
) -> None:
    rig = opened(ui, kind)
    assert rig.seen["above"] is True
    rig.seen["dismiss"] = True
    ui.frames(3, rig)
    assert rig.seen["above"] is False


@pytest.mark.parametrize("kind", ["tooltip", "none"])
def test_a_tooltip_is_not_a_popup_above_the_area(ui: Sim, kind: str) -> None:
    rig = opened(ui, kind)
    ui.frames(2, rig)
    assert rig.seen["above"] is False


# -- the press that starts a drag past the edge --------------------------------------------------


@pytest.mark.parametrize("kind", ["context_menu", "context_window"])
def test_a_press_on_a_popup_does_not_start_a_drag_scroll_of_the_area_beneath(
    ui: Sim, kind: str
) -> None:
    """The edge press is recorded only when the pointer is over the area itself (`over`)."""
    # Put the area off its foot first, so a downward drag has somewhere to go.
    rig = Rig(kind)
    ui.mouse_move(*INSIDE)
    ui.frames(6, rig)
    ui.wheel(dy=3.0)
    ui.frames(3, rig)
    off = rig.y
    assert off < rig.last.scroll_max_y - 20.0
    ui.mouse_button(RIGHT, True)
    ui.frame(rig)
    ui.mouse_button(RIGHT, False)
    ui.frames(3, rig)
    assert rig.seen["open"]
    ui.mouse_move(*point(rig, "over"))
    ui.frames(2, rig)
    held = rig.y
    ui.mouse_button(0, True)
    ui.frame(rig)
    ui.mouse_move(50.0, 400.0)
    for _ in range(8):
        ui.frame(rig)
    assert rig.y == pytest.approx(held, abs=0.5), "a press on a popup dragged the area"
    assert off >= 0.0


def test_the_raw_follow_tail_function_keeps_the_foot_under_a_popup(ui: Sim) -> None:
    """The standalone `follow_tail()` takes the same guard: a wheel over a popup is not its own."""
    flags: list[bool] = []
    following = [True]
    menu: dict[str, Any] = {"rect": None}

    def body() -> None:
        imgui.begin_child("log", imgui.ImVec2(300.0, 150.0), imgui.ChildFlags_.borders)
        for i in range(60):
            imgui.text(f"row {i}")
        if extras.begin_context_menu("ctx"):
            imgui.text("a menu item")
            pos, size = imgui.get_window_pos(), imgui.get_window_size()
            menu["rect"] = float(pos.x + size.x / 2), float(pos.y + size.y / 2)
            imgui.end_popup()
        following[0] = sc.follow_tail(following[0])
        flags.append(following[0])
        imgui.end_child()

    ui.mouse_move(*INSIDE)
    ui.frames(5, body)
    ui.mouse_button(RIGHT, True)
    ui.frame(body)
    ui.mouse_button(RIGHT, False)
    ui.frames(3, body)
    assert menu["rect"] is not None and following[0]
    ui.mouse_move(*menu["rect"])
    ui.frames(2, body)
    n = len(flags)
    ui.wheel(dy=3.0)
    ui.frames(3, body)
    assert all(flags[n:]), "a wheel over a context menu ended the raw follow_tail"


# -- a press beside a popup, and a popup nobody begins -------------------------------------------


@pytest.mark.parametrize("kind", ["context_menu", "context_window"])
def test_a_press_beside_a_popup_is_not_recorded_so_a_drag_below_does_not_scroll(
    ui: Sim, kind: str
) -> None:
    """
    A press over the area but clear of an open popup is not the area's either: Dear ImGui's
    `is_window_hovered` is already false for the area while a popup has the focus, so
    `_service` never records the press and the drag below scrolls nothing. (The press also
    closes the popup, at the end of the frame.) What `no_popup_hierarchy` adds is the press
    *on* the popup, tested above.
    """
    rig = Rig(kind)
    ui.mouse_move(*INSIDE)
    ui.frames(6, rig)
    ui.wheel(dy=3.0)
    ui.frames(3, rig)
    off = rig.y
    assert off < rig.last.scroll_max_y - 20.0
    ui.mouse_button(RIGHT, True)
    ui.frame(rig)
    ui.mouse_button(RIGHT, False)
    ui.frames(3, rig)
    assert rig.seen["open"]
    ui.mouse_move(*point(rig, "beside"))
    ui.frames(2, rig)
    held = rig.y
    ui.mouse_button(0, True)
    ui.frame(rig)
    ui.mouse_move(50.0, 400.0)
    for _ in range(8):
        ui.frame(rig)
    assert rig.y == pytest.approx(held, abs=0.5), "a press beside a popup dragged the area"


def test_a_popup_opened_and_never_begun_does_not_silence_the_area_for_good(ui: Sim) -> None:
    """
    An app that calls `open_popup` for an id it never begins (an ID-scope slip) leaves an entry on
    Dear ImGui's popup stack with no window. `_popup_above` reads that as "opened this frame" and
    must not keep reading it: the keys, the wheel and the follow must work again after a frame.
    """
    rig = Rig("ghost")
    ui.mouse_move(*INSIDE)
    ui.frames(6, rig)
    rig.grow(ui, 4)
    ui.frames(3, rig)
    assert rig.last.following
    rig.seen["ask"] = True
    ui.frames(6, rig)
    stack = imgui.get_current_context().open_popup_stack
    # Whatever Dear ImGui did with the entry, the area is not blocked by it.
    assert rig.seen["above"] is False, f"popup stack size {stack.size()}"
    ui.wheel(dy=3.0)
    ui.frames(3, rig)
    assert not rig.last.following
