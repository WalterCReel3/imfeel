"""
The rest of pptmstr's adopted components: `notice`, `ellipsis` and `path_tail`,
`begin_context_menu`, `multiline_input` and `hint_colour`.

Same rules as `imfeel.widgets`: plain functions over raw ImGui, each calling it the
same way every time, its convention in its docstring, nothing pushed that is not popped
before it returns. Colours come from `palette=` if given, else the palette in force
(`imfeel.theme.current_palette`); sizes are ems of the UI font and every one is a module
constant so the demo can print what is applied (`DEFAULTS` lists them all).

Values are lifted from pptmstr's `ui/widgets.py`, `theme.py:hint_colour` and
`ui/compose.py` (docs/DEFAULTS.md sections 3.2, 5.4, 5.6 and 5.9).
"""

from __future__ import annotations

import enum
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from types import MappingProxyType

from imgui_bundle import imgui

from .fonts import em
from .palette import Palette, to_imvec4, to_u32, with_alpha
from .theme import resolve_palette
from .widgets import help_mark, help_mark_width, printable

# -- constants ----------------------------------------------------------------------------------

LOUD_BAR_EMS = 0.1875
"""The bar at the leading edge of a LOUD notice's band, 3 px at 16 (pptmstr `_LOUD_BAR = 3.0`)."""

LOUD_FILL_ALPHA = 2.0 / 12.0
"""
The band's fill: the alarm colour at this alpha. pptmstr asks for 0.18 but its `faded`
quantises alpha to twelfths, so what it has always drawn is 2/12; this is that, said once.
"""

ELLIPSIS = "…"
"""What marks a cut: the single character U+2026, so it costs one cell."""

PATH_ELLIPSIS = "…/"
"""What `path_tail` puts where the start of a path was."""

MULTILINE_HEIGHT_EMS = 5.0
"""A multi-line box's height, 80 px at 16 (the composer's `ImVec2(width, 80)`)."""

MULTILINE_CAPTION = "Ctrl+Enter sends, Enter for a new line"
"""The dim line under a multi-line box that sends (`compose.py:draw_conversation`)."""

CTRL_ENTER_SUBMITS = int(imgui.InputTextFlags_.enter_returns_true)
"""
Ctrl+Enter sends, Enter breaks the line. One flag and not two: on a multi-line box ImGui
already treats Ctrl+Enter as the validation chord, and `ctrl_enter_for_new_line` would
invert it. The first element of `multiline_input`'s result is then true on Ctrl+Enter only,
so a caller stores the returned value **unconditionally**.
"""

DEFAULTS: Mapping[str, float | tuple[float, float] | str | int] = MappingProxyType(
    {
        "LOUD_BAR_EMS": LOUD_BAR_EMS,
        "LOUD_FILL_ALPHA": LOUD_FILL_ALPHA,
        "ELLIPSIS": ELLIPSIS,
        "PATH_ELLIPSIS": PATH_ELLIPSIS,
        "MULTILINE_HEIGHT_EMS": MULTILINE_HEIGHT_EMS,
        "MULTILINE_CAPTION": MULTILINE_CAPTION,
        "CTRL_ENTER_SUBMITS": CTRL_ENTER_SUBMITS,
    }
)
"""Every constant above by name: what the demo prints, and what its coverage check reads."""


# -- one-line text: flat_line, ellipsis, path_tail ----------------------------------------------


def flat_line(text: str) -> str:
    """
    `text` as one drawable line: every run of whitespace, line breaks included, collapsed to
    one space, the ends trimmed, and U+0000 and lone surrogates made drawable (`printable`).

    For free text drawn in a slot one line high. ImGui draws a line break as one, so a task
    typed into a multi-line box would land its second line on whatever sits below the first.
    """
    return printable(" ".join(text.split()))


def ellipsis_by(text: str, width_px: float, measure: Callable[[str], float]) -> str:
    """
    `ellipsis` with the measure passed in, for a caller laying a row out before drawing it.

    Convention: `text` flattened (`flat_line`); whole if it fits `width_px`; else the longest
    prefix that fits with `ELLIPSIS` after it, found by **binary search** (a run per row per
    frame must not cost one measurement per character trimmed; valid because glyph advances
    are non-negative, so width is monotonic in prefix length). `""` for a width of zero or
    less. A cut is always marked: a clipped cell and a short one must not look alike.
    """
    if width_px <= 0.0:
        return ""
    text = flat_line(text)
    if measure(text) <= width_px:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if measure(text[:mid] + ELLIPSIS) <= width_px:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo] + ELLIPSIS


def ellipsis(text: str, width_px: float) -> str:
    """`text` on one line, cut to `width_px` as drawn in the current font; see `ellipsis_by`."""
    return ellipsis_by(text, width_px, lambda s: float(imgui.calc_text_size(s).x))


def path_tail(path: str, chars: int) -> str:
    """
    `path` in at most `chars` characters, keeping its **end**: the whole of it when it fits,
    else `PATH_ELLIPSIS` and as many of its last components as fit. The last component is
    kept whole whatever its length.

    Convention: the end and not the start, because two directories an operator must tell
    apart (a checkout and a worktree of it) share everything but that.
    """
    if len(path) <= chars:
        return path
    parts = [part for part in path.split("/") if part]
    if not parts:
        return path
    kept = [parts[-1]]
    for part in reversed(parts[:-1]):
        if len(PATH_ELLIPSIS + "/".join([part, *kept])) > chars:
            break
        kept.insert(0, part)
    return PATH_ELLIPSIS + "/".join(kept)


# -- notice -------------------------------------------------------------------------------------


class Tone(enum.Enum):
    """How one line under a control is drawn."""

    QUIET = "quiet"
    """A caption: `text_dim`."""
    WARN = "warn"
    """Something is not as the control above would lead an operator to expect: `warn`."""
    DANGER = "danger"
    """Something did not happen, or cannot: `danger`."""
    LOUD = "loud"
    """The one line that is an alarm: `danger` on a band of it. For nothing else."""


@dataclass(frozen=True, slots=True)
class Help:
    """An explanation an operator asks for: `title` is what it explains, `paragraphs` the text.
    `mark` tells this one's `(?)` from the others in the same window."""

    mark: str
    title: str
    paragraphs: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Notice:
    """One line said without being asked, and the explanation behind its `(?)` if it has one.
    A value, so what a form says in a given state can be listed and tested without a window."""

    line: str
    tone: Tone = Tone.QUIET
    help: Help | None = None


def notice(
    line: Notice | str,
    tone: Tone = Tone.QUIET,
    help: Help | None = None,
    *,
    palette: Palette | None = None,
) -> None:
    """
    One line under a control, **always one row**: the fix for a state line whose length
    shifts the input below it (docs/DEFAULTS.md I8).

    Convention: the line is cut with an ellipsis (`ellipsis`) to the room left in the
    window, less a `(?)` when it has `help`; what does not fit is behind the mark. So the
    layout below never depends on the text. `line` is a `Notice`, or a string with `tone`
    and `help` beside it (not both: a `Notice` carries its own).

    QUIET draws in `text_dim`, WARN in `warn`, DANGER in `danger`. LOUD is a band of `danger`
    at `LOUD_FILL_ALPHA` the window's full width and one text line plus the frame padding
    twice tall, with a `LOUD_BAR_EMS` bar of `danger` at its leading edge and the text on it
    in `danger`: hue is not the only channel, since the band is there on a palette whose
    alarm colour is close to its text. The next item starts under the band.
    """
    if isinstance(line, Notice):
        if tone is not Tone.QUIET or help is not None:
            raise ValueError("a Notice carries its own tone and help")
        said = line
    else:
        said = Notice(line, tone, help)
    p = resolve_palette(palette)
    room = imgui.get_content_region_avail().x
    if said.help is not None:
        room -= help_mark_width()
    if said.tone is Tone.LOUD:
        _loud(said, room, p)
        return
    ink = {Tone.QUIET: p.text_dim, Tone.WARN: p.warn, Tone.DANGER: p.danger}[said.tone]
    imgui.text_colored(to_imvec4(ink), ellipsis(said.line, room))
    if said.help is not None:
        help_mark(said.help.mark, said.help.title, said.help.paragraphs, palette=p)


def _loud(said: Notice, room: float, p: Palette) -> None:
    pad = imgui.get_style().frame_padding
    origin = imgui.get_cursor_screen_pos()
    width = imgui.get_content_region_avail().x
    height = imgui.get_text_line_height() + 2.0 * pad.y
    bar = em(LOUD_BAR_EMS)
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(
        origin,
        imgui.ImVec2(origin.x + width, origin.y + height),
        to_u32(with_alpha(p.danger, LOUD_FILL_ALPHA)),
    )
    draw.add_rect_filled(origin, imgui.ImVec2(origin.x + bar, origin.y + height), to_u32(p.danger))
    inset = bar + pad.x
    # The text on the band's middle, its mark on the text's baseline.
    imgui.set_cursor_screen_pos(imgui.ImVec2(origin.x + inset, origin.y + pad.y))
    imgui.text_colored(to_imvec4(p.danger), ellipsis(said.line, room - inset - pad.x))
    if said.help is not None:
        help_mark(said.help.mark, said.help.title, said.help.paragraphs, palette=p)
    # The band is taller than the line in it: the next item starts under the band.
    imgui.set_cursor_screen_pos(origin)
    imgui.dummy(imgui.ImVec2(width, height))


# -- begin_context_menu -------------------------------------------------------------------------


def over_window() -> bool:
    """Whether the pointer is over the current window or a child of it, a popup over it allowed."""
    return bool(
        imgui.is_window_hovered(
            imgui.HoveredFlags_.child_windows | imgui.HoveredFlags_.allow_when_blocked_by_popup
        )
    )


def begin_context_menu(ident: str) -> bool:
    """
    A right-click menu over the **whole of the current window, children included**. Call
    `imgui.end_popup()` when it returns True.

    Convention: `imgui.begin_popup_context_window` opens only over the window itself, so a
    menu on a log would not open over a block drawn in a child of it. This opens on the
    right button's **release** (as ImGui's own menus do) over the window or any child, and
    a popup already open over it does not stop it: a second menu opens in one gesture.
    """
    if imgui.is_mouse_released(imgui.MouseButton_.right) and over_window():
        imgui.open_popup(ident, imgui.PopupFlags_.mouse_button_right)
    return bool(imgui.begin_popup(ident))


# -- hint_colour --------------------------------------------------------------------------------


@contextmanager
def hint_colour(*, dialog: bool = False, palette: Palette | None = None) -> Iterator[None]:
    """
    Draw what is inside with a field's placeholder in the palette's `hint` (`dialog_hint`
    for a field in a modal).

    Convention: Dear ImGui 1.92 has no hint colour; `input_text_with_hint` draws its
    placeholder in `Col_.text_disabled`, which is `text_dim` everywhere else. So only the
    field is drawn under this. The hint reads at 4.5:1 in its well and about 1.5:1 off
    typed text (the palette's roles are derived to that). `dialog` is said by the caller,
    who knows which well the field stands in; it is not read from the style.
    """
    p = resolve_palette(palette)
    imgui.push_style_color(imgui.Col_.text_disabled, to_imvec4(p.dialog_hint if dialog else p.hint))
    try:
        yield
    finally:
        imgui.pop_style_color()


# -- multiline_input ----------------------------------------------------------------------------


@dataclass
class Revert:
    """
    What Escape reverts a box to after a reload into it while it was active, or None for no
    reload since it activated. Owned by the caller, one per box, handed to `multiline_input`
    on every frame that box is drawn.
    """

    text: str | None = None


def wants_send(submitted: bool, clicked: bool, draft: str) -> bool:
    """Whether to send: the box was submitted or the send button clicked, and `draft` is not
    blank. Never send whitespace only (`compose.py:wants_send`)."""
    return (submitted or clicked) and bool(draft.strip())


def multiline_input(
    label: str,
    value: str,
    size: imgui.ImVec2 | None = None,
    *,
    wrap: bool = True,
    flags: int = 0,
    allow_tab: bool = True,
    caption: bool = True,
    reload: bool = False,
    revert: Revert | None = None,
    palette: Palette | None = None,
) -> tuple[bool, str]:
    """
    The one place a multi-line box is drawn, so wrapping and sending are decided once.
    Returns `(submitted, value)`; store `value` **unconditionally** (see `CTRL_ENTER_SUBMITS`).

    Convention: `size` defaults to the room left on the line (a bare 0 would be ImGui's 65%)
    and `MULTILINE_HEIGHT_EMS` tall. Flags are `CTRL_ENTER_SUBMITS` (Ctrl+Enter sends, Enter
    breaks the line) and `allow_tab_input` (Tab types a tab; `allow_tab=False` keeps it
    moving focus), plus any `flags` given.
    `wrap` adds `word_wrap` (ImGui asserts it is multi-line only, so a single-line field
    cannot take it). With `caption` the `MULTILINE_CAPTION` line is drawn under the box, in
    `text_dim`. The field's own colours are the style's (`apply_style`).

    `reload` says `value` was changed by something other than this box: while a box is
    active ImGui edits its own copy and hands that back over whatever it is given, so an
    outside change would be lost the frame it arrives. A reload puts `value` into that copy,
    caret at the end, box still active. `revert` makes a reload the text Escape reverts to
    (ImGui's own revert text is the one from before it); with none since activation, Escape
    does what ImGui does.
    """
    p = resolve_palette(palette)
    flags |= CTRL_ENTER_SUBMITS
    if allow_tab:
        flags |= int(imgui.InputTextFlags_.allow_tab_input)
    if wrap:
        flags |= int(imgui.InputTextFlags_.word_wrap)
    if size is None:
        size = imgui.ImVec2(imgui.get_content_region_avail().x, em(MULTILINE_HEIGHT_EMS))
    if reload:
        box = imgui.get_id(label)
        if imgui.internal.get_active_id() == box:
            held = imgui.internal.get_input_text_state(box)
            if held is not None:
                held.reload_user_buf_and_move_to_end()
                if revert is not None:
                    revert.text = value
    submitted, value = imgui.input_text_multiline(label, value, size, flags)
    if revert is not None:
        if imgui.is_item_active():
            if imgui.is_item_activated():
                revert.text = None
        else:
            if (
                revert.text is not None
                and imgui.is_item_deactivated()
                and imgui.is_key_pressed(imgui.Key.escape, False)
            ):
                value = revert.text
            revert.text = None
    if caption:
        imgui.text_colored(to_imvec4(p.text_dim), MULTILINE_CAPTION)
    return bool(submitted), value


__all__ = [
    "CTRL_ENTER_SUBMITS",
    "DEFAULTS",
    "ELLIPSIS",
    "LOUD_BAR_EMS",
    "LOUD_FILL_ALPHA",
    "MULTILINE_CAPTION",
    "MULTILINE_HEIGHT_EMS",
    "PATH_ELLIPSIS",
    "Help",
    "Notice",
    "Revert",
    "Tone",
    "begin_context_menu",
    "ellipsis",
    "ellipsis_by",
    "flat_line",
    "hint_colour",
    "multiline_input",
    "notice",
    "over_window",
    "path_tail",
    "wants_send",
]
