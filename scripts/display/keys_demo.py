#!/usr/bin/env python3
"""
Display check: every page window of the **real demo**, docked, scrolls from the keyboard.

Runs `imfeel.demo.build_runner` as `python -m imfeel.demo` builds it (the demo's own pages, fonts
and style), and for each page in turn: focuses its window (`focus_window_at_next_frame`, which
also brings its tab forward, as the left dock stacks four pages), puts the pointer on the
window's own left margin (over no nested area), and presses Down, Home, PageDown, Home, End and
Home through `io.add_key_event`, each from where it must move (a short window reaches its foot on
PageDown alone, so Down and End are never pressed after it). Measured from `scroll_window()`'s own
answer: the scroll position moved by a line / a page less a line / to the foot / back to the top,
and keyboard navigation stayed off.

**Nothing is reported as checked that was not.** The run is small (`SIZE`, short on purpose) so
every page has something to scroll. A page window whose content still fits is *not checked*: the
check prints "N checked, M not checked", and exits non-zero unless that page is listed in
`NOT_CHECKED` with the reason it cannot be (none are, now). A *key* is counted as checked only if
the window had to move for it (its start was more than `TOL` from where it should end); otherwise
it is reported "NOT checked" for that page and fails the run. Per-key totals are printed, and they
say what each press did and not only whether it could be judged: "N judged" (the key had to move),
"P passed", "F FAILED (pages)" and "U NOT checked (pages)". A failing run therefore shows its
failure on the key's own line. End is pressed again while the foot grows under it, and the growth
is stated.

The `List` page also gets the check a window scroll cannot give: keyboard **row movement** in the
10,000-row `list_view` itself (click a row, then Down, PageDown, End, Home, Shift+Down), read off
the page's own `Selection`.

Run: scripts/with_display.sh .venv/bin/python scripts/display/keys_demo.py
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterator
from typing import Any

import _common
from _common import Driver, click, play, tap
from imgui_bundle import hello_imgui, imgui

from imfeel import listview, scroll
from imfeel.demo import PAGES, AppState, build_runner

TOL = 1.5
_common.MAX_FRAMES = 2600  # twelve pages, four keys each, and the list: more than the default
SIZE = (1400, 420)
"""Short, so that the small pages (Links, Shortcuts, imscribe stream, imscribe find) overflow."""
KEYS = ("Down", "PageDown", "Home", "End")
"""Counted per key. Home is pressed twice a page (back to the top after Down and after PageDown)."""
NOT_CHECKED: dict[str, str] = {}
"""Page title -> why its window cannot be checked. A page not here and not checked fails the run."""


def main() -> int:
    d = Driver()
    app = AppState()
    runner = build_runner(app, size=SIZE)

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

    # The List page's rows, as the list_view draws them: the screen position of the first row in
    # view, noted from inside the row callback, so the check can click on a real row.
    original_list_view = listview.list_view

    def spy_list_view(ident: str, count: int, row: Callable[[int, bool], None], *a: Any, **kw: Any):  # type: ignore[no-untyped-def]
        def noting(index: int, selected: bool) -> None:
            rows = d.state.setdefault("list rows", {})
            if rows.get("frame") != d.frame:
                pos = imgui.get_cursor_screen_pos()
                rows.update(
                    {"frame": d.frame, "index": index, "x": float(pos.x), "y": float(pos.y)}
                )
            row(index, selected)

        return original_list_view(ident, count, noting, *a, **kw)

    listview.list_view = spy_list_view  # type: ignore[assignment]

    checked: list[str] = []
    unchecked: list[str] = []
    tally = Tally()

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
                unchecked.append(page.title)
                reason = NOT_CHECKED.get(page.title)
                d.check(
                    reason is not None,
                    f"{page.title}: has something to scroll at {SIZE[0]}x{SIZE[1]}",
                    reason or "nothing to scroll, so its keys were NOT checked",
                )
                continue
            checked.append(page.title)
            # Each key starts where it must move, and Home puts the window back on top for the
            # next one: on a short window PageDown alone reaches the foot, so a Down or End pressed
            # after it would pass whether or not the key did anything.
            yield from press(
                d,
                s,
                page.title,
                tally,
                "Down",
                imgui.Key.down_arrow,
                lambda y, w: min(y + w["line"], w["most"]),
            )
            yield from press(d, s, page.title, tally, "Home", imgui.Key.home, lambda y, w: 0.0)
            yield from press(
                d,
                s,
                page.title,
                tally,
                "PageDown",
                imgui.Key.page_down,
                lambda y, w: min(y + w["height"] - w["line"], w["most"]),
            )
            yield from press(d, s, page.title, tally, "Home", imgui.Key.home, lambda y, w: 0.0)
            # A page whose layout follows the scroll position (the Scroll area page sizes a nested
            # area from what is left below it; the imscribe document lays out lazily) grows once it
            # is scrolled, so End is pressed again until the foot stops growing. The growth is
            # stated, and the last press is the one judged against the foot as it then stands.
            feet = [s["most"]]
            for _ in range(6):
                yield from press(
                    d, s, page.title, tally, "End", imgui.Key.end, lambda y, w: w["most"]
                )
                if s["most"] <= feet[-1] + TOL:
                    break
                feet.append(s["most"])
            if len(feet) > 1:
                d.note(
                    f"{page.title}: the foot grew under End, "
                    + " -> ".join(f"{f:.0f}" for f in feet)
                    + f" over {len(feet)} presses"
                )
            d.check(
                s["most"] <= feet[-1] + TOL,
                f"{page.title}: the foot stopped growing",
                f"{feet[-1]:.0f}, now {s['most']:.0f}",
            )
            yield from tap(d, imgui.Key.home)
            d.check(s["y"] == 0.0, f"{page.title}: back at the top", f"{s['y']:.0f}")
            if page.key == "list":
                yield from list_rows(d, app, s, tally)
        d.check(not d.nav_keyboard(), "keyboard navigation off at the end")
        d.note(
            f"{len(checked)} page windows checked, {len(unchecked)} not checked"
            + (f" ({', '.join(unchecked)})" if unchecked else "")
        )
        for k in KEYS:
            d.note(tally.line(k))

    try:
        return play(runner, d, script)
    finally:
        scroll._service = original
        listview.list_view = original_list_view


class Tally:
    """
    Per key: the presses that were judged (the window had to move for them), how many of those
    passed and on which pages one failed, and the pages where a press could not be judged.
    "Judged" is not "passed": the tally line carries both, so a failing run cannot read as clean.
    """

    def __init__(self) -> None:
        self.checked: dict[str, int] = {k: 0 for k in KEYS}
        self.passed: dict[str, int] = {k: 0 for k in KEYS}
        self.failed: dict[str, list[str]] = {k: [] for k in KEYS}
        self.unchecked: dict[str, list[str]] = {k: [] for k in KEYS}

    def line(self, key: str) -> str:
        failed, missed = self.failed[key], self.unchecked[key]
        verdict = "FAILED" if failed or missed else "all passed"
        return (
            f"{key}: {self.checked[key]} judged, {self.passed[key]} passed, "
            f"{len(failed)} FAILED"
            + (f" ({', '.join(failed)})" if failed else "")
            + f", {len(missed)} NOT checked"
            + (f" ({', '.join(missed)})" if missed else "")
            + f"  [{verdict}]"
        )


def press(
    d: Driver,
    window: dict[str, Any],
    page: str,
    tally: Tally,
    name: str,
    key: imgui.Key,
    want_of: Callable[[float, dict[str, Any]], float],
) -> Iterator[int]:
    """One key from where the window stands, counted as checked only if it had to move."""
    start = window["y"]
    want = want_of(start, window)
    yield from tap(d, key)
    if abs(want - start) <= TOL:
        # Already there: the key could not be told from a key that did nothing.
        tally.unchecked[name].append(page)
        d.check(False, f"{page}: {name} NOT checked", f"from {start:.1f}, already at {want:.1f}")
        return
    tally.checked[name] += 1
    ok = abs(window["y"] - want) <= TOL
    if ok:
        tally.passed[name] += 1
    else:
        tally.failed[name].append(page)
    d.check(
        ok,
        f"{page}: {name}",
        f"{start:.1f} -> {window['y']:.1f}, wanted {want:.1f} of {window['most']:.0f}",
    )


def list_rows(d: Driver, app: AppState, window: dict[str, Any], tally: Tally) -> Iterator[int]:
    """Keyboard row movement in the 10,000-row `list_view` of the List page, not its window."""
    # The window's keys left it at the top; the list sits below the heading, so bring it in view
    # with End, pressed as a counted, judged press (it must move the window to the foot).
    d.move(window["rect"][0] + 3.0, window["rect"][1] + window["rect"][3] / 2.0)
    yield from press(
        d,
        window,
        "List (to bring the rows in view)",
        tally,
        "End",
        imgui.Key.end,
        lambda y, w: w["most"],
    )
    at_foot = window["y"]
    state = app.pages["list"]
    rows = d.state.get("list rows", {})
    x0, y0, w, h = window["rect"]
    in_view = rows.get("frame") == d.frame - 1 or rows.get("frame") == d.frame
    d.check(
        in_view and y0 < rows.get("y", -1.0) < y0 + h - 24.0,
        "List: a row of the list_view is in view to click",
        f"row {rows.get('index')} at y={rows.get('y')}, window {y0:.0f}..{y0 + h:.0f}",
    )
    if not (in_view and y0 < rows.get("y", -1.0) < y0 + h - 24.0):
        return
    yield from click(d, rows["x"] + 40.0, rows["y"] + 8.0)
    first = int(rows["index"])
    sel = state.selection
    d.check(sel.indices() == [first], "List: a click selects that row", f"{sel.indices()}")
    yield 4
    if abs(window["y"] - at_foot) > TOL:
        # A click on a row scrolls it fully into view, so the window may move under it. Not a
        # failure of a key, but stated, and the PageDown check below is measured from here.
        d.note(
            f"List: the row click moved the List window {at_foot:.0f} -> {window['y']:.0f} "
            f"(the row was scrolled into view)"
        )
    pointer = (rows["x"] + 40.0, rows["y"] + 8.0)
    d.move(*pointer)  # keys go to the list under the pointer
    yield 4
    yield from tap(d, imgui.Key.down_arrow)
    d.check(sel.indices() == [first + 1], "List: Down moves the selection one row", f"{sel!r}")
    yield from tap(d, imgui.Key.up_arrow)
    d.check(sel.indices() == [first], "List: Up moves it back", f"{sel!r}")
    before = window["y"]
    yield from tap(d, imgui.Key.page_down)
    moved = (sel.cursor or 0) - first
    d.check(moved >= 3, "List: PageDown moves the selection by a page of rows", f"{moved} rows")
    d.check(
        window["y"] == before, "List: PageDown moved rows, not the List window", f"{window['y']}"
    )
    yield from tap(d, imgui.Key.end)
    d.check(sel.indices() == [9999], "List: End selects the last of 10,000 rows", f"{sel!r}")
    yield from tap(d, imgui.Key.home)
    d.check(sel.indices() == [0], "List: Home selects row 0", f"{sel!r}")
    # The backend sends the modifier twice: the key, and the ImGuiMod_ chord bit.
    d.key(imgui.Key.left_shift, True)
    d.key(imgui.Key.mod_shift, True)
    yield 2
    yield from tap(d, imgui.Key.down_arrow)
    yield from tap(d, imgui.Key.down_arrow)
    d.key(imgui.Key.left_shift, False)
    d.key(imgui.Key.mod_shift, False)
    yield 4
    d.check(sel.indices() == [0, 1, 2], "List: Shift+Down extends the selection", f"{sel!r}")
    d.check(not d.nav_keyboard(), "List: keyboard navigation still off")
    # Put the page back for any later reader of its window position.
    d.move(window["rect"][0] + 3.0, window["rect"][1] + window["rect"][3] / 2.0)
    yield 4


def _rect(window: imgui.internal.Window) -> tuple[float, float, float, float]:
    return (
        float(window.pos.x),
        float(window.pos.y),
        float(window.size.x),
        float(window.size.y),
    )


if __name__ == "__main__":
    sys.exit(main())
