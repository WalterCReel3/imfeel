#!/usr/bin/env python3
"""
Display check: keys in a **nested `scroll_area`** inside a `scroll_window` pane.

A real hello_imgui window; its pane holds, top to bottom, a long `scroll_area`, a short one
(nothing to scroll) and a lot of text, and ends in `scroll_window()`. Keys are injected through
`io.add_key_event`. Measured, in pixels:

- the pointer over the long area: PageDown scrolls the area and leaves the window where it was
  (a nested area keeps its keys while it can scroll);
- the pointer over the short area: PageDown scrolls the window and not the area (an area with
  nothing to scroll hands its keys on);
- the pointer over the window's own text: PageDown scrolls the window, not the areas;
- keyboard navigation was off the whole time.

Run: scripts/with_display.sh .venv/bin/python scripts/display/keys_nested.py
"""

from __future__ import annotations

import sys
from collections.abc import Iterator

from _common import Driver, drive, inner, tap
from imgui_bundle import imgui

from imfeel import SCROLL_WINDOW_FLAGS, scroll_area, scroll_window

TOL = 1.5


def pane(d: Driver) -> None:
    s = d.state["Pane"]
    imgui.text("window text above the areas")
    with scroll_area("long", (0.0, 120.0), border=True) as long_area:
        for i in range(80):
            imgui.text(f"long area row {i}")
    s["long_rect"] = _item_rect()
    with scroll_area("short", (0.0, 60.0), border=True) as short_area:
        imgui.text("fits")
    s["short_rect"] = _item_rect()
    for i in range(150):
        imgui.text(f"window row {i}")
    area = scroll_window()
    s.update(
        window=area.scroll_y,
        # a child scrolled out of view is clipped and measures nothing: keep the last reading
        inner=long_area.scroll_y if long_area.visible else s.get("inner", 0.0),
        short=short_area.scroll_y,
        short_max=short_area.scroll_max_y,
        page=inner(s).h - float(imgui.get_text_line_height_with_spacing()),
    )


def _item_rect() -> tuple[float, float]:
    """The centre of the last item (a child), in screen coordinates."""
    lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
    return float((lo.x + hi.x) / 2.0), float((lo.y + hi.y) / 2.0)


def other(d: Driver) -> None:
    imgui.text("the other pane")


def script(d: Driver) -> Iterator[int]:
    yield 40
    s = d.state["Pane"]
    d.check(not d.nav_keyboard(), "keyboard navigation is off at the start")
    d.check(s["short_max"] == 0.0, "the short area has nothing to scroll")

    # -- over the long area ---------------------------------------------------------------
    d.move(*s["long_rect"])
    yield 8
    win0, in0 = s["window"], s["inner"]
    yield from tap(d, imgui.Key.page_down)
    d.check(
        s["inner"] > in0 + 20.0,
        "long nested area: PageDown scrolls it",
        f"{in0:.0f} -> {s['inner']:.0f}",
    )
    d.check(s["window"] == win0, "long nested area: the window did not move", f"{s['window']:.0f}")

    # -- over the short area --------------------------------------------------------------
    d.move(*s["short_rect"])
    yield 8
    win0, in0 = s["window"], s["inner"]
    yield from tap(d, imgui.Key.page_down)
    d.check(
        s["window"] > win0 + 20.0,
        "short nested area: PageDown reaches the window",
        f"{win0:.0f} -> {s['window']:.0f}",
    )
    d.check(s["short"] == 0.0, "short nested area: it did not scroll")
    d.check(
        s["inner"] == in0,
        "short nested area: the long one did not either",
        f"{in0:.0f} -> {s['inner']:.0f}",
    )

    # -- over the window's own text -------------------------------------------------------
    r = d.rect("Pane")
    d.move(r.right - 80.0, r.bottom - 60.0)  # well below the areas, clear of the scrollbar
    yield 8
    win0, in0 = s["window"], s["inner"]
    yield from tap(d, imgui.Key.page_down)
    d.check(s["window"] > win0 + 20.0, "window text: PageDown scrolls the window")
    d.check(s["inner"] == in0, "window text: the long area did not")
    d.check(not d.nav_keyboard(), "keyboard navigation off at the end")


if __name__ == "__main__":
    sys.exit(drive([("Pane", pane), ("Other", other)], script, flags=SCROLL_WINDOW_FLAGS))
