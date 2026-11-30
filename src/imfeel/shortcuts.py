"""
`shortcut` and `escape_closes`: keys that behave the same everywhere.

pptmstr keeps Dear ImGui's keyboard navigation **off on purpose** (Space or Enter
on a focused button would press Approve or Run), so a key is read by whoever asks
`is_key_pressed`, and about fifteen places each asked in their own way: some with
key repeat and some without, some checking whether a popup above them was open and
some not (docs/DEFAULTS.md I5). These two functions are the one way.

Neither turns navigation on. They use `imgui.shortcut`, Dear ImGui's *routing*:
a key chord is claimed by one owner per frame, by a policy, so the area under the
pointer and the text field being typed in do not both act on one key press. The
policies, from Dear ImGui's own list (strongest first): a global route over an
active item, an active item, a global route *over* the focused window, the
focused window (the default), a plain global route. An item being typed in (an
`InputText`) therefore keeps its keys against anything here that is not global.
"""

from __future__ import annotations

import enum

from imgui_bundle import imgui

KeyChord = int
"""A key, or a key with modifiers: `imgui.Key.page_down`, `imgui.Key.mod_ctrl | imgui.Key.c`."""

_REPEAT = int(imgui.InputFlags_.repeat)
_FOCUSED = int(imgui.InputFlags_.route_focused)
_GLOBAL = int(imgui.InputFlags_.route_global)
_OVER_FOCUSED = int(imgui.InputFlags_.route_over_focused)


class Scope(enum.Enum):
    """Whose key it is."""

    FOCUSED = "focused"
    """The current window, when it is in the focus stack (Dear ImGui's default route)."""

    HOVERED = "hovered"
    """The current window, when the pointer is over it (or a child of it); beats the focused one."""

    WINDOW = "window"
    """Hovered or focused: hovered wins, as the wheel does. The one a scrolling area uses."""

    GLOBAL = "global"
    """Anywhere in the app, unless a focused window or an active item registered the chord."""


def _chord_value(chord: imgui.Key | int) -> int:
    return int(chord.value) if isinstance(chord, imgui.Key) else int(chord)


def shortcut(
    chord: imgui.Key | int,
    *,
    scope: Scope = Scope.WINDOW,
    repeat: bool = False,
    hovered: bool | None = None,
) -> bool:
    """
    True the frame `chord` was pressed and routed to the current window, by `scope`.

    Call it inside the window or child it is for, every frame (a route is a claim
    that is renewed each frame; Dear ImGui resolves the winner between frames, so
    the first frame a window is under the pointer or focused it does not yet
    answer). `repeat` answers again while the key is held, at the system's repeat
    rate: for scrolling, not for a command.

    `hovered` says whether the current window counts as hovered, for a caller with
    a better rule than the default (the pointer is over this window or a child of
    it): `imfeel.scroll.wheels_here` is the rule a scrolling area uses, which
    leaves a child that scrolls itself to its own keys.

    Keyboard navigation is not needed and is not enabled.
    """
    key = _chord_value(chord)
    flags = _REPEAT if repeat else 0
    if scope is Scope.GLOBAL:
        return bool(imgui.shortcut(key, flags | _GLOBAL))
    if scope is Scope.FOCUSED:
        return bool(imgui.shortcut(key, flags | _FOCUSED))
    over = (
        bool(imgui.is_window_hovered(imgui.HoveredFlags_.child_windows))
        if hovered is None
        else hovered
    )
    if over:
        return bool(imgui.shortcut(key, flags | _GLOBAL | _OVER_FOCUSED))
    if scope is Scope.WINDOW and imgui.is_window_focused(imgui.FocusedFlags_.child_windows):
        return bool(imgui.shortcut(key, flags | _FOCUSED))
    return False


def copy_shortcut(*, scope: Scope = Scope.FOCUSED) -> bool:
    """
    True the frame Ctrl+C (Cmd+C where Dear ImGui's macOS behaviours are on) was routed to the
    current window: copy means the same chord everywhere.

    Not for a view that owns a text selection and copies it itself (imscribe's views
    read Ctrl+C for the selection they own, when no text field wants the keys); this
    is for the windows that have something of their own to copy. Never repeats.
    """
    return shortcut(int(imgui.Key.mod_ctrl.value) | int(imgui.Key.c.value), scope=scope)


def escape_closes() -> bool:
    """
    Escape closes the current popup or modal, consistently. True the frame it did.

    Call it **inside** `begin_popup` / `begin_popup_modal`, once a frame (docs/DEFAULTS.md I5):

    - **One Escape closes one layer.** It acts only when the current popup is the
      topmost open one; with another popup above it, that one's `escape_closes`
      takes the key and this returns False. Without that, a help popup and the
      dialog under it both close on one press.
    - **No key repeat.** Holding Escape does not close the next layer down. And once it has
      closed one, the key is taken for the rest of the frame (`set_key_owner`, locked this
      frame), so a popup under this one asking later in the same frame does not also close.
    - **A text field keeps its Escape** (it reverts what was typed): nothing
      happens while a text input wants the keyboard (`io.want_text_input`).

    Closing is `close_current_popup()`; the caller does any cleanup. For a window
    that is not a popup (a dockable window with a close box), it closes nothing and
    returns True when the window is focused, no popup is open, and Escape was
    pressed: the caller sets its `open` flag False.
    """
    io = imgui.get_io()
    if io.want_text_input or not imgui.is_key_pressed(imgui.Key.escape, False):
        return False
    window = imgui.internal.get_current_window()
    stack = imgui.get_current_context().open_popup_stack
    if window.flags & imgui.WindowFlags_.popup.value:
        top = stack.size() - 1
        if top < 0 or stack[top].window is None or stack[top].window.id_ != window.id_:
            return False
        imgui.close_current_popup()
        # Taken: no later `is_key_pressed(Key.escape)` this frame (the popup under this one, or
        # a caller that asks after) sees the press, so one Escape closes one layer however
        # the calls are ordered.
        imgui.internal.set_key_owner(
            imgui.Key.escape,
            window.id_,
            int(imgui.internal.InputFlagsPrivate_.lock_this_frame),
        )
        return True
    if stack.size() > 0:
        return False
    return bool(imgui.is_window_focused(imgui.FocusedFlags_.root_and_child_windows))


__all__ = ["KeyChord", "Scope", "copy_shortcut", "escape_closes", "shortcut"]
