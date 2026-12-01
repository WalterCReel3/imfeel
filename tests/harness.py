"""
A headless Dear ImGui harness: simulated input over several frames, no window.

Modelled on how imscribe's tests drive ImGui in the pytest process
(`tests/test_hidden_views.py`, `tests/conftest.py`): a bare context, input
queued with `io.add_*_event`, a frame run with `new_frame` ... `render`.

What works (measured, imgui-bundle 1.92.900, no window, no GPU, no display):

- `imgui.create_context()` plus `new_frame()` / `render()` need **no render
  backend**, provided `io.backend_flags` has `BackendFlags_.renderer_has_textures`.
  Without that flag the first `new_frame()` asserts "Backend does not support
  ImGuiBackendFlags_RendererHasTextures, and font atlas is not built". The
  harness sets it. Fonts are then built lazily by Dear ImGui itself, so the
  default font works with nothing loaded.
- `io.display_size` and `io.delta_time` must be set by hand; there is no
  platform backend to do it.
- The ini file is switched off (`set_ini_filename("")`) so a test never reads or
  writes `imgui.ini`.
- Input is **trickled**: Dear ImGui spreads queued events over frames (a key
  down and its up queued together land in two frames). The harness queues
  events and applies them at the start of the next frame, one batch per frame,
  so a script reads as "frame 1: move; frame 2: press; frame 3: release". A
  click is therefore at least three frames: hover (the item must be hovered the
  frame before the press), press, release. `Sim.click` does exactly that.
  A button returns True on the frame its release is processed.
- Nothing is drawn. `render()` only builds the draw lists; a test may read
  `imgui.get_window_draw_list()` inside a frame.
- A real GLFW window or a screenshot is NOT available here; the demo's
  `--screenshot` needs a display (see the Makefile's `shot` target).

Use:

    def test_it(sim):
        def body():
            return imgui.button("Go", imgui.ImVec2(100, 40))
        assert sim.click((50, 30), body)       # window at (0, 0): the button is under it

`Sim.frame(body)` runs one frame and returns what `body` returned. Everything
in `body` runs inside a host window ("host", at the origin, the display's size,
no title bar, no move); pass `window=False` to open your own.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from imgui_bundle import imgui

DISPLAY = (800.0, 600.0)
FRAME_TIME = 1.0 / 60.0

_HOST_FLAGS = (
    imgui.WindowFlags_.no_title_bar.value
    | imgui.WindowFlags_.no_move.value
    | imgui.WindowFlags_.no_resize.value
    | imgui.WindowFlags_.no_saved_settings.value
)

Body = Callable[[], Any]


class Sim:
    """A context, a clock and an input queue. One per test; `close()` destroys the context."""

    def __init__(self, size: tuple[float, float] = DISPLAY) -> None:
        self.size = size
        self.frame_count = 0
        self.mouse = (-1000.0, -1000.0)
        self._events: list[Callable[[imgui.IO], None]] = []
        self.context = imgui.create_context()
        io = imgui.get_io()
        io.set_ini_filename("")
        io.set_log_filename("")
        io.display_size = imgui.ImVec2(*size)
        io.delta_time = FRAME_TIME
        io.backend_flags |= imgui.BackendFlags_.renderer_has_textures.value

    @property
    def io(self) -> imgui.IO:
        return imgui.get_io()

    # -- queueing: applied at the start of the next frame ---------------------

    def key(self, key: imgui.Key, down: bool) -> None:
        self._events.append(lambda io: io.add_key_event(key, down))

    def mouse_move(self, x: float, y: float) -> None:
        self.mouse = (x, y)
        self._events.append(lambda io: io.add_mouse_pos_event(x, y))

    def mouse_button(self, button: int, down: bool) -> None:
        self._events.append(lambda io: io.add_mouse_button_event(button, down))

    def wheel(self, dx: float = 0.0, dy: float = 0.0) -> None:
        """Wheel ticks; positive `dy` is up (Dear ImGui's sign: it scrolls content down)."""
        self._events.append(lambda io: io.add_mouse_wheel_event(dx, dy))

    # -- running --------------------------------------------------------------

    def frame(self, body: Body | None = None, *, window: bool = True) -> Any:
        """Apply one batch of queued events, run one frame around `body`, render."""
        io = self.io
        # Every event queued since the last frame, in order. Dear ImGui trickles a
        # press and a release queued together over two frames itself.
        for event in self._events:
            event(io)
        self._events = []
        imgui.new_frame()
        self.frame_count += 1
        try:
            if window:
                imgui.set_next_window_pos(imgui.ImVec2(0.0, 0.0))
                imgui.set_next_window_size(imgui.ImVec2(*self.size))
                imgui.begin("host", None, _HOST_FLAGS)
            try:
                return body() if body is not None else None
            finally:
                if window:
                    imgui.end()
        finally:
            imgui.render()

    def frames(self, count: int, body: Body | None = None, *, window: bool = True) -> list[Any]:
        """`count` frames of the same body; the list of what each returned."""
        return [self.frame(body, window=window) for _ in range(count)]

    def tap(self, key: imgui.Key, body: Body | None = None, *, hold: int = 1) -> list[Any]:
        """Key down, `hold` frames, key up, one more frame. Returns each frame's result."""
        self.key(key, True)
        out = self.frames(hold, body)
        self.key(key, False)
        out.append(self.frame(body))
        return out

    def click(self, pos: tuple[float, float], body: Body | None = None, *, button: int = 0) -> bool:
        """
        Move over `pos`, press, release; True if `body` returned truthy in any of those frames.

        Frame 1 hovers (the item is hovered before it can be pressed), frame 2
        presses, frame 3 releases (where `imgui.button` reports the click).
        """
        self.mouse_move(*pos)
        seen = [self.frame(body)]
        self.mouse_button(button, True)
        seen.append(self.frame(body))
        self.mouse_button(button, False)
        seen.append(self.frame(body))
        return any(bool(result) for result in seen)

    def close(self) -> None:
        """End a frame left open, then destroy the context. Safe to call twice."""
        if imgui.get_current_context() is None:
            return
        close_open_frame()
        imgui.destroy_context(self.context)


def close_open_frame() -> bool:
    """
    End the frame the current context was left in, with Dear ImGui's own error recovery.

    True if a frame was open. Everything the test left pushed (windows, IDs,
    style) is popped first; the recovery reports each as an error, which the
    wheel raises as an exception, so that is switched off for the call.
    """
    context = imgui.get_current_context()
    if context is None or not context.within_frame_scope:
        return False
    io = imgui.get_io()
    asserts = io.config_error_recovery_enable_assert
    logs = io.config_error_recovery_enable_debug_log
    io.config_error_recovery_enable_assert = False
    io.config_error_recovery_enable_debug_log = False
    try:
        imgui.internal.error_recovery_try_to_recover_state(context.stack_sizes_in_new_frame)
        imgui.end_frame()
    finally:
        io.config_error_recovery_enable_assert = asserts
        io.config_error_recovery_enable_debug_log = logs
    return True
