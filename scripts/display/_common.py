"""
Shared by the display checks: the real hello_imgui runner, driven by a frame script.

Each `scripts/display/*.py` check opens a real window (a real display, or the private Xvfb
`scripts/with_display.sh` makes), docks some panes in it, and plays a script into Dear ImGui's
`io` (`add_mouse_pos_event`, `add_key_event`, ...) the way a backend would, from
`callbacks.pre_new_frame`. Then it reads what the panes measured and exits non-zero if a
check failed. Nothing is a unit test: the point is the real runner, real docking, real event
timing and the real frame clock, which the headless harness (tests/harness.py) does not have.

The approach is the coordinator's `imfeel_real_keys.py`, kept here so the repository needs
nothing outside itself. A script is a generator: `yield n` waits `n` frames.

    def script(d: Driver) -> Iterator[int]:
        yield 30                          # let docking settle
        d.move(*d.centre("Pane"))
        yield 5
        d.tap(imgui.Key.page_down)
        yield 5
        d.check(d.state["Pane"]["y"] > 0, "PageDown moved the pane")

Files starting with an underscore are not checks (the Makefile skips them).
"""

from __future__ import annotations

import sys
import traceback
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any

from imgui_bundle import hello_imgui, imgui

SIZE = (1100, 700)
MAX_FRAMES = 900
"""A check that has not finished by now has hung: it fails rather than waits forever."""


@dataclass
class Rect:
    x: float
    y: float
    w: float
    h: float

    @property
    def cx(self) -> float:
        return self.x + self.w / 2.0

    @property
    def cy(self) -> float:
        return self.y + self.h / 2.0

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h


@dataclass
class Driver:
    """What a frame script holds: the event methods, the pane measurements, the verdicts."""

    state: dict[str, dict[str, Any]] = field(default_factory=dict)
    failures: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    frame: int = 0

    # -- measurement ------------------------------------------------------------------------

    def rect(self, pane: str) -> Rect:
        r: Rect = self.state[pane]["rect"]
        return r

    def centre(self, pane: str) -> tuple[float, float]:
        r = self.rect(pane)
        return r.cx, r.cy

    def check(self, ok: bool, what: str, detail: str = "") -> None:
        text = f"{'ok  ' if ok else 'FAIL'} {what}" + (f"  ({detail})" if detail else "")
        print(text, flush=True)
        if not ok:
            self.failures.append(what)

    def note(self, text: str) -> None:
        print(f"     {text}", flush=True)

    # -- input, as a backend would send it ---------------------------------------------------

    @staticmethod
    def move(x: float, y: float) -> None:
        io = imgui.get_io()
        # The GLFW backend polls the real pointer (on a real display, wherever the person's hand
        # is) and overrides an injected position, so also ask it to move the real pointer.
        io.mouse_pos = imgui.ImVec2(x, y)
        io.want_set_mouse_pos = True
        io.add_mouse_pos_event(x, y)

    @staticmethod
    def button(down: bool, button: int = 0) -> None:
        imgui.get_io().add_mouse_button_event(button, down)

    @staticmethod
    def key(key: imgui.Key, down: bool) -> None:
        imgui.get_io().add_key_event(key, down)

    @staticmethod
    def wheel(dy: float) -> None:
        imgui.get_io().add_mouse_wheel_event(0.0, dy)

    @staticmethod
    def nav_keyboard() -> bool:
        flags = imgui.get_io().config_flags
        return bool(flags & imgui.ConfigFlags_.nav_enable_keyboard.value)


Script = Callable[[Driver], Iterator[int]]
Pane = Callable[[Driver], None]


def tap(d: Driver, key: imgui.Key, hold: int = 3) -> Iterator[int]:
    """Key down, `hold` frames, key up, 6 frames to settle: `yield from tap(d, key)`."""
    d.key(key, True)
    yield hold
    d.key(key, False)
    yield 6


def click(d: Driver, x: float, y: float) -> Iterator[int]:
    """Move, settle, press, release: `yield from click(d, x, y)`."""
    d.move(x, y)
    yield 4
    d.button(True)
    yield 3
    d.button(False)
    yield 4


def drive(
    panes: Sequence[tuple[str, Pane]],
    script: Script,
    *,
    size: tuple[int, int] = SIZE,
    flags: int = 0,
    fonts: bool = False,
) -> int:
    """
    Run `script` against `panes` (title, draw function) docked side by side in a real window.
    Exit status 0 if every `Driver.check` held, 1 if one failed or the script raised or hung.

    Each pane is told to record its window rectangle (`record`) so a script can aim the pointer.
    `flags` are the panes' `imgui_window_flags`; `fonts` loads imfeel's UI and imscribe faces.
    """
    from imfeel.fonts import load_fonts

    d = Driver()
    runner = hello_imgui.RunnerParams()
    runner.app_window_params.window_title = "imfeel display check"
    runner.app_window_params.window_geometry.size = size
    runner.imgui_window_params.default_imgui_window_type = (
        hello_imgui.DefaultImGuiWindowType.provide_full_screen_dock_space
    )
    runner.imgui_window_params.show_menu_bar = False
    runner.imgui_window_params.show_status_bar = False
    runner.ini_disable = True
    runner.fps_idling.enable_idling = False

    dockables: list[hello_imgui.DockableWindow] = []
    for index, (title, draw) in enumerate(panes):
        win = hello_imgui.DockableWindow()
        win.label = title
        win.dock_space_name = "MainDockSpace" if index == 0 else "right"
        win.gui_function = _pane(d, title, draw)
        win.can_be_closed = False
        win.include_in_view_menu = False
        win.imgui_window_flags = flags
        dockables.append(win)
    runner.docking_params.dockable_windows = dockables
    if len(panes) > 1:
        split = hello_imgui.DockingSplit()
        split.initial_dock = "MainDockSpace"
        split.new_dock = "right"
        split.direction = imgui.Dir.right
        split.ratio = 0.4
        runner.docking_params.docking_splits = [split]

    if fonts:

        def load() -> None:
            load_fonts()

        runner.callbacks.load_additional_fonts = load

    return play(runner, d, script, style=True)


def play(
    runner: hello_imgui.RunnerParams, d: Driver, script: Script, *, style: bool = False
) -> int:
    """
    Run `runner` with `script` playing into it; the exit status `drive` returns. For a runner
    that is not built by `drive` (the demo's own `build_runner`): its `pre_new_frame` still runs
    first. `style` applies imfeel's default style on the first frame (`drive` wants it; the demo
    applies its own).
    """
    from imfeel import apply_style
    from imfeel.palette import PPTMSTR

    steps = script(d)
    wait = [0]
    done = [False]
    inherited = runner.callbacks.pre_new_frame

    def finish() -> None:
        done[0] = True
        hello_imgui.get_runner_params().app_shall_exit = True

    def pre_frame() -> None:
        if inherited is not None:
            inherited()
        d.frame += 1
        if d.frame == 1 and style:
            apply_style(PPTMSTR)
        if done[0]:
            return
        if d.frame > MAX_FRAMES:
            d.failures.append("the script did not finish")
            print("FAIL the script did not finish in time", flush=True)
            finish()
            return
        if wait[0] > 0:
            wait[0] -= 1
            return
        try:
            wait[0] = max(0, next(steps) - 1)
        except StopIteration:
            finish()
        except Exception:  # a check script's own bug is a failure, with its traceback
            traceback.print_exc()
            d.failures.append("the script raised")
            finish()

    runner.callbacks.pre_new_frame = pre_frame
    hello_imgui.run(runner)
    if d.failures:
        print(f"{len(d.failures)} check(s) failed: " + "; ".join(d.failures), file=sys.stderr)
        return 1
    print("all checks held", flush=True)
    return 0


def _pane(d: Driver, title: str, draw: Pane) -> Callable[[], None]:
    def call() -> None:
        pos, size = imgui.get_window_pos(), imgui.get_window_size()
        entry = d.state.setdefault(title, {})
        entry["rect"] = Rect(float(pos.x), float(pos.y), float(size.x), float(size.y))
        draw(d)

    return call


def inner(pane_state: dict[str, Any]) -> Rect:
    """The recorded inner rectangle (the scrolled region, without the bar) of the current window."""
    r = imgui.internal.get_current_window().inner_rect
    return Rect(float(r.min.x), float(r.min.y), float(r.max.x - r.min.x), float(r.max.y - r.min.y))
