"""
`scroll_area`: one scrollable region with one policy, and the two functions it is made of.

pptmstr has no scroll component: each pane calls `begin_child` with its own flags,
and none scrolls from the keyboard or when a drag-selection is carried past its
edge (docs/DEFAULTS.md I3, I6, I7). `scroll_area` is `begin_child` / `end_child`
as a context manager with one answer to each:

- **Scrollbar.** The vertical one is always shown (a view is measured against the
  child's width, so a bar that appears when content outgrows the pane re-breaks
  every paragraph on that frame); a horizontal one only when asked
  (`horizontal=True`). Size, rounding and colours are `apply_style`'s, the track and
  grab from the palette (`scrollbar_alphas`). No magic right inset: a size of 0 fills.
- **Keys**, when the area is **focused or hovered** (hovered wins, as the wheel
  does): Up/Down one text line, PageUp/PageDown a page less a line, Home/End the
  ends. Routed with `imgui.shortcut` (`shortcuts.shortcut`), never by turning
  keyboard navigation on. A text field being typed in keeps its keys. An area with
  nothing to scroll does not claim the keys by being hovered (the area around it gets
  them). **While a popup is open above it** (a combo's list, a context menu, a modal),
  wherever the pointer is, it claims none: the keys are the popup's, or nobody's, and the
  area behind a combo neither scrolls nor closes it when PageDown is pressed. The wheel is the
  same: an upward wheel over (or beside) an open popup does not take a follow-tail area off its
  foot, and a press on a popup does not begin a drag-edge scroll. A tooltip is not a popup
  that takes input and does not count.
- **Following ends at the scrollbar too**: a drag of the thumb or a click on the track
  that leaves the foot stops the follow; the area does not pin the foot while the bar
  is held.
- **Wheel and follow-tail**, as pptmstr's `follow_tail`: a window that follows its
  tail stays at the foot while content arrives, leaves it on an upward wheel (or
  Up/PageUp/Home, or a drag carried upward past the edge), and resumes the moment
  it is scrolled back to the foot.
- **Drag past the edge.** While the left button is held, the press having begun
  inside the area's content, a pointer above or below it scrolls it: speed
  proportional to the distance past the edge, bounded, per second (`io.delta_time`).

**It works with imscribe's views whether or not they scroll themselves.** imscribe
0.2.0's typeset view never scrolls during a drag. From imscribe 0.3.0 the view does
(`imscribe.ui.autoscroll`, switched off by the view's `autoscroll=False`): it scrolls
the window it is drawn in from inside the view, with `set_scroll_y`, by the rule
`edge_scroll` here repeats. imfeel keeps its own identical copy of that rule, though every
imscribe its floor admits ships it; whether to import imscribe's instead is a later choice.
So this area asks Dear
ImGui whether a scroll is **already pending** on its window when it comes to scroll
(`window.ScrollTarget`): if the view (or ImGui's own multi-select box-select) has asked,
the area leaves it alone, and nothing scrolls twice. `drag_scroll=False` turns the
area's own off entirely, for a host whose child does it with a rule of its own, and
the view's `autoscroll=False` does the converse.

State (whether it is following, whether a press began inside) lives in ImGui's
per-window storage under the area's ID. Nothing is module-level.

**`scroll_window()`** gives a window you did not open through `scroll_area` (a docked
hello_imgui pane, a plain `imgui.begin` window) the same keys, drag-edge scroll and
follow-tail, by running the same `_service` on the current window. It is a function called once
at the end of the body, not a context manager (see its docstring for why).
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Sequence
from contextlib import contextmanager

from imgui_bundle import imgui

from .fonts import em
from .palette import Palette, scrollbar_alphas, to_imvec4, with_alpha
from .shortcuts import Scope, shortcut
from .theme import resolve_palette

# -- constants ------------------------------------------------------------------------------------

EDGE_BASE_SPEED = 120.0
"""Pixels a second at the edge itself."""

EDGE_GAIN = 10.0
"""Pixels a second more for each pixel past the edge. A line (20 px) out is about 320 px/s."""

EDGE_MAX_SPEED = 1500.0
"""The most a drag scrolls in a second: about a screenful."""

EDGE_MAX_FRAME_S = 0.1
"""The longest frame counted: a stall scrolls as if it took this long, not across the document."""

PAGE_OVERLAP_LINES = 1
"""PageUp/PageDown move the visible height less this many text lines, so a line of context stays."""

FOOT_TOLERANCE_PX = 1.0
"""How near the foot counts as being at it (follow-tail resumes)."""

SCROLL_WINDOW_FLAGS = int(imgui.WindowFlags_.always_vertical_scrollbar.value)
"""
The window flags that give a window `scroll_area`'s scrollbar policy (the vertical bar always
shown, so a bar appearing does not re-break every paragraph). A window reads its flags in `begin`,
before `scroll_window` can run, so the caller passes these: `imgui.begin(name, None, flags |
SCROLL_WINDOW_FLAGS)`, or `DockableWindow.imgui_window_flags = SCROLL_WINDOW_FLAGS`.
"""

_PENDING = float(imgui.FLT_MAX) / 2.0  # Dear ImGui's "no scroll asked for": ScrollTarget is FLT_MAX


# -- the rule, and two functions lifted from pptmstr -----------------------------------------


def edge_scroll(
    mouse: float,
    low: float,
    high: float,
    delta_time: float,
    *,
    base: float = EDGE_BASE_SPEED,
    gain: float = EDGE_GAIN,
    limit: float = EDGE_MAX_SPEED,
) -> float:
    """
    How far to scroll this frame along one axis, in pixels: signed, 0.0 with the pointer inside.

    `mouse` is the pointer's coordinate and `low`, `high` the visible span's edges, in the
    same coordinates. Negative before `low`, positive past `high`. Speed is
    `base + gain * distance` pixels a second, at most `limit`, times `delta_time` (seconds,
    at most `EDGE_MAX_FRAME_S`; 0.0 if not positive or not finite): so the same drag scrolls
    the same on a 30 Hz and a 240 Hz display, and a mouse held still past the edge scrolls
    every frame.

    This is imscribe's `imscribe.ui.autoscroll.edge_scroll` (shipped in imscribe 0.3.0),
    kept identical on purpose (a copy, though every imscribe the floor admits ships it: importing
    imscribe's instead is a later choice): where both scroll a window in the same frame they ask
    for the same distance, and `scroll_area` yields to a scroll already asked for.
    """
    if not (math.isfinite(mouse) and math.isfinite(delta_time)) or delta_time <= 0.0:
        return 0.0
    if mouse < low:
        sign, distance = -1.0, low - mouse
    elif mouse > high:
        sign, distance = 1.0, mouse - high
    else:
        return 0.0
    speed = min(limit, base + gain * distance)
    return sign * speed * min(delta_time, EDGE_MAX_FRAME_S)


def wheels_here() -> bool:
    """
    Whether a vertical wheel now would scroll the **current window**: the pointer is over it,
    or over a child of it (at any depth) none of which, between the pointer and this window,
    scrolls vertically itself (pptmstr `widgets.wheels_here`).

    `is_window_hovered()` alone is false over any child, and a child that cannot scroll (a block
    sized to what it holds) hands the wheel to its parent (Dear ImGui's `FindBestWheelingWindow`),
    so the window scrolls while it is told it is not hovered. A child that can scroll keeps the
    wheel, and this window is then not the one being scrolled.
    """
    return _pointer_over_here(0)


def _pointer_over_here(extra: int) -> bool:
    """`wheels_here`, with `extra` HoveredFlags (to ask past an item a press made active)."""
    if not imgui.is_window_hovered(imgui.HoveredFlags_.child_windows.value | extra):
        return False
    here = imgui.internal.get_current_window().id_
    window = imgui.get_current_context().hovered_window
    no_wheel = imgui.WindowFlags_.no_scroll_with_mouse.value
    while window is not None and window.id_ != here:
        if window.scroll_max.y > 0.0 and not window.flags & no_wheel:
            return False
        window = window.parent_window
    return True


def _popup_above() -> bool:
    """
    Whether a popup is open that is not the current window's own: a combo's list, a context menu,
    a modal, opened from this window or another. The keys then belong to that popup (or to
    nothing), not to the window beneath it, wherever the pointer is: pressing PageDown with a
    combo open must not scroll the pane behind it, and the pane scrolling is not a reason for a
    popup to close. False when the topmost open popup is the window this is called in (or the
    window this child is in), which is a popup's own scrolling.
    """
    stack = imgui.get_current_context().open_popup_stack
    if stack.size() == 0:
        return False
    entry = stack[stack.size() - 1]
    top = entry.window
    if top is None:
        # Opened, its window not begun yet: that holds on the frame it opened (this area may be
        # drawn before the popup's begin) and the next (opened after the begin's place in the
        # code). An id opened and never begun keeps its entry with no window; past those two frames
        # it is not a popup anyone sees, and it must not take the keys and the wheel from every
        # area for good.
        return int(imgui.get_frame_count()) - int(entry.open_frame_count) <= 1
    return int(top.id_) != int(imgui.internal.get_current_window().root_window.id_)


def follow_tail(following: bool) -> bool:
    """
    Pin the current window to its bottom until the user scrolls away (pptmstr's `follow_tail`).
    Returns the new following state; the caller owns the flag. For a raw `begin_child` window; a
    `scroll_area` does this itself (`follow_tail=True`).

    **Disengage on an upward wheel, not on scroll position.** `set_scroll_here_y` re-pins every
    frame while following, so the view snaps back to the bottom before any position test could
    notice the user trying to leave it; position is only a sound signal for the *re*-engage, once
    nothing is pinning it. Scrolling up is an intent to read something, and yanking the view back
    on the next token is the most annoying thing a streaming pane can do. Re-engage is at the
    foot, within `FOOT_TOLERANCE_PX`; a window with nothing to scroll is at its foot.

    Call inside the window or child it scrolls, after its content. The pointer counts as over the
    window when it is over a child that does not scroll itself (`wheels_here`). A wheel while a
    popup is open above the window (`_popup_above`) is the popup's and does not end the follow.
    """
    hovered = wheels_here() and not _popup_above()
    wheel = imgui.get_io().mouse_wheel
    if following:
        if hovered and wheel > 0.0:
            return False
        imgui.set_scroll_here_y(1.0)
        return True
    most = imgui.get_scroll_max_y()
    return bool(most <= 0.0 or imgui.get_scroll_y() >= most - FOOT_TOLERANCE_PX)


# -- the area ---------------------------------------------------------------------------------


class ScrollArea:
    """
    What a `with scroll_area(...) as area:` block holds: how the last frame ended.

    Read after the block (or inside it, for the previous frame's answers). `visible` is
    `begin_child`'s answer: a clipped child still ends, and its content need not be drawn.
    `following` is whether follow-tail is engaged; `scrolled_by` names what asked for a scroll
    this frame: `"keys"`, `"edge"`, `"follow"`, or `None`.
    """

    __slots__ = ("visible", "following", "scrolled_by", "scroll_y", "scroll_max_y")

    def __init__(self, visible: bool) -> None:
        self.visible = visible
        self.following = False
        self.scrolled_by: str | None = None
        self.scroll_y = 0.0
        self.scroll_max_y = 0.0

    @property
    def at_foot(self) -> bool:
        return bool(
            self.scroll_max_y <= 0.0 or self.scroll_y >= self.scroll_max_y - FOOT_TOLERANCE_PX
        )


# Every key the area answers to, and what it does. (chord, repeats while held)
_KEYS: tuple[tuple[imgui.Key, bool], ...] = (
    (imgui.Key.up_arrow, True),
    (imgui.Key.down_arrow, True),
    (imgui.Key.page_up, True),
    (imgui.Key.page_down, True),
    (imgui.Key.home, False),
    (imgui.Key.end, False),
)


def _keyed_target(here: bool, now: float, most: float, page: float, line: float) -> float | None:
    """Where the keys pressed this frame send the scroll, or `None`. Registers every route."""
    target: float | None = None
    for key, repeats in _KEYS:
        if not shortcut(key, scope=Scope.WINDOW, repeat=repeats, hovered=here):
            continue
        base = now if target is None else target
        if key is imgui.Key.up_arrow:
            target = base - line
        elif key is imgui.Key.down_arrow:
            target = base + line
        elif key is imgui.Key.page_up:
            target = base - page
        elif key is imgui.Key.page_down:
            target = base + page
        elif key is imgui.Key.home:
            target = 0.0
        else:
            target = most
    return None if target is None else min(max(target, 0.0), most)


def _service(
    area: ScrollArea,
    *,
    follow: bool,
    keys: bool,
    edge: bool,
    storage_follow: int,
    storage_press: int,
) -> None:
    """Everything a scroll area does after its content: keys, the edge, follow-tail."""
    io = imgui.get_io()
    window = imgui.internal.get_current_window()
    storage = imgui.get_state_storage()
    now = float(imgui.get_scroll_y())
    most = float(imgui.get_scroll_max_y())
    here = wheels_here()
    # A popup open above the area (a combo's list, a context menu, a modal) owns the wheel as it
    # owns the keys, wherever the pointer is; a tooltip is not on the popup stack and owns nothing.
    above = _popup_above()
    typing = bool(io.want_text_input)
    # A scroll another party (an imscribe view, ImGui's box-select) already asked for this frame.
    pending = float(window.scroll_target.y) < _PENDING

    target: float | None = None
    by: str | None = None
    if keys and not typing and not above:
        line = float(imgui.get_text_line_height_with_spacing())
        inner = window.inner_rect
        page = max(line, float(inner.max.y - inner.min.y) - PAGE_OVERLAP_LINES * line)
        # An area with nothing to scroll is not hovered for the keys: the first area to ask for a
        # route wins it, and a short one inside a long one would swallow Up/Down and do nothing.
        target = _keyed_target(here and most > 0.0, now, most, page, line)
        by = "keys" if target is not None else None

    if edge:
        left = imgui.MouseButton_.left
        mouse = imgui.get_mouse_pos()
        inner = window.inner_rect
        if imgui.is_mouse_clicked(left):
            inside = inner.min.x <= mouse.x <= inner.max.x and inner.min.y <= mouse.y <= inner.max.y
            # A view that takes the press (imscribe's invisible button) is active by now,
            # which would make the window read as not hovered: ask past an active item.
            # A popup opened from this window counts as part of it to Dear ImGui's hover test
            # (its popup hierarchy), so a press on the popup would read as a press on the area:
            # `no_popup_hierarchy` leaves the popup out. A press beside the popup is not
            # recorded either (the area is not hovered while a popup has the focus; see
            # tests/test_scroll_popup.py).
            over = _pointer_over_here(
                imgui.HoveredFlags_.allow_when_blocked_by_active_item.value
                | imgui.HoveredFlags_.no_popup_hierarchy.value
            )
            storage.set_bool(storage_press, bool(over and inside))
        if not imgui.is_mouse_down(left):
            storage.set_bool(storage_press, False)
        if storage.get_bool(storage_press, False) and not typing and not pending and target is None:
            step = edge_scroll(
                float(mouse.y), float(inner.min.y), float(inner.max.y), io.delta_time
            )
            if step:
                moved = min(max(now + step, 0.0), most)
                if moved != now:
                    target, by = moved, "edge"

    if follow:
        # Stored as 0 (the user left the foot) or 1 (engaged); unset is engaged.
        following = storage.get_int(storage_follow, 1) != 0
        wheel_up = here and not above and io.mouse_wheel > 0.0
        # Dear ImGui moves the thumb itself (a drag, or a click on the track). That is the
        # user leaving the foot as much as the wheel is; pinning the foot over it would win
        # every frame, so while the bar is held the area does not pin at all.
        bar_id = imgui.internal.get_window_scrollbar_id(window, imgui.internal.Axis.y)
        holding_bar = int(imgui.internal.get_active_id()) == int(bar_id)
        left_it = (
            wheel_up
            or (target is not None and target < now)
            or (holding_bar and now < most - FOOT_TOLERANCE_PX)
        )
        if following and left_it:
            following = False
        elif not following and (most <= 0.0 or now >= most - FOOT_TOLERANCE_PX):
            following = True
        if target is not None and target >= most:
            following = True  # End, or a drag carried down to the foot
        storage.set_int(storage_follow, 1 if following else 0)
        if following and not pending and not holding_bar:
            if target is None or target >= most:
                imgui.set_scroll_here_y(1.0)
                by = by or "follow"
                target = None
        area.following = following
    else:
        storage.set_int(storage_follow, 1)
        area.following = False

    if target is not None and not pending:
        imgui.set_scroll_y(target)
    area.scrolled_by = by
    area.scroll_y = now
    area.scroll_max_y = most


@contextmanager
def scroll_area(
    ident: str,
    size: tuple[float, float] | imgui.ImVec2 = (0.0, 0.0),
    *,
    follow_tail: bool = False,
    horizontal: bool = False,
    border: bool = False,
    keys: bool = True,
    drag_scroll: bool = True,
    padding: tuple[float, float] | None = None,
    palette: Palette | None = None,
) -> Iterator[ScrollArea]:
    """
    A scrollable child with one scrollbar policy, keyboard scrolling, follow-tail and drag-edge
    scrolling. `begin_child(ident, size)` ... `end_child()`, as a context manager.

        with scroll_area("log", (0, 0), follow_tail=True) as area:
            for line in lines:
                imgui.text(line)

    `size` is `begin_child`'s, in pixels (0 fills the rest, negative leaves that much): a
    layout extent and not a style value. `follow_tail` keeps the area at its foot while content
    grows (see the module docstring); turning it off and on again engages it afresh. `horizontal`
    allows a horizontal scrollbar. `border` draws the child's border. `keys=False` and
    `drag_scroll=False` turn those off. `palette` colours the scrollbar's track and grab
    (default: the one in force).

    `padding` is the child's own window padding as `(x, y)` **in ems** (I9; whole pixels through
    `fonts.em`), and it is applied even without a border: Dear ImGui gives a borderless child no
    padding unless `always_use_window_padding` is set, so a margin either side of the text needs
    both. pptmstr's transcript is `padding=(margin_ems, 0)`. The scrollbar sits outside the
    padding, so with the bar shown the right margin is between the text and the bar. `None`
    (the default) leaves the child as `begin_child` makes it.

    **Never turns keyboard navigation on.** Keys are routed (`imfeel.shortcuts.shortcut`) to the
    area when it is focused or hovered. If the host has switched navigation on itself, Dear ImGui's
    own arrow-key scrolling also applies; that is the host's choice.

    **A view the body does not draw: `handle_keys`.** An imscribe view answers Ctrl+A and Ctrl+C
    inside its own `draw()`, so a body that skips `view.draw()` on a frame (a hidden tab, a
    collapsed header, a virtualised log's view out of sight) leaves those chords unanswered.
    Call `view.handle_keys()` in its place, once per frame and never as well as `draw()` (a frame
    that did both would copy twice), guarded so an older imscribe still works:
    `handle = getattr(view, "handle_keys", None)` and `if handle is not None: handle()`.
    `TypesetView.handle_keys` is in imscribe 0.4.0 and later (`TypesetDiffView`'s is in 0.3.0);
    the floor is 0.3.0. imfeel does not call it for you: `scroll_area` cannot tell whether the
    body drew the view.

    Everything pushed is popped before the block exits, however it exits. The block is run even
    when the child is clipped (`area.visible` False): skip the drawing, not the block.
    """
    p = resolve_palette(palette)
    track, grab = scrollbar_alphas(p)
    imgui.push_style_color(imgui.Col_.scrollbar_bg, to_imvec4(with_alpha(p.text, track)))
    imgui.push_style_color(imgui.Col_.scrollbar_grab, to_imvec4(with_alpha(p.text_dim, grab)))
    imgui.push_style_color(imgui.Col_.scrollbar_grab_hovered, to_imvec4(with_alpha(p.accent, 0.5)))
    imgui.push_style_color(imgui.Col_.scrollbar_grab_active, to_imvec4(p.accent))
    flags = imgui.WindowFlags_.always_vertical_scrollbar.value
    if horizontal:
        flags |= imgui.WindowFlags_.horizontal_scrollbar.value
    child_flags = imgui.ChildFlags_.borders.value if border else 0
    extent = imgui.ImVec2(*size) if not isinstance(size, imgui.ImVec2) else size
    if padding is not None:
        child_flags |= imgui.ChildFlags_.always_use_window_padding.value
        imgui.push_style_var(
            imgui.StyleVar_.window_padding, imgui.ImVec2(em(padding[0]), em(padding[1]))
        )
    # A child reads its window padding as it begins, so the push is popped straight after.
    visible = bool(imgui.begin_child(ident, extent, child_flags, flags))
    if padding is not None:
        imgui.pop_style_var()
    area = ScrollArea(visible)
    failed = True
    try:
        yield area
        failed = False
    finally:
        try:
            if visible and not failed:
                _service(
                    area,
                    follow=follow_tail,
                    keys=keys,
                    edge=drag_scroll,
                    storage_follow=imgui.get_id("##imfeel_following"),
                    storage_press=imgui.get_id("##imfeel_press"),
                )
        finally:
            imgui.end_child()
            imgui.pop_style_color(4)


def scroll_window(
    *,
    follow_tail: bool = False,
    keys: bool = True,
    drag_scroll: bool = True,
) -> ScrollArea:
    """
    Give the **current window** `scroll_area`'s keys, drag-edge scrolling and follow-tail.
    Call it once, at the **end** of the window's body, after its content:

        if imgui.begin("Log", None, SCROLL_WINDOW_FLAGS):
            ...content...
            scroll_window(follow_tail=True)
        imgui.end()

        def pane() -> None:                      # a docked hello_imgui pane's gui_function
            ...content...
            scroll_window()

    Up/Down one text line, PageUp/PageDown a page less a line, Home/End the ends, routed with
    `imgui.shortcut` when the window is hovered or focused (hovered wins), never by turning
    keyboard navigation on; a text field being typed in keeps its keys. Drag past the edge
    scrolls at `edge_scroll`'s rate. Returns the same `ScrollArea` as `scroll_area` (what scrolled
    it this frame, and whether it follows). It is the same `_service` `scroll_area` runs, so the
    two cannot drift apart.

    **A function at the end of the body, not a context manager.** A docked pane is begun and
    ended by the host (hello_imgui calls its `gui_function` between them), so there is no
    `begin` for a `with` block to wrap; and the work is all after the content (a route is
    registered last so a nested `scroll_area`, which registered first, keeps its keys while it can
    scroll; follow-tail pins the foot once the content's height is known). A context manager
    would add an indent and nothing it could do before the content. The price is that a body
    which returns early skips it: call it on every path, or in a `finally`.

    **What it cannot do from inside the body: the scrollbar flag and the padding.** A window reads
    its flags and its window padding in `begin`, before this runs. Pass `SCROLL_WINDOW_FLAGS`
    for the always-shown vertical bar. For a margin, push `window_padding` around the `begin`
    (`scroll_area(padding=...)` does it for a child); a docked pane has no per-window hook for
    it, so the demo's panes put their content in the pane as it is.

    **A view the body does not draw: `handle_keys`.** An imscribe view answers Ctrl+A and Ctrl+C
    inside its own `draw()`, so a body that skips `view.draw()` on a frame (a hidden tab, a
    collapsed header, a virtualised log's view out of sight) leaves those chords unanswered.
    Call `view.handle_keys()` in its place, once per frame and never as well as `draw()` (a frame
    that did both would copy twice), guarded so an older imscribe still works:
    `handle = getattr(view, "handle_keys", None)` and `if handle is not None: handle()`.
    `TypesetView.handle_keys` is in imscribe 0.4.0 and later (`TypesetDiffView`'s is in 0.3.0);
    the floor is 0.3.0. imfeel does not call it for you: `scroll_window` cannot tell whether the
    body drew the view.

    A window that is collapsed or clipped (`skip_items`) is left alone. Nested `scroll_area`s
    and imscribe views: a `scroll_area` under the pointer that can scroll keeps the keys; one
    with nothing to scroll hands them here.
    """
    window = imgui.internal.get_current_window()
    area = ScrollArea(not window.skip_items)
    if window.skip_items:
        return area
    _service(
        area,
        follow=follow_tail,
        keys=keys,
        edge=drag_scroll,
        storage_follow=imgui.get_id("##imfeel_following"),
        storage_press=imgui.get_id("##imfeel_press"),
    )
    return area


def scroll_area_keys() -> Sequence[imgui.Key]:
    """The keys a scroll area answers to, for the demo's label."""
    return tuple(key for key, _ in _KEYS)


__all__ = [
    "EDGE_BASE_SPEED",
    "EDGE_GAIN",
    "EDGE_MAX_FRAME_S",
    "EDGE_MAX_SPEED",
    "FOOT_TOLERANCE_PX",
    "PAGE_OVERLAP_LINES",
    "SCROLL_WINDOW_FLAGS",
    "ScrollArea",
    "edge_scroll",
    "follow_tail",
    "scroll_area",
    "scroll_area_keys",
    "scroll_window",
    "wheels_here",
]
