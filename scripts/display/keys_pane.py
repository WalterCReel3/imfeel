#!/usr/bin/env python3
"""
Display check: arrows, Page and Home/End scroll a **docked pane** that calls `scroll_window()`.

A real hello_imgui window with two docked panes. The left one is a long list ending in
`scroll_window()`; the right one is a second pane, for the focus and the pointer to be somewhere
else. Keys are injected through `io.add_key_event`, as a backend sends them. Measured, in pixels:

- the pointer over the pane: Down is one text line, PageDown the visible height less a line, End
  the foot, Up/PageUp/Home back;
- the pointer in the other pane (and the click that focused it): no key moves the left one;
- the pane focused with the pointer over the other pane (which has nothing to scroll, so it
  does not claim the keys): the keys still scroll the focused one;
- keyboard navigation was off the whole time.

Run: scripts/with_display.sh .venv/bin/python scripts/display/keys_pane.py
"""

from __future__ import annotations

import sys
from collections.abc import Iterator

from _common import Driver, click, drive, inner, tap
from imgui_bundle import imgui

from imfeel import SCROLL_WINDOW_FLAGS, scroll_window

TOL = 1.5


def long_pane(d: Driver) -> None:
    for i in range(150):
        imgui.text(f"row {i}")
    area = scroll_window()
    r = inner(d.state["Pane"])
    d.state["Pane"].update(
        y=area.scroll_y,
        most=area.scroll_max_y,
        line=float(imgui.get_text_line_height_with_spacing()),
        page=r.h,
    )


def other_pane(d: Driver) -> None:
    imgui.text("the other pane")
    scroll_window()


def script(d: Driver) -> Iterator[int]:
    yield 40  # docking settles
    s = d.state["Pane"]
    d.check(not d.nav_keyboard(), "keyboard navigation is off at the start")
    d.check(s["most"] > 500.0, "the pane has something to scroll", f"max {s['most']:.0f}")
    line, page = s["line"], s["page"] - s["line"]

    # -- hovered ----------------------------------------------------------------------------
    d.move(*d.centre("Pane"))
    yield 8
    most = s["most"]

    def clamp(y: float) -> float:
        return float(min(max(y, 0.0), most))

    for name, key, step in (
        ("Down", imgui.Key.down_arrow, line),
        ("PageDown", imgui.Key.page_down, page),
        ("PageUp", imgui.Key.page_up, -page),
        ("Up", imgui.Key.up_arrow, -line),
    ):
        before = s["y"]
        yield from tap(d, key)
        want = clamp(before + step)
        d.check(
            abs(s["y"] - want) <= TOL,
            f"hovered: {name}",
            f"{before:.1f} -> {s['y']:.1f}, wanted {want:.1f}",
        )
    yield from tap(d, imgui.Key.end)
    d.check(abs(s["y"] - s["most"]) <= TOL, "hovered: End goes to the foot", f"{s['y']:.1f}")
    yield from tap(d, imgui.Key.page_up)
    yield from tap(d, imgui.Key.home)
    d.check(s["y"] == 0.0, "hovered: Home goes to the top", f"{s['y']:.1f}")
    d.check(not d.nav_keyboard(), "keyboard navigation still off after the keys")

    # -- neither hovered nor focused --------------------------------------------------------
    yield from tap(d, imgui.Key.page_down)  # somewhere to be, not clamped
    yield from click(d, *d.centre("Other"))  # focus and pointer both move to the other pane
    yield 8
    before = s["y"]
    for key in (imgui.Key.page_down, imgui.Key.down_arrow, imgui.Key.end, imgui.Key.home):
        yield from tap(d, key)
    d.check(s["y"] == before, "neither hovered nor focused: no key moves it", f"{s['y']:.1f}")

    # -- focused; the pointer over the other pane, which has nothing to scroll ---------------
    yield from click(d, *d.centre("Pane"))
    d.move(*d.centre("Other"))
    yield 8
    before = s["y"]
    yield from tap(d, imgui.Key.end)
    d.check(
        s["y"] > before and abs(s["y"] - s["most"]) <= TOL,
        "focused, pointer over a pane with nothing to scroll: End goes to the foot",
        f"{before:.1f} -> {s['y']:.1f}",
    )
    d.check(not d.nav_keyboard(), "keyboard navigation off at the end")


if __name__ == "__main__":
    sys.exit(
        drive(
            [("Pane", long_pane), ("Other", other_pane)],
            script,
            flags=SCROLL_WINDOW_FLAGS,
        )
    )
