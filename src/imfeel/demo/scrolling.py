"""Pages for scroll_area, the list, and shortcuts."""

from __future__ import annotations

from dataclasses import dataclass, field

from imgui_bundle import imgui

from .. import listview, scroll, shortcuts, widgets
from ..fonts import em
from ..palette import scrollbar_alphas, to_imvec4
from .docs import long_document
from .state import AppState, Demo

LIST_ROWS = 10_000


@dataclass
class ScrollState:
    follow: bool = True
    keys: bool = True
    drag: bool = True
    horizontal: bool = False
    auto: bool = True
    lines: list[str] = field(default_factory=list)
    last_added: float = 0.0
    raw_following: bool = True
    raw_lines: int = 40


@dataclass
class ListState:
    selection: listview.Selection = field(default_factory=listview.Selection)
    single: bool = False
    keys: bool = True
    native_edge: bool = False
    changes: int = 0
    opened_row: int = -1
    rows: list[int] = field(default_factory=lambda: list(range(LIST_ROWS)))
    """The rows' ids (what a row *is*); the selection follows them, not their positions."""
    next_id: int = LIST_ROWS
    activated: int = -1
    activations: int = 0


@dataclass
class ShortcutsState:
    hits: dict[str, int] = field(default_factory=lambda: {"A": 0, "B": 0, "copy": 0, "global": 0})
    window_escapes: int = 0
    popup_escapes: list[str] = field(default_factory=list)
    open_outer: bool = False
    open_inner: bool = False


def remember_window_scroll(app: AppState, page: str, area: scroll.ScrollArea) -> None:
    """What `scroll_window()` answered for `page`'s window this frame, for the page to print."""
    app.pages[f"{page}#window"] = area


def window_scroll(app: AppState, page: str) -> scroll.ScrollArea | None:
    """The previous frame's answer of `scroll_window()` for `page`'s window, or None."""
    found = app.pages.get(f"{page}#window")
    return found if isinstance(found, scroll.ScrollArea) else None


def scroll_page(d: Demo) -> None:
    s = d.store(ScrollState)
    p = d.palette
    d.heading("scroll_area")
    d.convention(
        "one scrollbar policy (vertical always shown, horizontal only when asked); keys Up/Down "
        "(one line), PageUp/PageDown (a page less a line), Home/End when the area is focused or "
        "hovered, routed with imgui.shortcut and never by turning keyboard navigation on; "
        "follow_tail stays at the foot until you scroll up; a drag carried past the edge scrolls "
        "it, faster the further out. Works with imscribe views whether or not they scroll "
        "themselves."
    )
    d.convention(
        "a popup open above a scroll_area or scroll_window (a combo's list, a context menu, a "
        "modal) owns the keys wherever the pointer is: the area claims none. The wheel over the "
        "popup does not end follow_tail, and a press on it does not begin a drag-edge scroll "
        "(a press beside it is not recorded either). Dear ImGui's own wheel beside a non-modal "
        "combo still scrolls the window and closes the combo. A tooltip is not a popup here: it "
        "does not block."
    )
    _, s.follow = imgui.checkbox("follow_tail", s.follow)
    imgui.same_line()
    _, s.keys = imgui.checkbox("keys", s.keys)
    imgui.same_line()
    _, s.drag = imgui.checkbox("drag_scroll", s.drag)
    imgui.same_line()
    _, s.horizontal = imgui.checkbox("horizontal", s.horizontal)
    height = max(em(10.0), (imgui.get_content_region_avail().y - em(16.0)) * 0.6)

    d.line("A long imscribe document: drag-select past an edge; Up/Down/PageUp/PageDown/Home/End:")
    with scroll.scroll_area(
        "##doc",
        (0.0, height),
        keys=s.keys,
        drag_scroll=s.drag,
        horizontal=s.horizontal,
        border=True,
    ) as area:
        d.draw_document("long", long_document())
    if d.app.followed:
        d.line(f"link followed (the demo opens nothing): {d.app.followed}")
    d.text(
        f"scroll_y {area.scroll_y:g} / {area.scroll_max_y:g}   scrolled_by: {area.scrolled_by}   "
        f"at_foot: {area.at_foot}"
    )

    d.line("A log: with follow_tail it stays at the foot until you scroll up:")
    now = imgui.get_time()
    if s.auto and now - s.last_added > 0.4:
        s.last_added = now
        s.lines.append(f"{len(s.lines):04d}  log line appended at t={now:.1f}s")
    with scroll.scroll_area(
        "##log",
        (0.0, em(7.0)),
        follow_tail=s.follow,
        keys=s.keys,
        drag_scroll=s.drag,
        border=True,
    ) as log:
        for line in s.lines:
            imgui.text(line)
    d.text(f"following: {log.following}   scrolled_by: {log.scrolled_by}   lines: {len(s.lines)}")
    d.text(
        f"ScrollArea (what `as area` holds): visible {log.visible}, following {log.following}; "
        f"scroll_area_keys(): {', '.join(str(k.name) for k in scroll.scroll_area_keys())}"
    )
    if widgets.small_button("append 10 lines"):
        s.lines.extend(f"{len(s.lines) + i:04d}  appended by the button" for i in range(10))
    imgui.same_line()
    _, s.auto = imgui.checkbox("auto-append", s.auto)
    d.shows(
        "scroll",
        "scroll_area",
        "ScrollArea",
        "scroll_area_keys",
        "FOOT_TOLERANCE_PX",
        "PAGE_OVERLAP_LINES",
    )
    d.constants("scroll", ("FOOT_TOLERANCE_PX", "PAGE_OVERLAP_LINES"))

    d.heading("scroll_window")
    d.convention(
        "the same keys, drag-edge scrolling and follow_tail for a whole window: this one, and "
        "every window of this demo, calls scroll_window() once at the end of its body (a function, "
        "not a context manager: a docked pane's begin and end belong to hello_imgui). Hover this "
        "window, or focus it, and Up/Down/PageUp/PageDown/Home/End scroll it, except over the long "
        "document above, which keeps its own keys while it can scroll. The always-shown vertical "
        "bar is a window flag read at begin: SCROLL_WINDOW_FLAGS."
    )
    window = window_scroll(d.app, d.page)
    if window is not None:
        d.text(
            f"this window: scroll_y {imgui.get_scroll_y():g} / {imgui.get_scroll_max_y():g}   "
            f"scrolled_by: {window.scrolled_by}   following: {window.following}   "
            f"at_foot: {window.at_foot}"
        )
    d.line(
        f"scroll.SCROLL_WINDOW_FLAGS = {scroll.SCROLL_WINDOW_FLAGS} "
        f"(WindowFlags.always_vertical_scrollbar), passed as DockableWindow.imgui_window_flags"
    )
    d.shows("scroll", "scroll_window", "SCROLL_WINDOW_FLAGS")

    d.heading("the rule behind drag-edge scrolling")
    d.convention(
        "pixels a second = EDGE_BASE_SPEED + EDGE_GAIN x the distance past the edge, at most "
        "EDGE_MAX_SPEED, times the frame time (at most EDGE_MAX_FRAME_S): the same drag scrolls "
        "the same at any frame rate. It is imscribe's own rule (imscribe.ui.autoscroll, from "
        "imscribe 0.3.0), kept as imfeel's own copy, identical so that where both scroll in one "
        "frame they ask for the same distance; the "
        "area leaves a scroll already asked for this frame alone."
    )
    dt = 1.0 / 60.0
    rows = []
    for distance in (0, 5, 20, 60, 100, 5000):
        step = scroll.edge_scroll(158.0 + distance, 8.0, 158.0, dt)
        rows.append(f"{distance:>4} px out: {step / dt:6.0f} px/s = {step:5.1f} px/frame at 60 Hz")
    imgui.text_unformatted("\n".join(rows))
    d.shows("scroll", "edge_scroll")
    d.constants("scroll", ("EDGE_BASE_SPEED", "EDGE_GAIN", "EDGE_MAX_SPEED", "EDGE_MAX_FRAME_S"))

    d.heading("follow_tail and wheels_here on a raw child")
    d.convention(
        "for a window you manage yourself: follow_tail(flag) pins to the foot and leaves on an "
        "UPWARD WHEEL, not on scroll position (set_scroll_here_y re-pins every frame, so a "
        "position test could never see you leave); it resumes at the foot. wheels_here() says "
        "whether a wheel now would scroll this window: false over a child that scrolls itself."
    )
    imgui.begin_child("##raw", imgui.ImVec2(0.0, em(6.0)), imgui.ChildFlags_.borders)
    for i in range(s.raw_lines):
        imgui.text(f"raw child row {i}")
    here = scroll.wheels_here()
    s.raw_following = scroll.follow_tail(s.raw_following)
    imgui.end_child()
    d.text(f"following: {s.raw_following}   wheels_here() on the raw child: {here}")
    if widgets.small_button("add 5 raw rows"):
        s.raw_lines += 5
    d.shows("scroll", "follow_tail", "wheels_here")
    track, grab = scrollbar_alphas(p)
    d.line(f"scrollbar alphas of this palette: track {track:g}, grab {grab:g}")
    d.shows("palette", "scrollbar_alphas")
    d.constants("palette", ("SCROLLBAR_TRACK_FLOOR", "SCROLLBAR_GRAB_FLOOR"))


def list_page(d: Demo) -> None:
    s = d.store(ListState)
    p = d.palette
    d.heading("list_view")
    d.convention(
        "rows are selectables of one height (1.75 em) that touch; Dear ImGui's native multi-select "
        "drives the mouse: click, Ctrl+click, Shift+click, drag to box-select, Ctrl+A, Escape "
        "clears. Up/Down/PageUp/PageDown/Home/End move the selection and Shift extends it, when "
        "the list is focused or hovered, without turning keyboard navigation on. A selected row "
        "has a 3 px bar in focus. 10,000 rows are a window of rows (ListClipper)."
    )
    d.convention(
        "a double-click on a row, or Enter (or the keypad's) on the cursor row when the list is "
        "focused or hovered, calls on_activate(index): it is not a change of the selection, "
        "Enter does not repeat, a text field being typed in keeps Enter, and keys=False turns "
        "Enter off with the other keys (the double-click stays)."
    )
    d.convention(
        "a Ctrl+double-click activates on the mouse release, not the press, and never activates "
        "a row it deselected: Ctrl+click toggles a selected row off on the release, and that "
        "row is not activated. A plain or Shift double-click activates on the press."
    )
    d.convention(
        "give list_view ids (one hashable per row) and the selection, anchor and cursor follow "
        "the ids: insert or delete a row above and the same items stay selected; a deleted "
        "selected row leaves the selection. Without ids, rows are indices, as before."
    )
    d.convention(
        "with ids, an index the app writes through Selection (select, set_only, toggle, "
        "set_range, select_all, clear, anchor, cursor) means the list as it is now, after its "
        "own inserts and deletes, and is not renumbered; an index it reads means the list as "
        "list_view last drew it. A selection the app did not touch is renumbered by id. "
        "retain_below is not a write. Without ids, rows are indices."
    )
    d.convention(
        "a popup open above the list (a combo's list, a context menu, a modal) owns the row keys "
        "and Enter wherever the pointer is: they do nothing while it is open. list_view has no "
        "follow-tail; the wheel over the popup is the popup's. A tooltip does not block."
    )
    _, s.single = imgui.checkbox("single", s.single)
    imgui.same_line()
    _, s.keys = imgui.checkbox("keys", s.keys)
    imgui.same_line()
    _, s.native_edge = imgui.checkbox("native_edge_scroll", s.native_edge)
    if widgets.small_button(f"select all {len(s.rows):,}"):
        s.selection.select_all(len(s.rows))
    imgui.same_line()
    if widgets.small_button("clear"):
        s.selection.clear()
    # The selection's indices are the list as list_view drew it last frame, which is s.rows now.
    above = s.selection.indices()[0] if s.selection else 0
    imgui.same_line()
    if widgets.small_button("insert a row above the selection"):
        s.rows.insert(above, s.next_id)
        s.next_id += 1
    imgui.same_line()
    if widgets.small_button("delete the row above the selection") and above > 0:
        del s.rows[above - 1]
    height = max(em(10.0), imgui.get_content_region_avail().y - em(10.0))
    drawn = [0]

    def row(index: int, selected: bool) -> None:
        drawn[0] += 1
        top = imgui.get_cursor_pos_y()
        item = s.rows[index]
        imgui.text(f"Row {item:05d}")
        imgui.same_line(em(7.0))
        tone = p.text if selected else p.text_dim
        imgui.text_colored(to_imvec4(tone), "selected" if selected else f"item {item * 7 % 1000}")
        imgui.same_line(em(14.0))
        imgui.set_cursor_pos_y(top - em(0.1875))  # a 22 px button centred in a 28 px row
        if widgets.small_button(f"open##{index}"):
            s.opened_row = item

    def activate(index: int) -> None:
        s.activated = s.rows[index]
        s.activations += 1

    if listview.list_view(
        "##rows",
        len(s.rows),
        row,
        s.selection,
        (0.0, height),
        single=s.single,
        keys=s.keys,
        native_edge_scroll=s.native_edge,
        border=True,
        palette=p,
        ids=s.rows,
        on_activate=activate,
    ):
        s.changes += 1
    d.shows("listview", "list_view", "Selection", "MULTI_SELECT_FLAGS")
    d.constants("listview", ("MULTI_SELECT_FLAGS",))
    sel = s.selection
    d.line(
        f"selected: {len(sel)} of {len(s.rows):,}   anchor {sel.anchor}   cursor {sel.cursor}   "
        f"changes: {s.changes}   rows drawn this frame: {drawn[0]}"
    )
    d.line(f"first selected: rows {sel.ids()[:10]} (at positions {sel.indices()[:10]})")
    last = s.activated if s.activations else "-"
    d.line(f"last activated: row {last}   activations: {s.activations}")
    d.line(f"a button in a row (allow_overlap) was pressed on row: {s.opened_row}")
    d.constants("listview", ("ROW_HEIGHT_EMS", "ROW_PADDING_X_EMS", "ROW_EDGE_BAR_EMS"))


def shortcuts_page(d: Demo) -> None:
    s = d.store(ShortcutsState)
    d.heading("shortcut")
    d.convention(
        "one key chord, one owner per frame, by a policy: FOCUSED (the window is in the focus "
        "stack), HOVERED (the pointer is over it; beats the focused one), WINDOW (either; hovered "
        "wins) or GLOBAL. An item being typed in keeps its keys. Routes are renewed each frame and "
        "resolve between frames. No keyboard navigation."
    )
    imgui.text("Point at one box, or click in one, and press PageDown (scope WINDOW):")
    for name in ("A", "B"):
        imgui.begin_child(
            f"##box{name}", imgui.ImVec2(em(13.0), em(3.0)), imgui.ChildFlags_.borders
        )
        imgui.text(f"Box {name}: hits {s.hits[name]}")
        if shortcuts.shortcut(imgui.Key.page_down, scope=shortcuts.Scope.WINDOW):
            s.hits[name] += 1
        imgui.end_child()
        imgui.same_line()
    imgui.new_line()
    if shortcuts.shortcut(imgui.Key.f5, scope=shortcuts.Scope.GLOBAL):
        s.hits["global"] += 1
    d.line(f"F5 anywhere (scope GLOBAL): {s.hits['global']}")
    if shortcuts.copy_shortcut(scope=shortcuts.Scope.WINDOW):
        s.hits["copy"] += 1
    d.line(f"Ctrl+C while this window is focused or hovered (copy_shortcut): {s.hits['copy']}")
    d.shows("shortcuts", "shortcut", "Scope", "copy_shortcut")

    d.heading("escape_closes")
    d.convention(
        "one Escape closes one layer: only the topmost open popup, no key repeat, never while a "
        "text field is typed in (it keeps Escape to revert). It takes the key for the rest of the "
        "frame, so a popup under it does not also close. In a window that is not a popup it "
        "closes nothing and answers true when the window is focused with no popup open."
    )
    if shortcuts.escape_closes():
        s.window_escapes += 1
    d.line(f"Escape pressed in this focused window with no popup open: {s.window_escapes}")
    d.shows("shortcuts", "escape_closes")
    if widgets.button("Open a popup", width=widgets.BUTTON_WIDTH_PRIMARY_EMS):
        imgui.open_popup("outer")
    if imgui.begin_popup("outer"):
        imgui.text("Outer popup")
        if widgets.button("Open the inner one"):
            imgui.open_popup("inner")
        if imgui.begin_popup("inner"):
            imgui.text("Inner popup: Escape closes this one first")
            if shortcuts.escape_closes():
                s.popup_escapes.append("inner")
            imgui.end_popup()
        if shortcuts.escape_closes():
            s.popup_escapes.append("outer")
        imgui.end_popup()
    d.line(f"closed by Escape, in order: {', '.join(s.popup_escapes[-6:]) or '-'}")
