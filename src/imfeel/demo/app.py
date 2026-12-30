"""
The demo app: hello_imgui windows over `pages.PAGES`, and its screenshot mode.

`python -m imfeel.demo` opens one dockable window per component family. `--screenshot PATH`
runs the same app for N frames, grabs the framebuffer and exits, so it can be looked at without
a person: `--window NAME` shows one window full-size, `--theme NAME` starts in a palette,
`--list` prints the window names.

**The grab is numpy-free.** `hello_imgui.final_app_window_screenshot` returns a numpy array and
raises a nanobind `TypeError` without numpy, which this project's venv does not have (nothing
can be installed offline). The frame is read instead with `glReadPixels` from the back buffer in
`before_swap`, the one moment its contents are specified (after the swap they are not), through
PyOpenGL, and written as a PNG by hand with zlib. Both are how pptmstr's own screenshot works.
"""

from __future__ import annotations

import argparse
import struct
import sys
import zlib
from collections.abc import Callable, Sequence
from pathlib import Path

from imgui_bundle import hello_imgui, imgui

from .. import fonts
from ..palette import DEFAULT_THEME, THEMES, to_imvec4
from ..scroll import SCROLL_WINDOW_FLAGS, scroll_window
from ..theme import METRIC_SETS, apply_style, use_palette
from .pages import PAGES, Page
from .scrolling import remember_window_scroll
from .state import AppState, Demo

DEFAULT_SIZE = (1400, 1000)
DEFAULT_FRAMES = 90


def write_png(path: Path, width: int, height: int, rgb_rows: Sequence[bytes]) -> None:
    """A minimal truecolour 8-bit PNG, filter type 0 on every row (no Pillow, no numpy)."""
    raw = b"".join(b"\x00" + row for row in rgb_rows)

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw, 6))
        + chunk(b"IEND", b"")
    )


def grab(path: Path) -> None:
    """Read the back buffer and write it as `path`. Call from `before_swap` only."""
    from OpenGL import GL  # PyOpenGL: not numpy, and already in the venv

    io = imgui.get_io()
    width = int(io.display_size.x * io.display_framebuffer_scale.x)
    height = int(io.display_size.y * io.display_framebuffer_scale.y)
    GL.glPixelStorei(GL.GL_PACK_ALIGNMENT, 1)
    GL.glReadBuffer(GL.GL_BACK)
    data = GL.glReadPixels(0, 0, width, height, GL.GL_RGB, GL.GL_UNSIGNED_BYTE)
    if not isinstance(data, bytes):
        data = bytes(data)
    stride = width * 3
    # OpenGL's origin is bottom-left and a PNG's top-left: reverse the rows.
    rows = [data[y * stride : (y + 1) * stride] for y in range(height - 1, -1, -1)]
    write_png(path, width, height, rows)
    print(f"wrote {path} ({width}x{height})", flush=True)


def draw_page(app: AppState, page: Page) -> None:
    """
    One window's content, with the demo's palette set as the one in force, then `scroll_window()`.

    **The one place every page window gets its keys.** A page is a plain dockable window that Dear
    ImGui does not scroll from the keyboard (keyboard navigation is off on purpose), so Up/Down,
    PageUp/PageDown and Home/End, drag past the edge, all come from `scroll_window()`, called once
    at the end of the body (after a nested `scroll_area`, which keeps its keys while the pointer
    is over it and it can scroll). `build_runner` passes `SCROLL_WINDOW_FLAGS` for the always-
    shown bar. A page does not call it itself: `tests/test_demo.py` fails if a window is drawn
    without it.
    """
    with use_palette(app.palette):
        page.draw(Demo(app, page.key))
        remember_window_scroll(app, page.key, scroll_window())


def build_runner(
    app: AppState,
    *,
    size: tuple[int, int] = DEFAULT_SIZE,
    window: str | None = None,
) -> hello_imgui.RunnerParams:
    """The runner params: fonts, the dockable windows (one per page), and the style hook."""
    runner = hello_imgui.RunnerParams()
    runner.app_window_params.window_title = "imfeel demo"
    runner.app_window_params.window_geometry.size = size
    runner.imgui_window_params.default_imgui_window_type = (
        hello_imgui.DefaultImGuiWindowType.provide_full_screen_dock_space
    )
    runner.imgui_window_params.show_menu_bar = False
    runner.imgui_window_params.show_status_bar = False
    runner.imgui_window_params.show_menu_view = False
    runner.imgui_window_params.show_menu_app = False
    runner.imgui_window_params.show_menu_view_themes = False
    runner.imgui_window_params.remember_theme = False
    runner.ini_disable = True
    runner.fps_idling.enable_idling = False

    def load_fonts() -> None:
        app.fonts = fonts.load_fonts()

    def before_frame() -> None:
        if app.dirty:
            apply_style(
                app.palette,
                metrics=METRIC_SETS[app.metrics_name],
                scale=app.scale,
                scale_fonts=True,  # so the combo can go from 2 back to 1
            )
            hello_imgui.get_runner_params().imgui_window_params.background_color = to_imvec4(
                app.palette.bg
            )
            app.dirty = False

    runner.callbacks.load_additional_fonts = load_fonts
    runner.callbacks.pre_new_frame = before_frame

    windows: list[hello_imgui.DockableWindow] = []
    for page in PAGES:
        win = hello_imgui.DockableWindow()
        win.label = page.title
        win.dock_space_name = "MainDockSpace" if window or page.dock == "center" else page.dock
        win.gui_function = _caller(app, page)
        win.can_be_closed = False
        win.include_in_view_menu = False
        win.imgui_window_flags = SCROLL_WINDOW_FLAGS  # the vertical bar is always there
        win.is_visible = window is None or page.key == window
        windows.append(win)
    runner.docking_params.dockable_windows = windows
    if window is None:
        runner.docking_params.docking_splits = [
            _split("MainDockSpace", "left", imgui.Dir.left, 0.30),
            _split("MainDockSpace", "right", imgui.Dir.right, 0.26),
        ]
    return runner


def _caller(app: AppState, page: Page) -> Callable[[], None]:
    def call() -> None:
        draw_page(app, page)

    return call


def _split(initial: str, new: str, direction: imgui.Dir, ratio: float) -> hello_imgui.DockingSplit:
    split = hello_imgui.DockingSplit()
    split.initial_dock = initial
    split.new_dock = new
    split.direction = direction
    split.ratio = ratio
    return split


def parse_size(text: str) -> tuple[int, int]:
    width, _, height = text.lower().partition("x")
    return int(width), int(height)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m imfeel.demo", description=__doc__.split("\n\n")[0])
    ap.add_argument("--screenshot", type=Path, metavar="PATH", help="render, save a PNG, exit")
    ap.add_argument("--frames", type=int, default=DEFAULT_FRAMES, help="frames before the grab")
    ap.add_argument("--theme", default=DEFAULT_THEME, choices=list(THEMES), help="start palette")
    ap.add_argument("--window", choices=[p.key for p in PAGES], help="show only this window")
    ap.add_argument("--size", type=parse_size, default=DEFAULT_SIZE, metavar="WxH")
    ap.add_argument("--list", action="store_true", help="print the window names and exit")
    args = ap.parse_args(argv)
    if args.list:
        for page in PAGES:
            print(page.key)
        return 0
    if args.frames < 1:
        ap.error("--frames must be at least 1")

    app = AppState(palette=THEMES[args.theme])
    runner = build_runner(app, size=args.size, window=args.window)
    if args.screenshot is not None:
        _install_screenshot(runner, args.screenshot, args.frames)
    hello_imgui.run(runner)
    if args.screenshot is not None and not args.screenshot.exists():
        print("no screenshot was written", file=sys.stderr)
        return 1
    return 0


def _install_screenshot(runner: hello_imgui.RunnerParams, path: Path, frames: int) -> None:
    """Grab the `frames`-th frame in `before_swap`, then ask the app to exit."""
    count = {"swapped": 0}
    path.unlink(missing_ok=True)

    def before_swap() -> None:
        if count["swapped"] == frames - 1:
            grab(path)

    def after_swap() -> None:
        count["swapped"] += 1
        if count["swapped"] >= frames:
            hello_imgui.get_runner_params().app_shall_exit = True

    runner.callbacks.before_swap = before_swap
    runner.callbacks.after_swap = after_swap
