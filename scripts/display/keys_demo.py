#!/usr/bin/env python3
"""
Display check: every page window of the **real demo**, docked, scrolls from the keyboard.

Runs `imfeel.demo.build_runner` as `python -m imfeel.demo` builds it (the demo's own pages, fonts
and style), and for each page in turn: focuses its window (`focus_window_at_next_frame`, which
also brings its tab forward, as the left dock stacks four pages), puts the pointer on the
window's own left margin (over no nested area), and presses PageDown, Down, End and Home through
`io.add_key_event`. Measured from `scroll_window()`'s own answer: the scroll position moved by
a page less a line / a line / to the foot / back to the top, and keyboard navigation stayed off.
A page whose content fits has nothing to scroll and is reported, not failed.

Run: scripts/with_display.sh .venv/bin/python scripts/display/keys_demo.py
"""

from __future__ import annotations

import sys
from collections.abc import Iterator

from _common import Driver, play, tap
from imgui_bundle import hello_imgui, imgui

from imfeel import scroll
from imfeel.demo import PAGES, AppState, build_runner

TOL = 1.5


def main() -> int:
    d = Driver()
    app = AppState()
    runner = build_runner(app, size=(1400, 900))

    # Measure each page window as scroll_window() answers for it.
    original = scroll._service

    def spy(area: scroll.ScrollArea, **kw: object) -> None:
        original(area, **kw)  # type: ignore[arg-type]
        window = imgui.internal.get_current_window()
        r = window.inner_rect
        d.state.setdefault(window.name, {}).update(
            {
                "y": area.scroll_y,
                "most": area.scroll_max_y,
                "line": float(imgui.get_text_line_height_with_spacing()),
                "height": float(r.max.y - r.min.y),
                "rect": _rect(window),
            }
        )

    scroll._service = spy

    def script(d: Driver) -> Iterator[int]:
        yield 30
        d.check(not d.nav_keyboard(), "keyboard navigation is off at the start")
        windows = hello_imgui.get_runner_params().docking_params.dockable_windows
        for page in PAGES:
            win = next(w for w in windows if w.label == page.title)
            win.focus_window_at_next_frame = True
            yield 10
            s = d.state.get(page.title)
            if s is None:
                d.check(False, f"{page.title}: the window was drawn")
                continue
            r = s["rect"]
            d.move(
                r[0] + 3.0, r[1] + r[3] / 2.0
            )  # the left margin: over the window, no nested area
            yield 8
            if s["most"] <= 0.0:
                d.note(f"{page.title}: nothing to scroll at this size (not checked)")
                continue
            line, pageh = s["line"], s["height"] - s["line"]
            most = s["most"]
            start = s["y"]
            for name, key, want in (
                ("PageDown", imgui.Key.page_down, min(start + pageh, most)),
                ("Down", imgui.Key.down_arrow, min(start + pageh + line, most)),
            ):
                yield from tap(d, key)
                d.check(
                    abs(s["y"] - want) <= TOL,
                    f"{page.title}: {name}",
                    f"{s['y']:.1f}, wanted {want:.1f} of {most:.0f}",
                )
            yield from tap(d, imgui.Key.end)
            d.check(
                abs(s["y"] - most) <= TOL, f"{page.title}: End goes to the foot", f"{s['y']:.0f}"
            )
            yield from tap(d, imgui.Key.home)
            d.check(s["y"] == 0.0, f"{page.title}: Home goes to the top", f"{s['y']:.0f}")
        d.check(not d.nav_keyboard(), "keyboard navigation off at the end")

    try:
        return play(runner, d, script)
    finally:
        scroll._service = original


def _rect(window: imgui.internal.Window) -> tuple[float, float, float, float]:
    return (
        float(window.pos.x),
        float(window.pos.y),
        float(window.size.x),
        float(window.size.y),
    )


if __name__ == "__main__":
    sys.exit(main())
