"""
Value controls that answer the arrow keys: `slider_float`, `slider_int`, `drag_float`,
`drag_int`, `vslider_float`, `vslider_int`, and `key_step`, the helper they are made of.

**Why they exist.** Dear ImGui steps a slider or a drag from the keyboard only through its
keyboard *navigation*, and imfeel keeps navigation off on purpose (pptmstr does: Space or
Enter on a focused button would press Approve or Run; docs/DEFAULTS.md I5). With it off a
hovered slider ignores Left and Right, which reads as a broken control (measured in
`tests/test_values.py::test_plain_imgui_slider_ignores_arrows_with_nav_off`). These wrappers
call the same `imgui.slider_float` etc. and add the keys, by routing, not by navigation.

**The convention.**

- **Who gets the keys.** The control the pointer is over, or else the one **last clicked** in
  this window (until a click lands anywhere else). Hovering one control while another was
  last clicked hands the keys to the hovered one. Left/Right for a horizontal control, Up/Down
  for a vertical one; Right and Up raise the value.
- **Step.** A slider moves `(max - min) / 100` a key press (a whole range in a hundred taps),
  an int slider the same rounded, at least 1; a drag moves `speed`, what one pixel of dragging
  does. `step=` overrides. **Shift** takes a coarse step (x10), **Ctrl** a fine one (x0.1; an
  integer control never steps less than 1). A held key repeats at the system's rate, as
  scrolling does. The value is clamped to the range.
- **Typing keeps its keys.** Nothing happens while a text field wants the keyboard (a
  Ctrl+clicked slider is one), and the keys are routed with `imgui.shortcut`, so an active
  text input keeps them.
- **Never turns navigation on.** And the route is owned by the control (not by its window, as
  `shortcuts.shortcut` owns it), so a `scroll_area` the vertical slider is in does not also
  scroll with its Up/Down: one key, one owner.
- **The wheel** does not step a hovered control unless asked (`wheel=True`). Over a slider in
  a scrolling pane the wheel is how the pane scrolls; a control that took it would pin the
  pane whenever the pointer crossed one. OPEN decision (docs/DECISIONS.md).

State is Dear ImGui's per-window storage, in the **root** window, keyed by constants and the
control's ID: which control was last clicked, and which was hovered this frame. Nothing is
module-level.

Combo and checkbox (measured, `tests/test_values.py`): a checkbox has no axis, and Space on a
hovered one does nothing with navigation off, which is the policy and stays. A combo's closed
box takes no arrow keys with navigation off; `combo` here adds them through `key_step("y")`.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from imgui_bundle import imgui

from .fonts import em
from .listview import ROW_EDGE_BAR_EMS
from .palette import Palette, to_u32
from .theme import METRICS, resolve_palette

Axis = Literal["x", "y"]
"""`"x"`: Left lowers and Right raises. `"y"`: Down lowers and Up raises."""

COARSE = 10.0
"""Shift: ten steps in one press."""

FINE = 0.1
"""Ctrl: a tenth of a step."""

SLIDER_STEPS = 100
"""A slider moves a hundredth of its range a key press."""

_LAST_CLICKED = "imfeel.values.last_clicked"
_HOVER_ID = "imfeel.values.hover_id"
_HOVER_FRAME = "imfeel.values.hover_frame"

_REPEAT = int(imgui.InputFlags_.repeat)
_GLOBAL = int(imgui.InputFlags_.route_global)
_OVER_FOCUSED = int(imgui.InputFlags_.route_over_focused)

_MODS: tuple[tuple[int, float], ...] = (
    (0, 1.0),
    (int(imgui.Key.mod_shift.value), COARSE),
    (int(imgui.Key.mod_ctrl.value), FINE),
)


def _s32(value: int) -> int:
    """An ImGui ID (unsigned 32 bits) as the signed int a Storage holds; 0 stays 0."""
    value &= 0xFFFFFFFF
    return value - 0x100000000 if value >= 0x80000000 else value


def _slot(name: str) -> int:
    return int(imgui.internal.im_hash_str(name)) & 0xFFFFFFFF


def _state() -> imgui.Storage:
    """The root window's storage: one place for every control in a window tree to agree in."""
    return imgui.internal.get_current_window().root_window.state_storage


def _wants_text() -> bool:
    return bool(imgui.get_io().want_text_input)


def _disabled() -> bool:
    return bool(imgui.get_item_flags() & imgui.ItemFlags_.disabled.value)


def _routed(chord: int, owner: int) -> bool:
    """
    `imgui.shortcut` for `chord`, owned by the **control** rather than by its window.

    `shortcuts.shortcut` owns a route by the current window, so a slider and the `scroll_area`
    it is in would both be told "yours" for Up. Owned by the item, the first claimant of a tie
    (the control, submitted before its area's service) wins the route and the area is told no.
    Global and over a focused window, as `shortcut(scope=Scope.WINDOW)` is for a hovered window;
    an active text input keeps its keys (and `want_text_input` is asked as well).
    """
    return bool(imgui.internal.shortcut(chord, _REPEAT | _GLOBAL | _OVER_FOCUSED, owner))


def _arm(ident: int) -> None:
    """Make the control with this ImGui ID the last one clicked in this window tree."""
    _state().set_int(_slot(_LAST_CLICKED), _s32(ident))


def key_step(axis: Axis = "x", *, wheel: bool = False) -> float:
    """
    How many steps the keys ask of the **item just submitted**, this frame: 0.0 for none.

    Positive raises (Right, Up), negative lowers; `1.0` a plain press, `10.0` with Shift,
    `0.1` with Ctrl, times the number of presses (a frame carries at most one chord per key).
    The caller multiplies by its own step and applies it. This is the reusable part, for
    `slider_*`, `drag_*` and the combo wrapper.

    Call it **right after the item**, every frame (it keeps the item's hover and last-clicked
    state, and a route is a claim renewed each frame). It answers only to an item the pointer
    is over, or that was the last value control clicked in this window with no other one under
    the pointer; not to a disabled one, one being dragged, or while a text field wants the
    keyboard. `wheel=True` adds the mouse wheel over a hovered item (see the module docstring).
    """
    ident = _s32(int(imgui.get_item_id()))
    store = _state()
    last, hover_id, hover_frame = (
        store.get_int(_slot(_LAST_CLICKED), 0),
        store.get_int(_slot(_HOVER_ID), 0),
        store.get_int(_slot(_HOVER_FRAME), -10),
    )
    frame = int(imgui.get_frame_count())
    hovered = bool(imgui.is_item_hovered())
    if hovered:
        store.set_int(_slot(_HOVER_ID), ident)
        store.set_int(_slot(_HOVER_FRAME), frame)
    if imgui.is_item_clicked(imgui.MouseButton_.left):
        store.set_int(_slot(_LAST_CLICKED), ident)
        last = ident
    elif not hovered and last == ident and any(imgui.is_mouse_clicked(b) for b in range(3)):
        store.set_int(_slot(_LAST_CLICKED), 0)  # a click anywhere else ends it
        last = 0
    if _disabled() or _wants_text() or imgui.is_item_active():
        return 0.0
    other_hovered = hover_id not in (0, ident) and hover_frame >= frame - 1
    armed = (
        last == ident
        and not other_hovered
        and bool(imgui.is_window_focused(imgui.FocusedFlags_.root_and_child_windows))
    )
    if not (hovered or armed):
        return 0.0

    owner = int(imgui.get_item_id())
    pair = (
        ((imgui.Key.left_arrow, -1.0), (imgui.Key.right_arrow, 1.0))
        if axis == "x"
        else ((imgui.Key.down_arrow, -1.0), (imgui.Key.up_arrow, 1.0))
    )
    total = 0.0
    for key, sign in pair:
        for mod, scale in _MODS:
            if _routed(int(key.value) | mod, owner):
                total += sign * scale
    if wheel and hovered:
        io = imgui.get_io()
        if io.mouse_wheel != 0.0:
            scale = COARSE if io.key_shift else FINE if io.key_ctrl else 1.0
            total += float(io.mouse_wheel) * scale
    return total


def _span_step(lo: float, hi: float, ints: bool) -> float:
    step = (hi - lo) / SLIDER_STEPS
    return max(1.0, float(round(step))) if ints else step


def _clamp(value: float, lo: float, hi: float) -> float:
    return min(max(value, lo), hi) if lo < hi else value


def _stepped_float(value: float, steps: float, step: float, lo: float, hi: float) -> float:
    return _clamp(value + steps * step, lo, hi)


def _stepped_int(value: int, steps: float, step: float, lo: int, hi: int) -> int:
    delta = steps * step
    moved = int(round(delta)) if abs(delta) >= 0.5 else (1 if delta > 0 else -1 if delta < 0 else 0)
    return int(_clamp(float(value + moved), float(lo), float(hi)))


def slider_float(
    label: str,
    v: float,
    v_min: float,
    v_max: float,
    format: str = "%.3f",  # noqa: A002 - imgui's own parameter name
    flags: int = 0,
    *,
    step: float | None = None,
    wheel: bool = False,
) -> tuple[bool, float]:
    """`imgui.slider_float` that Left/Right also step (module docstring). `(changed, value)`."""
    changed, v = imgui.slider_float(label, v, v_min, v_max, format, flags)
    steps = key_step("x", wheel=wheel)
    if steps:
        base = (v_max - v_min) / SLIDER_STEPS if step is None else step
        moved = _stepped_float(v, steps, base, v_min, v_max)
        changed, v = changed or moved != v, moved
    return bool(changed), float(v)


def slider_int(
    label: str,
    v: int,
    v_min: int,
    v_max: int,
    format: str = "%d",  # noqa: A002
    flags: int = 0,
    *,
    step: int | None = None,
    wheel: bool = False,
) -> tuple[bool, int]:
    """`imgui.slider_int` that Left/Right also step. `(changed, value)`."""
    changed, v = imgui.slider_int(label, v, v_min, v_max, format, flags)
    steps = key_step("x", wheel=wheel)
    if steps:
        base = _span_step(v_min, v_max, True) if step is None else float(step)
        moved = _stepped_int(v, steps, base, v_min, v_max)
        changed, v = changed or moved != v, moved
    return bool(changed), int(v)


def drag_float(
    label: str,
    v: float,
    v_speed: float = 1.0,
    v_min: float = 0.0,
    v_max: float = 0.0,
    format: str = "%.3f",  # noqa: A002
    flags: int = 0,
    *,
    step: float | None = None,
    wheel: bool = False,
) -> tuple[bool, float]:
    """`imgui.drag_float` that Left/Right also step, by `v_speed` (one pixel of dragging)."""
    changed, v = imgui.drag_float(label, v, v_speed, v_min, v_max, format, flags)
    steps = key_step("x", wheel=wheel)
    if steps:
        moved = _stepped_float(v, steps, v_speed if step is None else step, v_min, v_max)
        changed, v = changed or moved != v, moved
    return bool(changed), float(v)


def drag_int(
    label: str,
    v: int,
    v_speed: float = 1.0,
    v_min: int = 0,
    v_max: int = 0,
    format: str = "%d",  # noqa: A002
    flags: int = 0,
    *,
    step: int | None = None,
    wheel: bool = False,
) -> tuple[bool, int]:
    """`imgui.drag_int` that Left/Right also step, by `v_speed` rounded, at least 1."""
    changed, v = imgui.drag_int(label, v, v_speed, v_min, v_max, format, flags)
    steps = key_step("x", wheel=wheel)
    if steps:
        base = max(1.0, round(v_speed)) if step is None else float(step)
        moved = _stepped_int(v, steps, base, v_min, v_max)
        changed, v = changed or moved != v, moved
    return bool(changed), int(v)


def vslider_float(
    label: str,
    size: tuple[float, float] | imgui.ImVec2,
    v: float,
    v_min: float,
    v_max: float,
    format: str = "%.3f",  # noqa: A002
    flags: int = 0,
    *,
    step: float | None = None,
    wheel: bool = False,
) -> tuple[bool, float]:
    """`imgui.v_slider_float` that Up/Down also step (Up raises). `(changed, value)`."""
    extent = size if isinstance(size, imgui.ImVec2) else imgui.ImVec2(*size)
    changed, v = imgui.v_slider_float(label, extent, v, v_min, v_max, format, flags)
    steps = key_step("y", wheel=wheel)
    if steps:
        base = (v_max - v_min) / SLIDER_STEPS if step is None else step
        moved = _stepped_float(v, steps, base, v_min, v_max)
        changed, v = changed or moved != v, moved
    return bool(changed), float(v)


def vslider_int(
    label: str,
    size: tuple[float, float] | imgui.ImVec2,
    v: int,
    v_min: int,
    v_max: int,
    format: str = "%d",  # noqa: A002
    flags: int = 0,
    *,
    step: int | None = None,
    wheel: bool = False,
) -> tuple[bool, int]:
    """`imgui.v_slider_int` that Up/Down also step (Up raises). `(changed, value)`."""
    extent = size if isinstance(size, imgui.ImVec2) else imgui.ImVec2(*size)
    changed, v = imgui.v_slider_int(label, extent, v, v_min, v_max, format, flags)
    steps = key_step("y", wheel=wheel)
    if steps:
        base = _span_step(v_min, v_max, True) if step is None else float(step)
        moved = _stepped_int(v, steps, base, v_min, v_max)
        changed, v = changed or moved != v, moved
    return bool(changed), int(v)


def combo(
    label: str,
    current: int,
    items: Sequence[str],
    flags: int = 0,
    *,
    wheel: bool = False,
    palette: Palette | None = None,
) -> tuple[bool, int]:
    """
    `imgui.combo` with imfeel's conventions. `(changed, index)`.

    - **Colours** are `apply_style`'s, audited in every theme (`theme.combo_contrasts`,
      `scripts/combo_audit.py`): the selected item is `header` and the one under the pointer
      `header_hovered`, which differ from each other and from the popup by measured contrast.
    - **A selected item reads like a selected `list_view` row**: the same fill and the same
      3 px `focus` bar at its leading edge, which survives the pointer being over it (Dear
      ImGui draws a hovered selected item as hovered only, so the fill alone would vanish).
    - **The popup is outlined** with the palette's `border` (1 px), in every theme: it is
      the one popup that opens over a pane its own colour, and a popup's fill is within 1.05
      to 1.26 of a pane's.
    - **Up/Down change the item** while the combo is hovered or was the last control clicked
      (clicking to open it counts, and so does choosing an item), Up to the previous item and
      Down to the next, Shift ten at a time; never wrapping. Same routing and rules as
      the sliders (`key_step`), and navigation stays off. Nothing happens while it is open.
    - `changed` is True only for a different item (a click on the one in force is not a
      change, pptmstr's settings dialog's convention), unlike `imgui.combo`.
    """
    p = resolve_palette(palette)
    ident = int(imgui.get_id(label))
    count = len(items)
    preview = items[current] if 0 <= current < count else ""
    store = imgui.get_state_storage()
    imgui.push_style_var(imgui.StyleVar_.popup_border_size, METRICS.outline_size)
    opened = bool(imgui.begin_combo(label, preview, flags))
    imgui.pop_style_var()
    if not opened:
        store.set_bool(ident, False)
        steps = key_step("y", wheel=wheel)
        if not steps or not count:
            return False, current
        delta = -int(round(steps)) if abs(steps) >= 0.5 else (-1 if steps > 0 else 1)
        moved = min(max(current + delta, 0), count - 1)
        return moved != current, moved
    if not store.get_bool(ident, False):
        _arm(ident)  # opening it is clicking it: the keys are its afterwards
    store.set_bool(ident, True)
    chosen = current
    focus = to_u32(p.focus)
    bar = em(ROW_EDGE_BAR_EMS)
    draw = imgui.get_window_draw_list()
    for index, item in enumerate(items):
        imgui.push_id(index)
        selected = index == current
        clicked, _ = imgui.selectable(item, selected)
        if selected:
            low, high = imgui.get_item_rect_min(), imgui.get_item_rect_max()
            draw.add_rect_filled(low, imgui.ImVec2(low.x + bar, high.y), focus)
            imgui.set_item_default_focus()
        if clicked:
            chosen = index
            _arm(ident)
        imgui.pop_id()
    imgui.end_combo()
    return chosen != current, chosen


__all__ = [
    "COARSE",
    "FINE",
    "SLIDER_STEPS",
    "Axis",
    "combo",
    "drag_float",
    "drag_int",
    "key_step",
    "slider_float",
    "slider_int",
    "vslider_float",
    "vslider_int",
]
