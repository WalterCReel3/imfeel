#!/usr/bin/env python3
"""
Display check: find across the demo's document, on the real runner, with a real pointer and
typed characters.

Runs `imfeel.demo.build_runner` showing only the "imscribe find" window. Through `io`, as a
backend sends them: the pointer moves onto the needle field and clicks it, the characters of a
needle arrive (`add_input_characters_utf8`), then the pointer clicks Next and Previous. Measured
from the page's own state (`FindState`), not from pixels:

- typing "the" finds more than one match and the view draws a mark for each (Finder.marks);
- each Next moves the current Match, and stepping through the matches scrolls the document's
  scroll_area (the match is brought into view by `scroll_to`): its scroll position changed;
- Previous steps back to the match before;
- the view's texts are the ones the FindIndex was built from (the marks line up);
- keyboard navigation was off the whole time.

Run: scripts/with_display.sh .venv/bin/python scripts/display/find.py
"""

from __future__ import annotations

import sys
from collections.abc import Iterator

from _common import Driver, click, play
from imgui_bundle import imgui

from imfeel.demo import AppState, build_runner

NEEDLE = "the"


def centre(rect: tuple[float, float, float, float]) -> tuple[float, float]:
    x0, y0, x1, y1 = rect
    return (x0 + x1) / 2.0, (y0 + y1) / 2.0


def main() -> int:
    d = Driver()
    app = AppState()
    runner = build_runner(app, size=(1300, 900), window="find")

    def script(d: Driver) -> Iterator[int]:
        yield 40
        s = app.pages.get("find")
        d.check(s is not None, "the find page was drawn")
        if s is None:
            return
        d.check(not d.nav_keyboard(), "keyboard navigation is off at the start")
        d.check(s.aligned, "the view's texts are the ones the FindIndex was built from")
        top = s.area_y
        yield from click(d, *centre(s.rects["needle"]))
        imgui.get_io().add_input_characters_utf8(NEEDLE)
        yield 8
        d.check(s.needle == NEEDLE, "the needle was typed into the field", repr(s.needle))
        marks = len(s.finder.marks())
        d.check(s.found >= 3, f"{NEEDLE!r} is found more than once", f"{s.found} matches")
        d.check(marks >= 3, "the view has a mark for the matches", f"{marks} marks")
        seen = [s.finder.match]
        ys = [s.area_y]
        for _ in range(min(s.found, 12)):
            yield from click(d, *centre(s.rects["next"]))
            yield 6
            seen.append(s.finder.match)
            ys.append(s.area_y)
        moved = sum(1 for a, b in zip(seen, seen[1:], strict=False) if a != b)
        d.check(moved >= 3, "each Next moves the current match", f"{moved} moves")
        d.check(
            max(ys) > top + 50.0,
            "stepping through the matches scrolled the document",
            f"scroll_y {top:.0f} -> max {max(ys):.0f}",
        )
        here = s.finder.match
        yield from click(d, *centre(s.rects["previous"]))
        yield 6
        d.check(s.finder.match != here, "Previous steps back", f"{here} -> {s.finder.match}")
        d.check(not d.nav_keyboard(), "keyboard navigation off at the end")

    return play(runner, d, script)


if __name__ == "__main__":
    sys.exit(main())
