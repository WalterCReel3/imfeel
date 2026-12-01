#!/usr/bin/env python3
"""
Display check: a popup open over a `scroll_window()` pane owns the keys; the pane beneath scrolls
and closes nothing.

A real hello_imgui window with two docked panes. The left one holds `values.combo` ahead of a long
list and ends in `scroll_window()`. Keys are injected through `io.add_key_event`, as a backend
sends them. Measured, in pixels:

- the combo clicked open, the pointer over its popup list (the hovered window is the popup):
  PageDown, Down and End leave the pane at 0, and the popup is still open after each;
- the same with the pointer over the pane's own rows beside the popup;
- the popup closed (a click in the other pane), the pointer back over the pane: PageDown scrolls
  it again, so the popup guard does not outlive the popup;
- keyboard navigation was off the whole time.

Run: scripts/with_display.sh .venv/bin/python scripts/display/popup_keys.py
"""

from __future__ import annotations

import sys
from collections.abc import Iterator

from _common import Driver, click, drive, tap
from imgui_bundle import imgui

from imfeel import SCROLL_WINDOW_FLAGS, scroll_window, values

ITEMS = [f"item {i}" for i in range(5)]


def long_pane(d: Driver) -> None:
    s = d.state["Pane"]
    imgui.set_next_item_width(160.0)
    _, s["pick"] = values.combo("pick", s.get("pick", 0), ITEMS)
    lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
    s["combo"] = (float(lo.x), float(lo.y), float(hi.x), float(hi.y))
    s["popup"] = bool(imgui.is_popup_open("", imgui.PopupFlags_.any_popup_id.value))
    for i in range(150):
        imgui.text(f"row {i}")
    area = scroll_window()
    s["y"] = area.scroll_y
    hovered = imgui.get_current_context().hovered_window
    s["hovered"] = "" if hovered is None else str(hovered.name)


def other_pane(d: Driver) -> None:
    imgui.text("the other pane")
    scroll_window()


def script(d: Driver) -> Iterator[int]:
    yield 40  # docking settles
    s = d.state["Pane"]
    d.check(not d.nav_keyboard(), "keyboard navigation is off at the start")
    x0, y0, x1, y1 = s["combo"]
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    d.check(s["y"] == 0.0 and not s["popup"], "the pane starts at the top, no popup open")

    for where, point in (
        ("over the popup list", (cx, y1 + 30.0)),
        ("over the pane's rows beside the popup", (x1 + 40.0, y1 + 30.0)),
    ):
        yield from click(d, cx, cy)
        d.check(s["popup"], f"{where}: the click opened the combo's popup")
        d.move(*point)
        yield 8
        if where.startswith("over the popup"):
            d.check(
                s["hovered"].startswith("##Combo"),
                "the pointer is over the popup",
                f"hovered window {s['hovered']!r}",
            )
        for name, key in (
            ("PageDown", imgui.Key.page_down),
            ("Down", imgui.Key.down_arrow),
            ("End", imgui.Key.end),
        ):
            yield from tap(d, key)
            d.check(
                s["y"] == 0.0 and s["popup"],
                f"popup open, {where}: {name} leaves the pane and the popup alone",
                f"scroll {s['y']:.1f}, popup open {s['popup']}",
            )
        # close it for the next round: a click in the other pane
        yield from click(d, *d.centre("Other"))
        yield 6
        d.check(not s["popup"], "a click elsewhere closed the popup")

    d.move(*d.centre("Pane"))
    yield 8
    yield from tap(d, imgui.Key.page_down)
    d.check(
        s["y"] > 100.0, "popup closed: PageDown scrolls the pane again", f"scroll {s['y']:.1f}"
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
