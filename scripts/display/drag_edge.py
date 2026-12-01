#!/usr/bin/env python3
"""
Display check: a drag carried past a pane's edge scrolls it, at the rule's rate, once a frame.

A real hello_imgui window with two docked panes: a plain pane that ends in `scroll_window()`,
and a pane whose body is a real imscribe `TypesetView` inside a `scroll_area` (imscribe 0.2.0's
view never scrolls on a drag; a later one scrolls from inside the view by the same rule, and the
area then defers, so the distance is the same either way). The left button is pressed inside each
pane's text and the pointer carried below its bottom edge and held there. Measured:

- the pane scrolled down by the sum of `edge_scroll(pointer, top, bottom, delta_time)` over the
  frames the button was held (within 20 percent, plus a frame's step), so it is the rule's rate
  and not twice it;
- a press that began in the other pane does not scroll this one;
- released, it stops;
- keyboard navigation was off the whole time.

Run: scripts/with_display.sh .venv/bin/python scripts/display/drag_edge.py
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from typing import Any

from _common import Driver, Rect, drive, inner
from imgui_bundle import imgui

from imfeel import SCROLL_WINDOW_FLAGS, edge_scroll, scroll_area, scroll_window

_view: dict[str, Any] = {}

TOLERANCE_FRACTION = 0.03
TOLERANCE_PX = 8.0
"""
How far the measured scroll may differ from the sum of the rule's per-frame asks: 3 percent and
8 px, under a frame's step at the top speed (about 12 px). Measured in 7 runs, the plain window
and the area both land within 5 px of the rule (about 1 percent); the allowance is the frame the
button goes down on and the one it comes up on. It was 20 percent plus 25 px, and the area read
11 percent over, which was this check measuring from the pane's edges and not the area's own.
"""


def _track(d: Driver, title: str, y: float, edges: Rect | None = None) -> None:
    """
    Called inside a pane after it scrolled: sum what the rule asks while the script tracks.

    `edges` is the rectangle whose top and bottom the rule measures from: the window's own inner
    rectangle, or, for a `scroll_area`, the area's (a child inside the pane, not the pane).
    """
    s = d.state[title]
    s["y"] = y
    if s.get("tracking") and imgui.is_mouse_down(imgui.MouseButton_.left):
        r = edges or inner(s)
        s["expected"] = s.get("expected", 0.0) + edge_scroll(
            float(imgui.get_mouse_pos().y), r.y, r.bottom, float(imgui.get_io().delta_time)
        )


def window_pane(d: Driver) -> None:
    for i in range(300):
        imgui.text(f"window row {i}")
    _track(d, "Window", scroll_window().scroll_y)


def doc_pane(d: Driver) -> None:
    from imscribe import TypesetView, parse_markdown

    from imfeel.fonts import imscribe_palette, imscribe_theme
    from imfeel.palette import PPTMSTR

    if "view" not in _view:
        theme, palette = imscribe_theme(), imscribe_palette(PPTMSTR)
        text = "\n\n".join(f"Paragraph {i}: lorem ipsum dolor sit amet." for i in range(400))
        _view["view"] = TypesetView(parse_markdown(text, theme), theme=theme, palette=palette)
        _view["palette"] = palette
    with scroll_area("doc") as area:
        _view["view"].draw(palette=_view["palette"])
        # The area is a child window inside the pane: the rule measures from the child's edges.
        edges = inner({})
    _track(d, "Doc", area.scroll_y, edges)


def script(d: Driver) -> Iterator[int]:
    yield 40
    d.check(not d.nav_keyboard(), "keyboard navigation is off at the start")
    for title in ("Window", "Doc"):
        s = d.state[title]
        r = d.rect(title)
        d.move(r.x + 60.0, r.y + 90.0)  # on the text, near the top
        yield 6
        d.button(True)
        yield 3
        s.update(tracking=True, expected=0.0)
        start = s["y"]
        d.move(r.x + 60.0, r.bottom + 60.0)  # below the pane's bottom edge
        yield 40
        d.button(False)
        s["tracking"] = False
        yield 4
        moved, want = s["y"] - start, s["expected"]
        d.check(
            want > 200.0 and abs(moved - want) <= TOLERANCE_FRACTION * want + TOLERANCE_PX,
            f"{title}: a drag below the edge scrolls at the rule's rate",
            f"scrolled {moved:.0f} px, the rule asked {want:.0f}",
        )
        held = s["y"]
        yield 20
        d.check(s["y"] == held, f"{title}: it stops when the button is released")
        yield 6

    # A press that began in the other pane carries no scroll here.
    win = d.state["Window"]
    before = win["y"]
    other = d.rect("Doc")
    mine = d.rect("Window")
    d.move(other.x + 60.0, other.y + 90.0)
    yield 6
    d.button(True)
    yield 3
    d.move(mine.cx, mine.bottom + 60.0)
    yield 30
    d.button(False)
    yield 4
    d.check(win["y"] == before, "a press that began in the other pane does not scroll this one")
    d.check(not d.nav_keyboard(), "keyboard navigation off at the end")


if __name__ == "__main__":
    sys.exit(
        drive(
            [("Window", window_pane), ("Doc", doc_pane)],
            script,
            flags=SCROLL_WINDOW_FLAGS,
            fonts=True,
        )
    )
