"""
Display check for imfeel.values: a real hello_imgui runner, keys injected as a backend would.

    scripts/with_display.sh .venv/bin/python scripts/display/slider_keys.py

Draws a slider, a drag, a vertical slider and a text field in the real runner (GLFW window,
OpenGL, the real backend's key handling), then drives them with injected events and asserts the
value changed: Right on a hovered slider, Shift coarse, Ctrl fine, Up on a vertical slider, the
last-clicked control keeping the keys with the pointer away, a click elsewhere ending that, a
text field being typed in keeping its keys, and keyboard navigation staying off throughout.
Exit status 0 when every check held, 1 otherwise (and each failure is printed).

Approach copied from coordinator/scratch/imfeel_real_keys.py (not imported): a `pre_new_frame`
callback queues `io.add_*_event`, and the checks read what the gui function drew.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import Any

from imgui_bundle import hello_imgui, imgui

from imfeel.values import COARSE, FINE, drag_float, slider_float, vslider_float

NAV = imgui.ConfigFlags_.nav_enable_keyboard.value | imgui.ConfigFlags_.nav_enable_gamepad.value

state: dict[str, Any] = {"s": 0.5, "d": 5.0, "v": 0.5, "text": "abc"}
centre: dict[str, tuple[float, float]] = {}
failures: list[str] = []
frame = [0]


def gui() -> None:
    def remember(name: str) -> None:
        lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
        centre[name] = ((lo.x + hi.x) / 2.0, (lo.y + hi.y) / 2.0)

    imgui.text("imfeel.values display check")
    _, state["s"] = slider_float("##s", state["s"], 0.0, 1.0)
    remember("s")
    _, state["d"] = drag_float("##d", state["d"], 0.5, 0.0, 10.0)
    remember("d")
    _, state["v"] = vslider_float("##v", (40.0, 100.0), state["v"], 0.0, 1.0)
    remember("v")
    _, state["text"] = imgui.input_text("##t", state["text"])
    remember("t")
    imgui.text("empty area below")


EMPTY = (500.0, 350.0)


def check(ok: bool, what: str) -> None:
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        failures.append(what)


def mods(io: imgui.IO, which: str, down: bool) -> None:
    pair = {
        "shift": (imgui.Key.left_shift, imgui.Key.mod_shift),
        "ctrl": (imgui.Key.left_ctrl, imgui.Key.mod_ctrl),
    }[which]
    for key in pair:
        io.add_key_event(key, down)


# (frame, action). Keys are down for 3 frames; a check reads the values a few frames later.
script: list[tuple[int, Callable[[imgui.IO], None]]] = []
seen: dict[str, float] = {}


def at(f: int, action: Callable[[imgui.IO], None]) -> None:
    script.append((f, action))


def move(name_or_xy: str | tuple[float, float]) -> Callable[[imgui.IO], None]:
    def go(io: imgui.IO) -> None:
        x, y = centre[name_or_xy] if isinstance(name_or_xy, str) else name_or_xy
        # The GLFW backend polls the real pointer (outside the window under Xvfb: the screen
        # centre) and would override an injected position, so ask it to move the real pointer.
        io.mouse_pos = imgui.ImVec2(x, y)
        io.want_set_mouse_pos = True
        io.add_mouse_pos_event(x, y)

    return go


def tap(key: imgui.Key, down_at: int, mod: str | None = None) -> None:
    if mod:
        at(down_at - 2, lambda io: mods(io, mod, True))
    at(down_at, lambda io: io.add_key_event(key, True))
    at(down_at + 3, lambda io: io.add_key_event(key, False))
    if mod:
        at(down_at + 5, lambda io: mods(io, mod, False))


def click(down_at: int) -> None:
    at(down_at, lambda io: io.add_mouse_button_event(0, True))
    at(down_at + 2, lambda io: io.add_mouse_button_event(0, False))


def snap(f: int, name: str, key: str) -> None:
    at(f, lambda io: seen.__setitem__(name, float(state[key])))


def expect(f: int, what: str, test: Callable[[], bool]) -> None:
    at(f, lambda io: check(bool(test()) and not io.config_flags & NAV, what + " (nav off)"))


def build() -> None:
    step = 0.01
    # 1. hovered slider, plain Right, then Shift, then Ctrl.
    at(15, move("s"))
    snap(25, "s0", "s")
    tap(imgui.Key.right_arrow, 26)
    snap(34, "s1", "s")
    expect(
        35,
        "hovered slider: Right raises by a step",
        lambda: abs(seen["s1"] - seen["s0"] - step) < 1e-4,
    )
    tap(imgui.Key.right_arrow, 40, "shift")
    snap(50, "s2", "s")
    expect(51, "Shift is coarse", lambda: abs(seen["s2"] - seen["s1"] - step * COARSE) < 1e-4)
    tap(imgui.Key.right_arrow, 56, "ctrl")
    snap(66, "s3", "s")
    expect(67, "Ctrl is fine", lambda: abs(seen["s3"] - seen["s2"] - step * FINE) < 1e-4)
    # 2. hovered drag.
    at(70, move("d"))
    snap(78, "d0", "d")
    tap(imgui.Key.left_arrow, 80)
    snap(90, "d1", "d")
    expect(
        91,
        "hovered drag: Left lowers by its speed",
        lambda: abs(seen["d0"] - seen["d1"] - 0.5) < 1e-4,
    )
    # 3. vertical slider: Up raises.
    at(95, move("v"))
    snap(105, "v0", "v")
    tap(imgui.Key.up_arrow, 106)
    snap(116, "v1", "v")
    expect(117, "vertical slider: Up raises", lambda: abs(seen["v1"] - seen["v0"] - step) < 1e-4)
    # 4. last clicked keeps the keys with the pointer away.
    at(120, move("s"))
    click(125)
    at(132, move(EMPTY))
    snap(140, "s4", "s")
    tap(imgui.Key.right_arrow, 142)
    snap(152, "s5", "s")
    expect(
        153,
        "last clicked slider steps with the pointer away",
        lambda: abs(seen["s5"] - seen["s4"] - step) < 1e-4,
    )
    # 5. a click elsewhere ends it.
    click(160)
    snap(168, "s6", "s")
    tap(imgui.Key.right_arrow, 170)
    snap(180, "s7", "s")
    expect(181, "after a click elsewhere nothing steps", lambda: seen["s7"] == seen["s6"])
    # 6. a text field being typed in keeps its keys.
    at(185, move("t"))
    click(188)
    at(195, move("s"))
    snap(205, "s8", "s")
    tap(imgui.Key.right_arrow, 206)
    snap(216, "s9", "s")
    expect(
        217,
        "typing in a field: the hovered slider does not step",
        lambda: seen["s9"] == seen["s8"] and imgui.get_io().want_text_input,
    )
    at(220, lambda io: setattr(hello_imgui.get_runner_params(), "app_shall_exit", True))


def pre_new_frame() -> None:
    frame[0] += 1
    io = imgui.get_io()
    for f, action in script:
        if f == frame[0]:
            action(io)
    if frame[0] > 400:  # a stuck run is a failure
        failures.append("script did not finish")
        hello_imgui.get_runner_params().app_shall_exit = True


def main() -> int:
    build()
    runner = hello_imgui.RunnerParams()
    runner.app_window_params.window_title = "imfeel values check"
    runner.app_window_params.window_geometry.size = (640, 480)
    runner.ini_disable = True
    runner.fps_idling.enable_idling = False
    runner.callbacks.show_gui = gui
    runner.callbacks.pre_new_frame = pre_new_frame
    hello_imgui.run(runner)
    print("FAILED: " + "; ".join(failures) if failures else "all checks held", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
